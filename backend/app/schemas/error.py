"""错误识别的数据模型（M2）。

ErrorList 既是 API 返回的形状，又作为「想要的输出结构」直接交给 LLM
（见 services/errors.py 的 complete_structured 调用）——Pydantic 模型是唯一真相源。

本里程碑(M2)只到"识别 + 展示"，持久化/SRS 字段(first_seen_at / mastery_state /
next_review_at 等)留到 M2.5 / M3 再加。

📘 本文件涉及的难语法：⑪ Pydantic模型 / ⑲ Literal 字面量类型 —— 详见 PYTHON_NOTES.md
"""

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator

# 错误类型：与 PRD §7 的 type 字段一致。Literal[...] 表示只能是这几个字符串之一。📘[手册:⑲]
ErrorType = Literal["tone", "vocab", "false_friend", "grammar", "usage"]

# 平假名 + 片假名的 Unicode 区间。日语解释里几乎必然出现假名（助词 は/が/を/の…），
# 所以"有没有假名"是判断"是不是日语"的可靠信号。
_KANA = re.compile(r"[぀-ヿ]")


class ErrorRecord(BaseModel):
    type: ErrorType  # tone(声调)|vocab(词汇)|false_friend(同形異義語)|grammar(语法)|usage(用法)
    original: str  # 用户原话里错误的部分
    correction: str  # 正确说法
    explanation: str  # 为什么错（必须用日语解释，面向日本学习者）

    # ── Pydantic 校验器：把"求模型听话"变成"代码强制 + 自动重修" ──────
    # @field_validator("字段名")：校验某个字段。校验不过就 raise，
    # instructor 会把这个报错喂回给模型让它**重试**（直到合规或用尽 max_retries）。
    # 这就是结构化输出最"方便"的一招：约束写成代码，而不是靠 prompt 祈祷。📘[手册:㉒]
    @field_validator("explanation")
    @classmethod
    def _explanation_must_be_japanese(cls, v: str) -> str:
        if not _KANA.search(v):
            # 报错信息会被 instructor 转发给模型，所以写清楚"要怎么改"。
            raise ValueError("explanation は必ず日本語（かな交じり）で書いてください")
        return v


class ErrorList(BaseModel):
    errors: list[ErrorRecord]  # 一轮识别出的所有错误；没有错就是空列表


# ── M3-d：detect 顺带做「答对判定」的输出形状 ─────────────────────────


class ReviewOutcome(BaseModel):
    """对「待复现清单」里某一条的判定结果（清单见 prompts/detect.py 的 build_detect_prompt）。

    outcome 故意**没有** "wrong_again"（又犯了）这个值：再犯已经由 errors 列表表达了，
    同一个事实两处表达必然漂移（模型写了 errors 却忘写 reviews、或反过来）。
    """

    item: int  # 清单序号，从 1 起（对应清单里的编号；越界由路由防御）
    outcome: Literal["used_correctly", "not_attempted"]  # 正确用上了 / 这条消息压根没涉及


class DetectOutput(ErrorList):
    """detect 的完整输出 = 错误列表 + 清单判定 + 场景节点判定（M3.1）。

    继承 ErrorList（class 子类(父类) 📘[手册:⑪]）→ /detect 路由的 response_model
    （DetectResponse，见下）序列化时会把多出来的 reviews 字段过滤掉。
    """

    reviews: list[ReviewOutcome] = []  # 清单为空时模型不用输出，默认空列表
    # M3.1：最后一条用户消息是否完成了「当前场景节点的期待」（prompts/detect.py 的节点判定小节）。
    # None = 这次调用没带节点（自由聊天 / 老路径），模型不用输出。
    beat_completed: bool | None = None


class DetectResponse(ErrorList):
    """POST /detect 的对外响应形状 = 错误列表 + beat_completed（M3.1 起）。

    和 DetectOutput 的区别：不含 reviews——判定结果只用于服务端 SRS 回写，
    不外露给前端。前端拿 beat_completed 决定要不要把 beat 指针 +1。
    """

    beat_completed: bool | None = None  # 无场景时是 None，前端只认 true


# ── M3-e：弱点仪表盘的数据形状（GET /errors 的响应）─────────────────


class StoredErrorOut(BaseModel):
    """一条错误记录的对外形状：错误内容 + 复犯次数 + SRS 掌握进度。

    和表模型 StoredError 的区别：不暴露 id / user_id / dedup_key 这些存储细节。
    没有 explanation 的"必须日语"校验——数据进库前已在识别层校验过，读出来直接返回。
    """

    # from_attributes=True：允许用 model_validate(数据库行) 直接从 ORM 对象的**属性**
    # 读值建模型（默认只接受 dict）。📘[手册:㉝]
    model_config = ConfigDict(from_attributes=True)

    # M4.7：外露 id，前端「✓ 我会了」按钮据此调 POST /errors/{id}/reviewed。
    # （之前弱点面板只读不写不需要 id；加了手动逃生阀后必须能定位到具体行。）
    id: int
    type: ErrorType
    original: str  # 最近一次犯这个错时的原话
    correction: str
    explanation: str
    occurrence_count: int  # 犯了几次
    mastery_state: Literal["to_review", "learning", "mastered"]  # SRS 掌握度
    interval_days: float  # 当前复习间隔（天）
    next_review_at: datetime  # 下次该复习的时间（naive UTC）
    last_seen_at: datetime  # 最近一次犯错时间（naive UTC）
