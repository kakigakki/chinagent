"""错误记录的仓储层（M2.5）：按 user_id 把识别出的错误落库 / 读取。

把"怎么存怎么查"收在这一层，路由只调这里的函数、不直接拼 SQL。M3 会在这层之上加
去重 / occurrence_count（区分首次犯错 vs 复犯）/ SRS 调度——届时改这里、不动路由。

📘 本文件涉及的难语法：㉗ SQLModel 增删查（Session / select / col）—— 详见 PYTHON_NOTES.md
"""

from sqlmodel import Session, col, select

from app.models.error import StoredError, User
from app.schemas.error import ErrorRecord


def ensure_user(session: Session, user_id: str) -> None:
    """没这个用户就建一条（最小"注册"）。session.get 按主键查，命中返回对象、没有返回 None。"""
    if session.get(User, user_id) is None:
        session.add(User(id=user_id))
        session.commit()


def save_errors(session: Session, user_id: str, errors: list[ErrorRecord]) -> None:
    """把一轮识别出的错误逐条落库。M2.5 先不去重（那是 M3 的事）。"""
    if not errors:
        return  # 没有错就不碰数据库（也不会无谓地建用户）
    ensure_user(session, user_id)
    for e in errors:
        session.add(
            StoredError(
                user_id=user_id,
                type=e.type,
                original=e.original,
                correction=e.correction,
                explanation=e.explanation,
            )
        )
    session.commit()  # 一次性提交这一轮的所有错误


def list_errors(session: Session, user_id: str) -> list[StoredError]:
    """取某用户的所有错误，最新的在前。

    select(...).where(...).order_by(...) 是 SQLAlchemy 2.x / SQLModel 的查询写法。
    col() 把模型字段包成"列对象"，让 .desc() 这类列方法有正确的类型（不写 col 也能跑，
    但类型检查会抱怨）。
    """
    stmt = (
        select(StoredError)
        .where(StoredError.user_id == user_id)
        .order_by(col(StoredError.created_at).desc())
    )
    return list(session.exec(stmt).all())
