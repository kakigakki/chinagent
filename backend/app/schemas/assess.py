"""水平测评的数据模型（M5 Part C 重做：自适应诊断问答）。

旧方案（被动估档：扒历史对话交 LLM 猜档）已废弃。现在小梅**主动**发起一段诊断问答：
逐题提问、按用户表现自适应升/降档，≤6 题后给出 HSK 档位 + 日语理由。

无状态设计：前端持有整段问答历史（QAPair 列表），每回合把「已问答」整包发来；
后端只做「看历史 → 出下一题 或 收尾定档」，不落库。

- QAPair：一问一答（小梅的题 + 用户的答）。
- AssessTurnRequest.qa：已问答历史；**空列表 = 开场**，后端返回第 1 题。
- AssessTurn 既是 LLM 输出结构，又直接当 API 返回形状（同 ErrorList 的用法）——
  Pydantic 模型是唯一真相源，两分支的必填项（done=True 要档位+理由 / done=False 要题目）
  都写成校验；校验不过 instructor 会让模型重做。

📘 本文件涉及的难语法：⑪ Pydantic模型 / ㉒ field_validator / model_validator —— 详见 PYTHON_NOTES.md
"""

import re

from pydantic import BaseModel, Field, model_validator

# 平假名 + 片假名区间（同 schemas/error.py 的思路）：reason 面向日本用户、必须是日语，
# "有没有假名"是"是不是日语"的可靠信号。
_KANA = re.compile(r"[぀-ヿ]")


class QAPair(BaseModel):
    """一问一答：小梅的题（中文）+ 用户的答。"""

    question: str  # 小梅这一轮问的题（中文口语）
    answer: str  # 用户对这一题的回答


class AssessTurnRequest(BaseModel):
    """一个诊断回合的输入：目前为止的问答历史。

    Field(default_factory=list)：qa 缺省是空列表——**空 = 开场**，后端据此返回第 1 题。
    （用 default_factory 而非 `= []`，避免可变默认值被多个实例共享的经典坑。）
    """

    qa: list[QAPair] = Field(default_factory=list)


class AssessTurn(BaseModel):
    """一个诊断回合的输出（也是 LLM 的产出结构）：要么出下一题，要么收尾定档。

    两分支互斥，靠下面的 model_validator 强制：
    - done=False：还要继续问 → 必须带 question（小梅的下一题）。
    - done=True ：已定档     → 必须带 hsk_level(1~6) + reason（日语理由）。
    """

    done: bool  # False=还要继续问；True=已定档收尾
    question: str | None = None  # done=False 时：小梅的下一题（中文、口语、有针对性）
    hsk_level: int | None = None  # done=True 时：估出的 HSK 档位（1~6）
    reason: str | None = None  # done=True 时：面向用户的日语理由（かな交じり）

    # ── 一处校验两分支 ──────────────────────────────────────────────
    # @model_validator(mode="after")：整个模型建好后再跑，能同时看多个字段（单字段的
    # field_validator 做不到跨字段判断）。校验不过 raise ValueError，instructor 把报错
    # 喂回模型让它重做（直到合规或用尽 max_retries）。📘[手册:㉒]
    @model_validator(mode="after")
    def _check_branch(self) -> "AssessTurn":
        if self.done:
            # 收尾分支：档位必须在 1~6（这里手校，因为字段是 Optional 不好直接挂 ge/le）。
            if self.hsk_level is None or not (1 <= self.hsk_level <= 6):
                raise ValueError("done=true のときは hsk_level（1〜6 の整数）が必要です")
            # 理由必须是日语（かな交じり）——面向日本用户展示。
            if not self.reason or not _KANA.search(self.reason):
                raise ValueError("done=true のときは reason を日本語（かな交じり）で書いてください")
        else:
            # 继续问分支：必须给出下一题（非空）。
            if not self.question or not self.question.strip():
                raise ValueError("done=false のときは question（次の質問）が必要です")
        return self
