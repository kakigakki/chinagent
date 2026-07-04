"""vocab_store 仓储层的单测（M4.5 Step 1）。

验证生词本"复用引擎"确实成立：
1. add → list：加词能查到，初始 SRS = srs.initial_state（待复习、立刻到期）。
2. 同词不重收：同一用户重复 add 同一个词 → 仍只有一行，且不覆盖已有进度。
3. (user_id, word) 唯一约束在数据库层生效（绕过仓储层直插重复也会被拒）。
4. delete 越权拦截：A 用户删不掉 B 用户的词。
5. due_vocab：过滤（<= now）、排序（最早到期在前）、limit、不混别人的。
6. mark_reviewed 后 SRS 字段严格等于 srs.schedule(correct=True) 的输出（真复用引擎，不是另写一套）。

和 error_store 的测试同一套路：每个测试用 tmp_path 造全新临时 SQLite，不碰开发库；不真调 LLM。

📘 本文件涉及的难语法：㉛ pytest fixture / raises / ㉙ datetime+timedelta —— 详见 PYTHON_NOTES.md
"""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, SQLModel, create_engine, select

from app.models.vocab import VocabItem
from app.services import srs, vocab_store


@pytest.fixture
def engine(tmp_path):
    eng = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    # import VocabItem 时表模型已登记进 metadata，这里据此建表（含 users 表，外键需要）。
    SQLModel.metadata.create_all(eng)
    return eng


# 固定的"现在"：SRS 断言要和 srs.schedule 的输出精确对上，不能依赖系统时钟。
NOW = datetime(2026, 7, 4, 12, 0, 0, tzinfo=UTC)


# ── 1. add → list + 初始 SRS ─────────────────────────────────────────
def test_add_then_list_with_initial_srs(engine):
    with Session(engine) as session:
        vocab_store.add_vocab(session, "u1", "银行", "yín háng", "銀行", source="manual")
        rows = vocab_store.list_vocab(session, "u1")

    assert len(rows) == 1
    row = rows[0]
    assert row.word == "银行"
    assert row.pinyin == "yín háng"
    assert row.meaning_ja == "銀行"
    assert row.source == "manual"
    # 初始 SRS = srs.initial_state：待复习、系数默认、间隔 0（立刻到期让 due_vocab 能捞到）。
    assert row.mastery_state == "to_review"
    assert row.ease_factor == srs.EASE_DEFAULT
    assert row.interval_days == 0.0


# ── 2. 同词不重收 ─────────────────────────────────────────────────────
def test_same_word_twice_is_one_row(engine):
    """同一用户重复 add 同一个词：仍只有一行，且返回的是已有行（不动它的进度）。"""
    with Session(engine) as session:
        first = vocab_store.add_vocab(session, "u1", "打招呼", "dǎ zhāo hu", "挨拶する")
        # 先手动把它的进度往前推一格，模拟"用户学了一半"。
        srs.apply_to_row(first, correct=True, now=NOW)
        session.add(first)
        session.commit()

        second = vocab_store.add_vocab(session, "u1", "打招呼", "x", "y")  # 再加同词
        rows = list(session.exec(select(VocabItem)).all())

    assert len(rows) == 1
    # 返回的是已有行、进度没被清零（mastery 已经是 learning，pinyin 没被覆盖成 "x"）。
    assert second.mastery_state == "learning"
    assert second.pinyin == "dǎ zhāo hu"


def test_same_word_different_users_are_separate_rows(engine):
    """生词是"按用户"的：不同用户收同一个词，各自一行、互不影响。"""
    with Session(engine) as session:
        vocab_store.add_vocab(session, "u1", "银行", "yín háng", "銀行")
        vocab_store.add_vocab(session, "u2", "银行", "yín háng", "銀行")
        rows = list(session.exec(select(VocabItem)).all())

    assert len(rows) == 2
    assert {r.user_id for r in rows} == {"u1", "u2"}


# ── 3. 唯一约束在数据库层生效 ─────────────────────────────────────────
def test_unique_constraint_enforced_at_db_level(engine):
    """(user_id, word) 唯一约束：绕过仓储层直插重复行也会被数据库拒绝（IntegrityError）。"""
    with Session(engine) as s0:
        vocab_store.ensure_user(s0, "u1")  # 满足外键

    def row() -> VocabItem:
        return VocabItem(user_id="u1", word="银行", pinyin="p", meaning_ja="m")

    with Session(engine) as s1:
        s1.add(row())
        s1.commit()

    with Session(engine) as s2:
        s2.add(row())
        with pytest.raises(IntegrityError):
            s2.commit()


# ── 4. delete 越权拦截 ────────────────────────────────────────────────
def test_delete_rejects_cross_user(engine):
    """A 用户不能删 B 用户的词：带 user_id 校验 → 别人的行查不出，返回 False，行还在。"""
    with Session(engine) as session:
        item = vocab_store.add_vocab(session, "owner", "银行", "yín háng", "銀行")
        item_id = item.id
        assert item_id is not None

        # 冒充别人来删：删不动，返回 False。
        deleted = vocab_store.delete_vocab(session, "attacker", item_id)
        assert deleted is False
        assert vocab_store._find_vocab(session, "owner", "银行") is not None

        # 本人删：删得掉，返回 True。
        assert vocab_store.delete_vocab(session, "owner", item_id) is True
        assert vocab_store._find_vocab(session, "owner", "银行") is None


