"""错误记录的仓储层：按 user_id 把识别出的错误落库 / 读取。

把"怎么存怎么查"收在这一层，路由只调这里的函数、不直接拼 SQL。

M3-a（去重 + occurrence_count）：同一个"错误点"反复犯，不再每次插新行，而是累计次数。
"是不是同一个错误点"由 dedup_key 判断 = (type + 归一化的正确说法)。
M3-c/d（SRS 接线）：本层还负责把 srs.py 纯函数算出的新状态**写回数据库行**——
- due_errors()：捞"到期该复习"的错误点（回灌给对话 / detect 清单都用它，保证两边一致）。
- 复犯（_upsert_error 的更新分支）→ schedule(correct=False)：间隔缩短、退回待复习。
- mark_reviewed()：用户在对话里答对了 → schedule(correct=True)：间隔拉长、掌握度前进。

📘 本文件涉及的难语法：㉗ SQLModel 增删查（Session / select / col）/
   ㉚ 表级约束与并发 UPSERT（IntegrityError）—— 详见 PYTHON_NOTES.md
"""

import re
from datetime import UTC, datetime, timedelta

from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from app.models.error import StoredError, User
from app.schemas.error import ErrorRecord
from app.services import srs


def _normalize(text: str) -> str:
    """归一化文本，用来判断"是不是同一句话"：去掉所有空白 + 去掉句末标点。

    这样 "我去了公园。"、" 我去了公园 "、"我去了公园" 会被当成同一个，不会因为
    一个标点或空格就被算成两个不同的错误点。中文词间一般无空格，全去掉最稳。
    """
    text = re.sub(r"\s+", "", text)  # 压掉所有空白（含首尾、中间）
    return text.rstrip("。！？、，.!?,")  # 去掉句末常见标点


def dedup_key(error: ErrorRecord) -> str:
    """错误点去重键 = 类型 + 归一化的"正确说法"。同一个正确说法被反复纠 = 同一个点。

    公开函数（M3-d 起）：/detect 路由要用它判断「本轮识别出的错误 是不是 清单上同一个点」
    （同轮既答对又再犯时，以再犯为准，见 routers/errors.py）。
    """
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
    key = dedup_key(e)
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
    now = datetime.now(UTC)
    existing.occurrence_count += 1
    existing.last_seen_at = now
    existing.original = e.original
    existing.explanation = e.explanation
    # M3-c：复犯 = SRS 意义上的「答错」→ 间隔缩到半天、系数下调、退回待复习（很快再考）。
    _apply_srs(existing, correct=False, now=now)
    session.add(existing)  # 把改动登记进会话（已被追踪的对象其实可省，写出来更直白）
    session.commit()


# ── SRS 接线（M3-c/d）：srs.py 纯函数 ↔ StoredError 行 之间的"搬运工" ────────


def _apply_srs(row: StoredError, correct: bool, now: datetime) -> None:
    """把一行的 SRS 字段搬进调度器、算新状态、写回这一行。

    M4.5 起「搬字段 + 调 schedule」这套逻辑抽到了 srs.apply_to_row（鸭子类型，
    StoredError / VocabItem 共用一份），避免和 vocab_store 各存一份 schedule 调用早晚漂移。
    这里保留薄封装只为不改动本模块其它调用点（_upsert_error / mark_reviewed）的写法。
    """
    srs.apply_to_row(row, correct=correct, now=now)


