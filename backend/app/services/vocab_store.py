"""生词本的仓储层（M4.5）：按 user_id 收词 / 列表 / 删词 / 捞到期 / 标记已复习。

这一层是 error_store 的**镜像**——同样的 UPSERT（并发安全）、同样的 due 查询、同样的
「答对了就推进 SRS」。差别只在业务语义：
- error_store 的一行是"一个错误点"，去重键是 type + 归一化的正确说法，复犯要累计次数。
- 本层的一行是"一个生词"，去重键就是 (user_id, word)，同一个词**重复收就忽略**
  （不累计，也不覆盖用户已有的学习进度——他学到一半你不能把间隔清零）。

SRS 逻辑一行不重写：`srs.apply_to_row`（M4.5 从 error_store 抽出的鸭子类型共用件）
和 `srs.initial_state` 现成拿来用，VocabItem 的四个 SRS 字段命名和 StoredError 一致，直接喂。

📘 本文件涉及的难语法：㉗ SQLModel 增删查（Session / select / col）/
   ㉚ 表级约束与并发 UPSERT（IntegrityError）—— 详见 PYTHON_NOTES.md
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from app.models.vocab import VocabItem
from app.services import error_store, srs


def add_vocab(
    session: Session,
    user_id: str,
    word: str,
    pinyin: str,
    meaning_ja: str,
    source: str = "manual",
) -> VocabItem:
    """把一个词加进生词本（UPSERT：已有就原样返回、不覆盖学习进度；没有就插入）。

    新词的初始 SRS 用 `srs.initial_state(now)` 定（待复习 + 立刻到期），这样它会被
    due_vocab 第一时间捞到、尽快在对话里复现一次——和错误点"发现即到期"同一套路。
    并发下"先查再插"有空窗（两个请求都查到没有 → 都插），靠 (user_id, word) 唯一约束
    兜底：第二个插入撞 IntegrityError → 回滚、重查、返回对手插的那行。📘[手册:㉚]
    """
    ensure_user(session, user_id)  # 生词本可能先于任何错误产生，得保证用户行存在（外键）
    existing = _find_vocab(session, user_id, word)
    if existing is not None:
        return existing  # 同词不重收：原样返回，绝不动它的 SRS 进度

    now = datetime.now(UTC)  # 全程 UTC，和 error_store 口径一致
    init = srs.initial_state(now)  # 复用引擎：新词的初始 SRS 状态（纯函数算出）
    item = VocabItem(
        user_id=user_id,
        word=word,
        pinyin=pinyin,
        meaning_ja=meaning_ja,
        source=source,
        mastery_state=init.mastery_state,
        ease_factor=init.ease_factor,
        interval_days=init.interval_days,
        next_review_at=init.next_review_at,
        added_at=now,
    )
    session.add(item)
    try:
        session.commit()
        session.refresh(item)  # 回填自增 id（返回给路由做 VocabOut）
        return item
    except IntegrityError:
        # 并发对手在"我们查完之后、提交之前"抢先插了同一个词，撞了唯一约束。
        # rollback 撤销我们这次未遂的插入，重查一定能查到对手插的那行。
        session.rollback()
        again = _find_vocab(session, user_id, word)
        if again is None:
            raise  # 理论上不可能（约束冲突说明行已存在）；真到这儿别吞，抛出去看日志
        return again


def _find_vocab(session: Session, user_id: str, word: str) -> VocabItem | None:
    """查这个用户有没有收过这个词。.first() 取第一条或 None。"""
    return session.exec(
        select(VocabItem).where(
            VocabItem.user_id == user_id,
            VocabItem.word == word,
        )
    ).first()


def list_vocab(session: Session, user_id: str) -> list[VocabItem]:
    """取某用户的所有生词，最近加的在前（按 added_at 倒序）。

    前端拿到后再按 mastery_state 分组展示（待复习→巩固中→已掌握），排序细节留给前端。
    """
    stmt = (
        select(VocabItem)
        .where(VocabItem.user_id == user_id)
        .order_by(col(VocabItem.added_at).desc())
    )
    return list(session.exec(stmt).all())


def delete_vocab(session: Session, user_id: str, item_id: int) -> bool:
    """删掉某个生词，返回是否真的删到（找不到 / 不属于该用户 → False）。

    **带 user_id 校验**：只按 id 删会让 A 用户删掉 B 用户的词（越权）。查的时候
    同时限定 user_id，别人的行根本查不出来，也就删不动。
    """
    row = session.exec(
        select(VocabItem).where(
            VocabItem.id == item_id,
            VocabItem.user_id == user_id,  # 越权防线：不是你的词就当不存在
        )
    ).first()
    if row is None:
        return False
    session.delete(row)
    session.commit()
    return True


def due_vocab(
    session: Session,
    user_id: str,
    now: datetime,
    limit: int = 2,
    respect_cooldown: bool = False,
) -> list[VocabItem]:
    """捞该用户「到期该复现」的生词：next_review_at <= now，最早到期在前，最多 limit 条。

    这是"生词回灌到自由聊天"的取数入口（同 error_store.due_errors 的角色）。
    limit 默认 2（比错误的 3 更保守）：生词回灌只在自由聊天注入，且要和小梅的正常闲聊
    共存，塞太多词会让对话变生硬——PRD 明确 ≤2。

    M4.7 一期加 respect_cooldown（同 due_errors 的冷却过滤，防每 session 都塞同一个词）：
    True 时只捞 last_surfaced_at 为空、或距上次浮现已超 SURFACE_COOLDOWN_HOURS 的词。
    生词只在自由聊天注入、没有 detect 那样的并行判定，所以不涉及并发双计问题——
    chat 注入后调 record_surfaced 记一次即可。
    """
    conditions = [
        VocabItem.user_id == user_id,
        col(VocabItem.next_review_at) <= now,
    ]
    if respect_cooldown:
        cooldown_before = now - timedelta(hours=srs.SURFACE_COOLDOWN_HOURS)
        conditions.append(
            or_(
                col(VocabItem.last_surfaced_at).is_(None),
                col(VocabItem.last_surfaced_at) <= cooldown_before,
            )
        )
    stmt = (
        select(VocabItem)
        .where(*conditions)
        .order_by(col(VocabItem.next_review_at).asc())
        .limit(limit)
    )
    return list(session.exec(stmt).all())


def record_surfaced(session: Session, user_id: str, words: list[str], now: datetime) -> None:
    """记录这批生词「刚被回灌进自由聊天一次」：置 last_surfaced_at=now、surfaced_count += 1。

    由 /chat/stream 注入生词后调用（同 error_store.record_surfaced 的角色，按 word 匹配）。
    生词侧不做 R4 的 K 次温和推进——生词的自然复现自动判定本期没接（留 phase 2），
    只有手动「记住了」能推进；这里单纯记浮现次数与时间，供冷却过滤用。
    word 对不上任何行就静默跳过。
    """
    if not words:
        return  # 没有要记录的词，不碰数据库
    stmt = select(VocabItem).where(
        VocabItem.user_id == user_id,
        col(VocabItem.word).in_(words),  # 一次查出所有命中的行 📘[手册:㉗]
    )
    for row in session.exec(stmt).all():
        row.last_surfaced_at = now
        row.surfaced_count += 1
        session.add(row)
    session.commit()


def mark_reviewed_by_id(
    session: Session, user_id: str, item_id: int, now: datetime
) -> VocabItem | None:
    """手动「记住了」（M4.5 B 兜底）：按 id 找到该用户的生词 → 按「答对」推进 SRS → 返回更新后的行。

    自然复现判定本期没接线（留 M5），生词的 SRS 会一直停在待复习——这个手动入口先让它能动：
    用户在生词本里点「记住了」= 自评已掌握，走和自动答对完全相同的 srs.apply_to_row(correct=True)。
    id 对不上 / 越权（不是自己的词）→ 返回 None（路由转 404）。
    """
    row = session.get(VocabItem, item_id)
    if row is None or row.user_id != user_id:
        return None
    srs.apply_to_row(row, correct=True, now=now)  # 复用引擎，同自动答对一条路
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def mark_reviewed(session: Session, user_id: str, words: list[str], now: datetime) -> None:
    """用户在对话里**正确用上**了这些生词 → 逐个按「答对」推进 SRS 并落库。

    和 error_store.mark_reviewed 同构，只是清单项按 word 匹配（错误点按 dedup_key）。
    word 对不上任何行就静默跳过（行可能刚被删，不值得报错）。SRS 前进完全走
    srs.apply_to_row（correct=True）——间隔拉长、掌握度前进。
    """
    if not words:
        return  # 没有要升级的词，不碰数据库
    stmt = select(VocabItem).where(
        VocabItem.user_id == user_id,
        col(VocabItem.word).in_(words),  # IN (…)：一次查出所有命中的行 📘[手册:㉗]
    )
    for row in session.exec(stmt).all():
        srs.apply_to_row(row, correct=True, now=now)  # 复用引擎，不重写调度
        session.add(row)
    session.commit()


# ── 小工具：复用 error_store 的件，别造重复的 ──────────────────────────


def ensure_user(session: Session, user_id: str) -> None:
    """保证用户行存在（VocabItem.user_id 有外键指向 users.id）。

    直接借 error_store 已有的实现——同一个 User 表、同一套"没有就建一条"的逻辑，
    没必要在本模块再写一遍。
    """
    error_store.ensure_user(session, user_id)
