"""脚本通关记录的仓储层（脚本目标清单——本任务新增）。

把「怎么存怎么查通关次数」收在这一层，路由只调这里、不直接拼 SQL（同 error_store / vocab_store）。
- record_completion：通关一次 → upsert（有就次数 +1、刷新 last；没有就新建 =1），返回新次数。
- list_completions：取该用户所有通关记录，{script_id: 次数}，给场景列表打「已通关 ✓」徽章用。

通关是低频、非并发的用户操作（比错误识别的并发 upsert 简单）——「先查再写」足够，无需
IntegrityError 兜底那套。

📘 本文件涉及的难语法：㉗ SQLModel 增删查（Session / select）—— 详见 PYTHON_NOTES.md
"""

from datetime import UTC, datetime

from sqlmodel import Session, select

from app.models.script_completion import ScriptCompletion
from app.services import error_store


def record_completion(session: Session, user_id: str, script_id: str) -> int:
    """记一次通关（upsert），返回**新的**累计通关次数（含本次）。

    ensure_user 先行（ScriptCompletion.user_id 有外键指向 users.id，借 error_store 已有的实现）。
    查 (user_id, script_id)：有就 times_completed+=1、last_completed_at=now；没有就新建 =1、
    first/last 都取 now。commit 后返回 times_completed。
    """
    error_store.ensure_user(session, user_id)  # 保证用户行存在（外键前提）
    now = datetime.now(UTC)
    row = session.exec(
        select(ScriptCompletion).where(
            ScriptCompletion.user_id == user_id,
            ScriptCompletion.script_id == script_id,
        )
    ).first()
    if row is None:
        # 第一次通关这个脚本：新建一行，次数 =1，first/last 都是现在。
        row = ScriptCompletion(
            user_id=user_id,
            script_id=script_id,
            times_completed=1,
            first_completed_at=now,
            last_completed_at=now,
        )
    else:
        # 重玩再通关：次数 +1、刷新最近一次（first 不动）。
        row.times_completed += 1
        row.last_completed_at = now
    session.add(row)
    session.commit()
    return row.times_completed


def list_completions(session: Session, user_id: str) -> dict[str, int]:
    """取该用户所有通关记录，返回 {script_id: 通关次数}（给场景列表徽章用）。"""
    rows = session.exec(select(ScriptCompletion).where(ScriptCompletion.user_id == user_id)).all()
    return {r.script_id: r.times_completed for r in rows}