# ── 5. due_vocab 过滤 / 排序 / limit ─────────────────────────────────
def seed(session: Session, word: str, due_at: datetime, user_id: str = "u1") -> None:
    """直插一个生词，next_review_at 可控（测 due_vocab 用）。存 naive UTC，和 SQLite 读回来一致。"""
    vocab_store.ensure_user(session, user_id)
    session.add(
        VocabItem(user_id=user_id, word=word, pinyin="p", meaning_ja="m", next_review_at=due_at)
    )
    session.commit()


def test_due_vocab_filters_sorts_and_limits(engine):
    naive_now = NOW.replace(tzinfo=None)  # 库里是 naive UTC
    with Session(engine) as session:
        seed(session, "w-later", naive_now - timedelta(hours=1))  # 到期
        seed(session, "w-oldest", naive_now - timedelta(days=2))  # 到期（最早）
        seed(session, "w-old", naive_now - timedelta(days=1))  # 到期（次早）
        seed(session, "w-future", naive_now + timedelta(days=1))  # 未到期 → 不该捞
        seed(session, "w-other", naive_now - timedelta(days=9), user_id="u2")  # 别人的

        due = vocab_store.due_vocab(session, "u1", NOW, limit=2)
        words = [r.word for r in due]

    # limit=2（默认）→ 最早到期的两条，升序。
    assert words == ["w-oldest", "w-old"]


def test_due_vocab_cooldown_filters_recently_surfaced(engine):
    """respect_cooldown=True：刚浮现的词冷却期内不再被捞；record_surfaced 记时间/计数。"""
    naive_now = NOW.replace(tzinfo=None)
    with Session(engine) as session:
        seed(session, "w-cold", naive_now - timedelta(days=1))  # 到期
        vocab_store.record_surfaced(session, "u1", ["w-cold"], NOW)  # 刚浮现（= now）
        row = vocab_store._find_vocab(session, "u1", "w-cold")
        assert row is not None
        assert row.surfaced_count == 1
        assert row.last_surfaced_at == NOW.replace(tzinfo=None)

        # 冷却期内（刚浮现）尊重冷却时不该再冒；不看冷却时仍能捞。
        assert vocab_store.due_vocab(session, "u1", NOW, respect_cooldown=True) == []
        got = vocab_store.due_vocab(session, "u1", NOW, respect_cooldown=False)
        assert [r.word for r in got] == ["w-cold"]


# ── 6. mark_reviewed 严格复用 srs.schedule ───────────────────────────
def test_mark_reviewed_matches_schedule(engine):
    """答对（mark_reviewed）后 SRS 字段 == srs.schedule(initial_state, correct=True) 的输出。
    这条精确断言证明生词本真的复用了 srs.py 的调度器，不是另写了一套。"""
    with Session(engine) as session:
        vocab_store.add_vocab(session, "u1", "银行", "yín háng", "銀行")
        vocab_store.mark_reviewed(session, "u1", ["银行"], NOW)
        row = session.exec(select(VocabItem)).one()

    # 期望值：从"初始态"喂给 schedule(correct=True) 应得的结果。
    expected = srs.schedule(srs.initial_state(NOW), correct=True, now=NOW)
    assert row.interval_days == expected.interval_days == srs.FIRST_INTERVAL_DAYS
    assert row.mastery_state == expected.mastery_state == "learning"
    assert row.ease_factor == expected.ease_factor == srs.EASE_DEFAULT + srs.EASE_BONUS
    # 读回来是 naive UTC，比较前去掉期望值的时区标记。
    assert row.next_review_at == expected.next_review_at.replace(tzinfo=None)


def test_mark_reviewed_ignores_unknown_words(engine):
    """word 对不上任何行 → 静默跳过、不炸。"""
    with Session(engine) as session:
        vocab_store.ensure_user(session, "u1")
        vocab_store.mark_reviewed(session, "u1", ["不存在的词"], NOW)  # 不该抛异常


# ── 7. mark_reviewed_by_id：手动「记住了」推进 SRS（M4.5 B 兜底）─────────
def test_mark_reviewed_by_id_advances_srs(engine):
    with Session(engine) as session:
        vocab_store.add_vocab(session, "u1", "熊猫", "xióng māo", "パンダ", source="manual")
        item = vocab_store.list_vocab(session, "u1")[0]
        assert item.mastery_state == "to_review"  # 初始待复习

        updated = vocab_store.mark_reviewed_by_id(session, "u1", item.id, NOW)
        # SRS 严格等于「答对一次」的调度输出——真复用引擎，不是另写一套
        expected = srs.schedule(srs.initial_state(NOW), correct=True, now=NOW)
        assert updated is not None
        assert updated.mastery_state == expected.mastery_state  # 前进（不再是 to_review）
        assert updated.interval_days == expected.interval_days
        # SQLite 存回来的 datetime 是 naive UTC（丢了 tzinfo），补回 UTC 再比值
        assert updated.next_review_at.replace(tzinfo=UTC) == expected.next_review_at


def test_mark_reviewed_by_id_rejects_other_user(engine):
    with Session(engine) as session:
        vocab_store.add_vocab(session, "owner", "苹果", "píng guǒ", "りんご", source="manual")
        item = vocab_store.list_vocab(session, "owner")[0]
        # 别人拿着 id 也推不动（越权 → None → 路由转 404）
        assert vocab_store.mark_reviewed_by_id(session, "intruder", item.id, NOW) is None
