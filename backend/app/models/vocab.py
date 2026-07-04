"""数据库表模型：生词本条目 VocabItem（M4.5）。

M4.5 的核心思路：VocabItem 是 StoredError 的**兄弟表**——同一套 SRS（间隔重复）字段，
共用 services/srs.py 的纯函数调度器。错误记忆是"反应式"的（只抓你用过且错的），
生词本补上盲区：让用户**主动收集/学习新词**，用同一台引擎复习。

和 schemas/vocab.py（DTO）的区别，与 error 那对完全同构：
- **schemas/vocab.py（DTO）**：API 收发 / 喂给 LLM 的"数据形状"（带面向 LLM 的校验，如日语释义）。
- **本文件（表行）**：数据库里"一行"长啥样。多了 id / user_id / added_at 等存储字段。

SRS 五字段（mastery_state / ease_factor / interval_days / next_review_at）命名与 StoredError
**完全一致**——这不是巧合，是刻意对齐，好让 vocab_store._apply_srs 能直接把行喂给
srs.SrsState，不用做字段改名的搬运。

📘 本文件涉及的难语法：㉖ SQLModel 表模型（Field / 主键 / 索引 / 外键）/
   ㉚ 表级约束（__table_args__ / UniqueConstraint）—— 详见 PYTHON_NOTES.md
"""

from datetime import UTC, datetime

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel

# SRS 初始参数从调度器引用（srs.py 只依赖标准库，不会反过来 import 本模块 → 无循环导入）。
# 和 StoredError 一样，避免"库里裸写 2.0、srs.py 也写 2.0"这种两份真相。
from app.services.srs import EASE_DEFAULT


class VocabItem(SQLModel, table=True):
    """生词本的一条记录：一个用户想学/正在学的一个中文词。

    source 三态记录"这词怎么来的"：manual（手动加）/ suggested（小梅推荐后用户勾选）/
    clicked（对话中点词加入——本期数据模型保留枚举值，但接线留给 M4.6 的点词查义）。
    """

    __tablename__ = "vocab_items"  # type: ignore[assignment]  # SQLAlchemy 把它标成 declared_attr，实际接受 str

    # __table_args__：给整张表加约束。📘[手册:㉚] UniqueConstraint(user_id, word)：
    # 数据库层面保证「同一用户同一个词只有一行」——同一个词反复收没意义（不像错误要累计次数）。
    # 应用层"先查再插"在并发下会漏，唯一约束是最后一道防线（同 error_store 的 dedup 教训）。
    __table_args__ = (UniqueConstraint("user_id", "word"),)

    id: int | None = Field(default=None, primary_key=True)  # 自增主键（None=由数据库分配）
    user_id: str = Field(index=True, foreign_key="users.id")  # 按用户查 → 建索引
    word: str  # 中文词（如「银行」「打招呼」）
    pinyin: str  # 带调拼音（pypinyin 词级消歧，如「yín háng」）
    meaning_ja: str  # 日语释义（面向日本学习者；补词时 LLM 产出、schema 层校验含假名）
    # source 的取值约束在 API 层（schemas.AddVocabRequest 走 manual、suggest 走 suggested）保证，
    # 库里存成普通字符串即可（同 StoredError.type 的处理）。
    source: str = Field(default="manual")  # clicked | manual | suggested

    # ── SRS（间隔重复）状态。命名与 StoredError 完全一致 → 直接喂 srs.SrsState。──
    # 默认值 = srs.initial_state 的三态（待复习、系数默认、立刻到期）；但为让 added_at 与
    # next_review_at 用同一个"现在"，add_vocab 里会显式调 srs.initial_state(now) 覆盖，
    # 这里的默认只是"绕过服务层直插时"的兜底。
    mastery_state: str = Field(default="to_review")  # to_review | learning | mastered
    ease_factor: float = Field(default=EASE_DEFAULT)  # 间隔系数（真相源在 srs.py）
    interval_days: float = Field(default=0.0)  # 当前复习间隔（天）；0 = 还没排过
    # 下次该复习的时间。due_vocab 按 "next_review_at <= now" 捞到期项 → 建索引。
    next_review_at: datetime = Field(default_factory=lambda: datetime.now(UTC), index=True)
    added_at: datetime = Field(default_factory=lambda: datetime.now(UTC))  # 加入生词本的时间

    # ── 浮现节流（M4.7 一期）：与 StoredError 完全同构（同名两列，共用一套逻辑）──────
    # last_surfaced_at：最近一次被回灌进自由聊天的时间；None = 从没浮现过。
    # due_vocab(respect_cooldown=True) 用它叠加冷却过滤，防每 session 都把同一个词塞进对话。
    last_surfaced_at: datetime | None = Field(default=None)
    surfaced_count: int = Field(default=0)  # 累计被浮现次数（错误侧有 K 推进，生词侧目前只计数）
