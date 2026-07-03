"""错误记录的仓储层：按 user_id 把识别出的错误落库 / 读取。

把"怎么存怎么查"收在这一层，路由只调这里的函数、不直接拼 SQL。

M3-a（去重 + occurrence_count）：同一个"错误点"反复犯，不再每次插新行，而是累计次数。
"是不是同一个错误点"由 dedup_key 判断 = (type + 归一化的正确说法)。SRS 调度留给 M3-b。

📘 本文件涉及的难语法：㉗ SQLModel 增删查（Session / select / col）/
   ㉚ 表级约束与并发 UPSERT（IntegrityError）—— 详见 PYTHON_NOTES.md
"""

import re
from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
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
    """把一轮识别出的错误落库，按错误点去重累计（UPSERT：有就更新、没有就插入）。

    每个错误点各自提交一次（而不是攒一批最后一起 commit）：这样某一条撞上唯一约束时
    只需回滚它自己、转成更新，前面已提交的不受牵连——代价是多几次 commit，SQLite 无所谓。
    """
    if not errors:
        return  # 没有错就不碰数据库（也不会无谓地建用户）
    ensure_user(session, user_id)
    for e in errors:
        _upsert_error(session, user_id, e)


def _find_error(session: Session, user_id: str, key: str) -> StoredError | None:
    """查这个用户下有没有同一个错误点。.first() 取第一条或 None。"""
    return session.exec(
        select(StoredError).where(
            StoredError.user_id == user_id,
            StoredError.dedup_key == key,
        )
    ).first()


def _upsert_error(session: Session, user_id: str, e: ErrorRecord) -> None:
    """单个错误点的 UPSERT：没有就插入、有就累计（能承受并发）。

    "先查再插"在并发下有个空窗：两个请求同时查到"没有"→ 都去插。数据库的
    (user_id, dedup_key) 唯一约束会拒绝第二个插入（抛 IntegrityError）——我们捕获它、
    回滚、改走"复犯更新"路径。📘[手册:㉚] 选这种写法而不是 SQLite 方言的 ON CONFLICT：
    它全程是普通的 ORM 增查改 + 一次异常处理，和本项目其它代码一个味，好读好讲。
    """
    key = _dedup_key(e)
    existing = _find_error(session, user_id, key)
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
        try:
            session.commit()
            return
        except IntegrityError:
            # 并发对手在"我们查完之后、提交之前"抢先插了同一个错误点，撞了唯一约束。
            # rollback 撤销我们这次未遂的插入，然后重查（这次一定能查到对手插的那行）。
            session.rollback()
            existing = _find_error(session, user_id, key)
            if existing is None:
                raise  # 理论上不可能（约束冲突说明行已存在）；真到这儿就别吞，抛出去看日志

    # 复犯：不插新行，次数 +1、刷新"最近一次"，并把原话/解释更新成最新这次。
    existing.occurrence_count += 1
    existing.last_seen_at = datetime.now(UTC)
    existing.original = e.original
    existing.explanation = e.explanation
    session.add(existing)  # 把改动登记进会话（已被追踪的对象其实可省，写出来更直白）
    session.commit()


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