def due_errors(
    session: Session,
    user_id: str,
    now: datetime,
    limit: int = 3,
    respect_cooldown: bool = False,
) -> list[StoredError]:
    """捞该用户「到期该复习」的错误点：next_review_at <= now，最早到期的在前，最多 limit 条。

    这是「小梅记得你的错」的取数入口：/chat/stream 用它拼「薄弱点复现」小节、
    /detect 用它拼「待复现清单」。limit 默认 3：回灌按条数计 token 成本（PRD §10 A7），宁少勿多。

    M4.7 一期加 respect_cooldown（防每 session 轰炸）：
    - True（/chat 注入用）：在"到期"之上再叠一层冷却过滤——只捞 last_surfaced_at 为空、
      或距上次浮现已超过 SURFACE_COOLDOWN_HOURS 的点。这样一个点浮现一次后，冷却期内即便
      仍到期也不会被再捞出来（同 session 后续消息 / 短时间内的新 session 都不会重复冒同一个点）。
    - False（默认，/detect 判定用）：**不看冷却**。因为 chat 和 detect 是并行请求、chat 刚把某点
      标记浮现，detect 仍要能判它这轮用对没——若 detect 也受冷却影响会把刚浮现的点排除、漏判。
      浮现的记录只在 chat 做（见 record_surfaced），detect 只读不写，两边不产生竞态、不双计。
    """
    conditions = [
        StoredError.user_id == user_id,
        col(StoredError.next_review_at) <= now,
    ]
    if respect_cooldown:
        # 冷却过滤：从没浮现过（NULL），或距上次浮现已超过冷却期，才算"可再浮现"。
        cooldown_before = now - timedelta(hours=srs.SURFACE_COOLDOWN_HOURS)
        conditions.append(
            or_(
                col(StoredError.last_surfaced_at).is_(None),
                col(StoredError.last_surfaced_at) <= cooldown_before,
            )
        )
    stmt = (
        select(StoredError)
        .where(*conditions)
        .order_by(col(StoredError.next_review_at).asc())
        .limit(limit)
    )
    return list(session.exec(stmt).all())


def record_surfaced(session: Session, user_id: str, dedup_keys: list[str], now: datetime) -> None:
    """记录这批点「刚被小梅考了一次」：置 last_surfaced_at=now、surfaced_count += 1。

    **只由 /chat/stream 注入时调用**（detect 不调，避免并行双计——见 due_errors 的注释）。
    顺带做 R4「防问了也白问」：其中 mastery_state 还停在 to_review、且被浮现次数已达
    OVEREXPOSED_K 的点，调 srs.apply_to_row(correct=True) 温和推进一档——考够 K 次还没在对话里
    自然用对，别让它永远卡待复习、每冷却期都来。key 对不上任何行就静默跳过（清单可能刚变）。
    """
    if not dedup_keys:
        return  # 没有要记录的点，不碰数据库
    stmt = select(StoredError).where(
        StoredError.user_id == user_id,
        col(StoredError.dedup_key).in_(dedup_keys),  # 一次查出所有命中的行 📘[手册:㉗]
    )
    for row in session.exec(stmt).all():
        row.last_surfaced_at = now
        row.surfaced_count += 1
        # R4：考够 K 次仍卡在待复习 → 当作"答对"温和推进（间隔拉长、掌握度前进），打破死循环。
        # 注意先自增再判断，用的是"含这次在内"的累计次数。
        if row.mastery_state == "to_review" and row.surfaced_count >= srs.OVEREXPOSED_K:
            _apply_srs(row, correct=True, now=now)
        session.add(row)
    session.commit()


def mark_reviewed_by_id(
    session: Session, user_id: str, item_id: int, now: datetime
) -> StoredError | None:
    """手动「我会了」（M4.7 R3 逃生阀，仿 vocab_store.mark_reviewed_by_id）：
    按 id 找到该用户的错误点 → 按「答对」推进 SRS → 返回更新后的行。

    用户在弱点面板点「✓ 我会了」= 自评已掌握，走和自动答对完全相同的 srs.apply_to_row(correct=True)。
    id 对不上 / 越权（不是自己的行）→ 返回 None（路由转 404）。
    """
    row = session.get(StoredError, item_id)
    if row is None or row.user_id != user_id:
        return None
    _apply_srs(row, correct=True, now=now)  # 复用引擎，同自动答对一条路
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def mark_reviewed(session: Session, user_id: str, dedup_keys: list[str], now: datetime) -> None:
    """用户在对话里**正确使用**了清单上的这些点 → 逐条按「答对」推进 SRS 并落库。

    调用方（routers/errors.py）负责先剔除"本轮又犯了同一个点"的 key（识别为准），
    这里只管无脑升级。key 对不上任何行就静默跳过（行可能刚被别处删改，不值得报错）。
    """
    if not dedup_keys:
        return  # 没有要升级的点，不碰数据库
    stmt = select(StoredError).where(
        StoredError.user_id == user_id,
        col(StoredError.dedup_key).in_(dedup_keys),  # IN (…)：一次查出所有命中的行 📘[手册:㉗]
    )
    for row in session.exec(stmt).all():
        _apply_srs(row, correct=True, now=now)
        session.add(row)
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
