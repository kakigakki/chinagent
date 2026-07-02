"""错误记录的仓储层：按 user_id 把识别出的错误落库 / 读取。

把"怎么存怎么查"收在这一层，路由只调这里的函数、不直接拼 SQL。

M3-a（去重 + occurrence_count）：同一个"错误点"反复犯，不再每次插新行，而是累计次数。
"是不是同一个错误点"由 dedup_key 判断 = (type + 归一化的正确说法)。SRS 调度留给 M3-b。

📘 本文件涉及的难语法：㉗ SQLModel 增删查（Session / select / col）—— 详见 PYTHON_NOTES.md
"""

import re
from datetime import UTC, datetime

from sqlmodel import Session, col, select

from app.models.error import StoredError, User
from app.schemas.error import ErrorRecord


def _normalize(text: str) -> str:
    """归一化文本，用来判断"是不是同一句话"：去掉所有空白 + 去掉句末标点。

    这样 "我去了公园。"、" 我去了公园 "、"我去了公园" 会被当成同一个，不会因为
    一个标点或空格就被算成两个不同的错误点。中文词间一般无空格，全去掉最稳。
    """
    text = re.sub(r"\s+", "", text)  # 压掉所有空白（含首尾、中间）
    return text.rstrip("。！？、，.!?,")  # 去掉句末常见标点


def _dedup_key(error: ErrorRecord) -> str:
    """错误点去重键 = 类型 + 归一化的"正确说法"。同一个正确说法被反复纠 = 同一个点。"""
    return f"{error.type}|{_normalize(error.correction)}"


def ensure_user(session: Session, user_id: str) -> None:
    """没这个用户就建一条（最小"注册"）。session.get 按主键查，命中返回对象、没有返回 None。"""
    if session.get(User, user_id) is None:
        session.add(User(id=user_id))
        session.commit()


def save_errors(session: Session, user_id: str, errors: list[ErrorRecord]) -> None:
    """把一轮识别出的错误落库，按错误点去重累计（UPSERT：有就更新、没有就插入）。"""
    if not errors:
        return  # 没有错就不碰数据库（也不会无谓地建用户）
    ensure_user(session, user_id)
    for e in errors:
        key = _dedup_key(e)
        # 先查这个用户下有没有同一个错误点。.first() 取第一条或 None。
        # 注意：SQLModel/SQLAlchemy 默认 autoflush——查询前会把本轮已 add 但未 commit 的行
        # 也刷进事务，所以同一批里出现两条相同错误点也能正确累计到同一行。
        existing = session.exec(
            select(StoredError).where(
                StoredError.user_id == user_id,
                StoredError.dedup_key == key,
            )
        ).first()
        if existing is None:
            # 首次见到这个错误点：插一行，occurrence_count 默认 1。
            session.add(
                StoredError(
                    user_id=user_id,
                    type=e.type,
                    original=e.original,
                    correction=e.correction,
                    explanation=e.explanation,
                    dedup_key=key,
                )
            )
        else:
            # 复犯：不插新行，次数 +1、刷新"最近一次"，并把原话/解释更新成最新这次。
            existing.occurrence_count += 1
            existing.last_seen_at = datetime.now(UTC)
            existing.original = e.original
            existing.explanation = e.explanation
            session.add(existing)  # 把改动登记进会话（已被追踪的对象其实可省，写出来更直白）
    session.commit()  # 一次性提交这一轮的所有增改


def list_errors(session: Session, user_id: str) -> list[StoredError]:
    """取某用户的所有错误，最近犯的在前（按 last_seen_at 倒序）。

    select(...).where(...).order_by(...) 是 SQLAlchemy 2.x / SQLModel 的查询写法。
    col() 把模型字段包成"列对象"，让 .desc() 这类列方法有正确的类型（不写 col 也能跑，
    但类型检查会抱怨）。
    """
    stmt = (
        select(StoredError)
        .where(StoredError.user_id == user_id)
        .order_by(col(StoredError.last_seen_at).desc())
    )
    return list(session.exec(stmt).all())
