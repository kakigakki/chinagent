"""场景脚本的数据模型（Pydantic）。

只放「形状」；脚本库数据和引擎逻辑在 services/scripts.py。内置脚本与将来的
自定义脚本（M5）共用这一个结构。

📘 本文件涉及的难语法：② 类型注解 / ⑩ 取默认值 / ⑪ Pydantic模型 —— 详见 PYTHON_NOTES.md
"""

from pydantic import BaseModel, Field

from app.schemas.chat import Message


# 一个「对话节点」。脚本不写逐字稿，只写「这一步要干什么」，具体台词由 LLM 现场生成。
class Beat(BaseModel):
    intent: str  # 这一步要把对话推进到什么程度
    ai_prompt: str  # AI 这一步大致要说/问什么（方向，不是台词）
    expect: str  # 期待用户产出什么
    # 场景日语化：intent 的日语版（仅前端草稿预览显示用；LLM 侧仍用中文 intent）。空 → 回退中文。
    intent_ja: str = ""


class Script(BaseModel):
    id: str  # 唯一标识，如 "d1"
    title: str
    category: str  # business | daily | travel | social | interest | custom
    hsk_level: int  # HSK 等级 1~6，前端「按等级分组」用（M5 新增）📘[手册:②]
    level_range: str  # 展示用难度基准，如 "HSK 3"（hsk_level 的字符串门面）
    goal: str  # 用户要完成的沟通任务（一句话，喂 prompt 用，保留不动）
    # goals（本任务新增）：1~3 个**用户可见**的小目标（勾选清单/胜利条件），短句、可判定。
    # 和 goal（整体一句话，继续喂 prompt）分开——goals 是任务条，前端逐条打勾、全勾即通关。
    # default_factory=list：旧数据 / 缺 goals 的自定义脚本 payload 反序列化成 []，不炸。📘[手册:⑩]
    goals: list[str] = Field(default_factory=list)
    roles: str  # AI 扮演谁 / 用户扮演谁
    target_points: list[str]  # 本场景要重点练/埋的语法·词汇·同形異義語
    interference_notes: str  # 对日本学习者的母语干扰提醒
    beats: list[Beat]  # 对话节点列表（按顺序推进）
    branches: str  # 自适应分支说明
    success: str  # 完成标志
    adapt_rules: str | None = None  # 留空就用引擎里的通用规则 📘[手册:②⑩]
    # ── 场景日语化（本任务新增）：用户可见字段的日语版。均可选、默认空 → 缺则前端回退中文。
    # LLM 侧（build_script_system_prompt / detect / 目标判官）一律只用上面的中文字段，不碰这些。
    # goals_ja 与 goals **同序同长**（第 i 项日语对应第 i 个中文目标）。
    title_ja: str = ""
    goal_ja: str = ""
    roles_ja: str = ""
    goals_ja: list[str] = Field(default_factory=list)


class GenerateScriptRequest(BaseModel):
    """POST /scripts/generate 的请求体（M5 Part B）：用户想练的场景 + 目标难度。

    校验在这层做（同 ChatRequest 的口径）：description 限 1~200 字、hsk_level 限 1~6，
    非法输入直接 422 拦下，不流进 LLM 调用。📘[手册:⑲]
    """

    # 自然语言场景描述。min_length=1 挡空串；max_length=200 挡"贴一整篇文章进来"。
    description: str = Field(min_length=1, max_length=200)
    # 目标 HSK 难度（1~6）。ge/le 把越界值挡在校验层。
    hsk_level: int = Field(ge=1, le=6)


# ── 目标清单 / 通关（本任务新增，和 detect / beat 完全并行、互不侵犯）────────────
class GoalProgressRequest(BaseModel):
    """POST /scripts/{id}/progress 的请求体：把当前对话历史送去给「目标判官」判定。

    messages 复用 chat 的 Message（同一套 role/content 形状），前端每轮用户发言后并排调一次。
    """

    messages: list[Message]


class GoalProgressResult(BaseModel):
    """判官返回：对齐脚本 goals 顺序的达成布尔列表（第 i 项对应第 i 个 goal 是否已达成）。

    判定是**锦上添花**——脚本没 goals / 拿不到脚本 / 判官抽风时，路由都返回一个「不点亮」
    的安全值（[] 或全 False），绝不打断对话。长度 == len(script.goals)。
    """

    goals_met: list[bool]


class CompleteResult(BaseModel):
    """POST /scripts/{id}/complete 返回：这个脚本被该用户完成过的**累计次数**（含本次）。"""

    script_id: str
    times_completed: int


class CompletionsResult(BaseModel):
    """GET /scripts/completions 返回：{script_id: 完成次数}，给场景列表打「已通关 ✓」徽章用。"""

    completions: dict[str, int]
