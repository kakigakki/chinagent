"""SRS 调度器单测（M3-b）。

srs.schedule 是纯函数，所以这里**不碰数据库、不碰真实时间**：固定一个 NOW 传进去，
断言算出来的间隔/系数/掌握度/下次时间都对。这就是"纯函数好测"的好处。

跑：在 backend/ 下 `uv run pytest`（或 `uv run pytest tests/test_srs.py -v`）。
"""

from datetime import UTC, datetime, timedelta

from app.services import srs

# 固定的"现在"，避免依赖系统时钟（测试要可重复）。
NOW = datetime(2026, 6, 23, 12, 0, 0, tzinfo=UTC)


def test_initial_state_has_initial_delay():
    """新错误点：待复习、系数默认、间隔 0，且 next_review_at = now + 初始延迟（M4.7 一期）。

    改动前是"立刻到期"（== now）；现在给 INITIAL_DELAY_HOURS 的小延迟，刚犯/刚加的
    点不再在同一 session 下一条就被追问，下个 session 才进复习队列。"""
    s = srs.initial_state(NOW)
    assert s.mastery_state == "to_review"
    assert s.ease_factor == srs.EASE_DEFAULT
    assert s.interval_days == 0.0
    # 不再立刻到期：延后 INITIAL_DELAY_HOURS 小时。
    assert s.next_review_at == NOW + timedelta(hours=srs.INITIAL_DELAY_HOURS)


def test_first_correct_starts_one_day_interval():
    """首次答对：从 1 天间隔起步，系数 +bonus，进入"巩固中"。"""
    s = srs.schedule(srs.initial_state(NOW), correct=True, now=NOW)
    assert s.interval_days == srs.FIRST_INTERVAL_DAYS
    assert s.ease_factor == srs.EASE_DEFAULT + srs.EASE_BONUS
    assert s.mastery_state == "learning"
    assert s.next_review_at == NOW + timedelta(days=1.0)


def test_consecutive_correct_lengthens_interval():
    """连续答对：间隔逐次变长（×系数），最终拉到阈值以上 → 已掌握。"""
    s = srs.initial_state(NOW)
    intervals = []
    for _ in range(8):
        s = srs.schedule(s, correct=True, now=NOW)
        intervals.append(s.interval_days)
    # 间隔严格递增（zip(seq, seq[1:]) 是"相邻两两配对"的惯用法，两段本就差一个长度，
    # 所以显式写 strict=False 表示"长度不齐是故意的"——不写的话 ruff(B905) 会提醒）。
    assert all(b > a for a, b in zip(intervals, intervals[1:], strict=False))
    # 拉长到阈值以上后判定为已掌握
    assert s.interval_days >= srs.MASTERED_THRESHOLD_DAYS
    assert s.mastery_state == "mastered"


def test_wrong_resets_to_short_interval_and_to_review():
    """答错：间隔重置成半天、退回待复习、系数下调。"""
    # 先答对几次把间隔/系数推高
    s = srs.initial_state(NOW)
    for _ in range(4):
        s = srs.schedule(s, correct=True, now=NOW)
    ease_before = s.ease_factor

    s = srs.schedule(s, correct=False, now=NOW)
    assert s.interval_days == srs.LAPSE_INTERVAL_DAYS
    assert s.mastery_state == "to_review"
    assert s.ease_factor == ease_before - srs.EASE_PENALTY
    assert s.next_review_at == NOW + timedelta(days=srs.LAPSE_INTERVAL_DAYS)


def test_ease_factor_never_below_floor():
    """连续答错很多次，系数也不会跌破下限 EASE_MIN。"""
    s = srs.initial_state(NOW)
    for _ in range(20):
        s = srs.schedule(s, correct=False, now=NOW)
    assert s.ease_factor == srs.EASE_MIN
    assert s.ease_factor >= srs.EASE_MIN
