"""数据库表模型（SQLModel，table=True）。

和 schemas/error.py 的区别——这是 M2.5 的一个关键概念，别混：
- **schemas/error.py（DTO）**：API 收发 / 喂给 LLM 的"数据形状"。带了"explanation 必须日语"
  之类面向 LLM 输出的校验。
- **本文件（表行）**：数据库里"一行"长啥样。多了 id / user_id / created_at 等存储字段；
  不需要那些面向 LLM 的校验（数据进库前已在 API 层校验过）。

SQLModel 让两者都用 Pydantic 风格写，但 `table=True` 的才映射成数据库表。

📘 本文件涉及的难语法：㉖ SQLModel 表模型（Field / 主键 / 索引 / 外键）—— 详见 PYTHON_NOTES.md
"""

from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


class User(SQLModel, table=True):
    """最小"用户"：M2.5 先不做正式登录，id 就是前端 localStorage 生成的 uuid。"""

    __tablename__ = "users"  # type: ignore[assignment]  # SQLAlchemy 把它标成 declared_attr，实际接受 str

    id: str = Field(primary_key=True)  # 前端生成的 uuid（不是自增）
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class StoredError(SQLModel, table=True):
    """落库的一条错误记录。M2.5 只存"识别出来的错误"；去重 / occurrence_count / SRS 留给 M3。"""

    __tablename__ = "error_records"  # type: ignore[assignment]

    id: int | None = Field(default=None, primary_key=True)  # 自增主键（None=由数据库分配）
    user_id: str = Field(index=True, foreign_key="users.id")  # 按用户查 → 建索引
    # type 的 Literal 约束在 API 层（schemas.ErrorRecord）已强制，库里存成普通字符串即可。
    type: str
    original: str
    correction: str
    explanation: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), index=True)
