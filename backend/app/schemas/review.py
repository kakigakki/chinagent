"""翻卡复习模式的数据形状（DTO）（M4.7 二期 B）。

放在 schemas/：路由拿它做请求校验、service/LLM 拿它当"想要的输出结构"、响应拿它序列化。
和 error / vocab 那两对同分工：本文件管"对外/对前端的形状"，表模型（models/error.py /
models/vocab.py）管"库里一行长啥样"。

复习是一叠"卡片"：每张卡要么是**一个错误点**（kind='error'，ref=dedup_key），要么是
**一个生词**（kind='vocab'，ref=word）。卡上带小梅出的题（question），外加一组"揭示用"的
可选字段（答错时给用户看正确说法/词义）。这些字段按 kind 只填相关的一半，另一半留空串。

**完全独立于 detect / beat / 目标判官 / 生词判官**：另起的 schema，那些一字不动。

📘 本文件涉及的难语法：⑪ Pydantic模型 / ⑲ Literal —— 详见 PYTHON_NOTES.md
"""

from typing import Literal

from pydantic import BaseModel

# 复习卡的两种来源：错误点 / 生词。合并成一叠一起刷（design.md）。
ReviewKind = Literal["error", "vocab"]
# 开场选量三档：少 / 中 / 大。真实张数由 service 的 SIZE_MAP 决定。
ReviewSize = Literal["small", "medium", "large"]


class ReviewCard(BaseModel):
    """一张复习卡：来源(kind) + 引用键(ref) + 小梅出的题(question) + 揭示用可选字段。

    ref 是 SRS 推进/回查时的"钥匙"：错误卡 = dedup_key（type|归一化正确说法），
    生词卡 = word。前端答题时把整张卡回传，grade 端点按 kind+ref 找回原项。

    揭示字段（answer 判错时给用户看正确说法/词义）按 kind 只填一半、另一半留空串：
    - 错误卡：original / correction / explanation / error_type。
    - 生词卡：word / pinyin / meaning_ja。
    默认空串（不是 None）——前端拿到统一是字符串，少一层判空。
    """

    kind: ReviewKind
    ref: str  # 错误=dedup_key / 生词=word
    question: str  # 小梅出的题（中文）

    # 错误卡的揭示字段
    original: str = ""
    correction: str = ""
    explanation: str = ""
    error_type: str = ""

    # 生词卡的揭示字段
    word: str = ""
    pinyin: str = ""
    meaning_ja: str = ""


class ReviewStartRequest(BaseModel):
    """POST /review/start 的请求体：选一档复习量（少/中/大 → SIZE_MAP 映射成张数）。"""

    size: ReviewSize


class ReviewDeck(BaseModel):
    """POST /review/start 的响应：整叠复习卡（一次发牌，前端翻卡答题）。"""

    cards: list[ReviewCard]


class GradeRequest(BaseModel):
    """POST /review/grade 的请求体：一张卡 + 用户作答。

    kind+ref 让后端按来源找回原项（error_store._find_error / vocab_store._find_vocab）；
    question 让判官知道"这题考的是什么"（前端把发牌时那张卡的题原样带回）。
    """

    kind: ReviewKind
    ref: str
    question: str
    answer: str


class GradeResult(BaseModel):
    """POST /review/grade 的响应：判对错 + 一句面向用户的**日语**反馈。

    correct=True 时 service 已顺手把该项按"答对"推进了 SRS（间隔拉长）。
    feedback：对→简短夸奖；错→点出问题 + 给正确说法/提示（都日语，见 REVIEW_GRADE_PROMPT）。
    """

    correct: bool
    feedback: str


class ReviewSummary(BaseModel):
    """GET /review/summary 的响应：到期待复习的数量（错误 + 生词），供入口徽章显示。

    放宽 cooldown 只按 next_review_at ≤ now 计数（design.md）。total = due_errors + due_vocab。
    """

    due_errors: int
    due_vocab: int
    total: int
