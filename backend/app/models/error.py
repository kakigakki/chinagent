"""数据库表模型（SQLModel，table=True）。

和 schemas/error.py 的区别——这是 M2.5 的一个关键概念，别混：
- **schemas/error.py（DTO）**：API 收发 / 喂给 LLM 的"数据形状"。带了"explanation 必须日语"
  之类面向 LLM 输出的校验。
- **本文件（表行）**：数据库里"一行"长啥样。多了 id / user_id / created_at 等存储字段；
  不需要那些面向 LLM 的校验（数据进库前已在 API 层校验过）。

SQLModel 让两者都用 Pydantic 风格写，但 `table=True` 的才映射成数据库表。

📘 本文件涉及的难语法：㉖ SQLModel 表模型（Field / 主键 / 索引 / 外键）/
   ㉚ 表级约束（__table_args__ / UniqueConstraint）—— 详见 PYTHON_NOTES.md
"""

from datetime import UTC, datetime

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel

# SRS 参数从调度器引用（srs.py 只依赖标准库，不会反过来 import 本模块 → 无循环导入）。
# 以前这里裸写 2.0，和 srs.EASE_DEFAULT 是两份真相——改一处忘另一处就失同步了。
from app.services.srs import EASE_DEFAULT


class User(SQLModel, table=True):
    """最小"用户"：M2.5 先不做正式登录，id 就是前端 localStorage 生成的 uuid。"""

    __tablename__ = "users"  # type: ignore[assignment]  # SQLAlchemy 把它标成 declared_attr，实际接受 str

    id: str = Field(primary_key=True)  # 前端生成的 uuid（不是自增）
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class StoredError(SQLModel, table=True):
    """落库的一条错误记录。

    M2.5 只是"流水账"：每犯一次插一行。M3-a 起改成**按错误点聚合**：同一个错误点
    （type + 归一化的"正确说法"，见 services/error_store.py 的 dedup_key）反复犯，不再插新行，
    而是累计 occurrence_count、刷新 last_seen_at——这就是"区分首犯 vs 复犯"的地基。
    SRS 字段（mastery_state / next_review_at / ease_factor）留给 M3-b。
    """

    __tablename__ = "error_records"  # type: ignore[assignment]

    # __table_args__：给整张表加约束（跨多列的约束没法写在单个 Field 上）。📘[手册:㉚]
    # UniqueConstraint(user_id, dedup_key)：数据库层面保证「同一用户同一错误点只有一行」。
    # 应用层的"先查再插"在**并发**下会漏（两个请求同时查到"没有"→ 都插）；唯一约束是
    # 最后一道防线——第二个插入会被数据库拒绝（IntegrityError），由 error_store 转成更新。
    __table_args__ = (UniqueConstraint("user_id", "dedup_key"),)

    id: int | None = Field(default=None, primary_key=True)  # 自增主键（None=由数据库分配）
    user_id: str = Field(index=True, foreign_key="users.id")  # 按用户查 → 建索引
    # type 的 Literal 约束在 API 层（schemas.ErrorRecord）已强制，库里存成普通字符串即可。
    type: str
    original: str  # 最近一次犯这个错时的原话（复犯会更新成最新那句）
    correction: str
    explanation: str
    # 去重键：归一化的 "type|correction"。同一用户下用它判断"是不是同一个错误点"。
    # 建索引——每轮 detect 都要按 (user_id, dedup_key) 查一次，索引让这个查找快。
    dedup_key: str = Field(index=True)
    occurrence_count: int = Field(default=1)  # 犯了几次（首犯=1，复犯每次 +1）
    first_seen_at: datetime = Field(default_factory=lambda: datetime.now(UTC))  # 首次犯错时间
    # 最近一次犯错时间：复犯时刷新。列表按它倒序（最近犯的排前面）。
    last_seen_at: datetime = Field(default_factory=lambda: datetime.now(UTC), index=True)

    # ── SRS（间隔重复）状态（M3-b）。调度逻辑在 services/srs.py，这里只是它的"落库形态"。──
    # 默认值 = 新错误点的初始状态（对应 srs.initial_state）：待复习、系数默认、立刻到期。
    mastery_state: str = Field(default="to_review")  # to_review | learning | mastered
    ease_factor: float = Field(default=EASE_DEFAULT)  # 间隔系数（真相源在 srs.py，这里只引用）
    interval_days: float = Field(default=0.0)  # 当前复习间隔（天）；0 = 还没排过
    # 下次该复习的时间。M3-c 要按 "next_review_at <= now" 捞到期项 → 建索引。
    next_review_at: datetime = Field(default_factory=lambda: datetime.now(UTC), index=True)

    # ── 浮现节流（M4.7 一期）：控制"到期了也别每 session 都冒"──────────────
    # last_surfaced_at：最近一次被小梅"考"（回灌进对话）的时间；None = 从没考过。
    # due_errors(respect_cooldown=True) 会用它叠加冷却过滤：距上次浮现 < SURFACE_COOLDOWN_HOURS
    # 的点即便到期也先不冒，杜绝一个 session 反复轰炸同一个点。
    last_surfaced_at: datetime | None = Field(default=None)
    # surfaced_count：累计被浮现的次数。用于 R4「浮现 K 次仍没判用对 → 温和推进」的死循环防御。
    surfaced_count: int = Field(default=0)
