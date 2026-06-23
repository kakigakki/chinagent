"""数据库连接与会话（SQLite + SQLModel）。

这一层是你学「持久化 / ORM」的地方：
- engine：整个进程一个，管理到数据库的连接池。
- init_db()：按表模型建表（首次启动时）。
- get_session()：FastAPI 依赖，每个请求开一个 Session、请求结束自动关闭。

SQLModel = Pydantic + SQLAlchemy 合体（同一个 FastAPI 作者写的）：表模型用 Pydantic 风格声明，
底层是 SQLAlchemy。所以你已有的 Pydantic 功底基本能直接迁过来。

📘 本文件涉及的难语法：① 导入 / ④ yield（依赖里的"用完收尾"）/ ㉓ with —— 详见 PYTHON_NOTES.md
"""

from collections.abc import Iterator

from sqlmodel import Session, SQLModel, create_engine

from app.core.config import settings

# check_same_thread=False：SQLite 默认禁止"连接跨线程使用"。FastAPI 用线程池处理请求，
# 不放开会报错。放开是安全的——因为我们每个请求开一个独立 Session（见 get_session）。
engine = create_engine(settings.database_url, connect_args={"check_same_thread": False})


def init_db() -> None:
    """建表（已存在则跳过）。应用启动时调一次。

    关键：必须先 import 模型模块，表类才会"登记"到 SQLModel.metadata，create_all 才知道要建哪些表。
    """
    from app import models  # noqa: F401  仅为触发表模型定义、登记进 metadata

    SQLModel.metadata.create_all(engine)


def get_session() -> Iterator[Session]:
    """FastAPI 依赖：`session: Session = Depends(get_session)`。

    用 yield 写的依赖 = 进入请求时开 Session，请求处理完（yield 之后）自动关闭。
    和上下文管理器同一个套路。📘[手册:④/㉓]
    """
    with Session(engine) as session:
        yield session
