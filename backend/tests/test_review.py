"""翻卡复习模式的单测（M4.7 二期 B）。

验证独立复习流的三件事，LLM 全 mock（不真调）：
1. summary 计数：到期错误 + 生词各计一份、total = 和（放宽 cooldown，只看 next_review_at ≤ now）。
2. build_deck 组卡：捞到期 → 批量出题（mock）→ record_surfaced 生效（last_surfaced_at 被更新）→
   错误卡/生词卡字段与 ref 组对；到期不足按现有的来；一张都没有 → 空叠。
3. grade 对错两路：对 → mark_reviewed 推进 SRS（next_review_at 拉长）；错 → SRS 不动。
   找不到原项 → correct=False + 提示、不调 LLM。
4. /review/start 出题失败 → 502（不是 500 堆栈）。

每个测试用 tmp_path 造全新临时 SQLite，不碰开发库。**完全独立于 detect**。

📘 本文件涉及的难语法：㉛ monkeypatch / fixture / ㉜ TestClient 与 dependency_overrides
   —— 详见 PYTHON_NOTES.md
"""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine, select

from app.db import get_session
from app.main import app
from app.models.error import StoredError, User
from app.models.vocab import VocabItem
from app.services import review


@pytest.fixture
def engine(tmp_path):
    eng = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    SQLModel.metadata.create_all(eng)
    return eng


@pytest.fixture
def client(engine):
    def override_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    yield TestClient(app)
    app.dependency_overrides.clear()


# 固定的"现在"，以及一个"已过期"的时间点（让造出来的项立刻到期）。
NOW = datetime(2026, 7, 5, 12, 0, 0, tzinfo=UTC)
PAST = NOW - timedelta(days=2)


def _seed(engine, user_id: str = "dev") -> None:
    """塞一个用户 + 一条到期错误 + 一个到期生词（next_review_at 设成过去 → 立刻到期）。"""
    with Session(engine) as session:
        session.add(User(id=user_id))
        session.add(
            StoredError(
                user_id=user_id,
                type="grammar",
                original="我昨天去公园。",
                correction="我昨天去了公园。",
                explanation="過去の完了には「了」を使います。",
                dedup_key="grammar|我昨天去了公园",
                next_review_at=PAST,
            )
        )
        session.add(
            VocabItem(
                user_id=user_id,
                word="银行",
                pinyin="yín háng",
                meaning_ja="銀行",
                source="manual",
                next_review_at=PAST,
            )
        )
        session.commit()


# ── 1. summary 计数 ──────────────────────────────────────────────────────
def test_summary_counts_due_errors_and_vocab(client, engine):
    _seed(engine)
    body = client.get("/review/summary").json()
    assert body == {"due_errors": 1, "due_vocab": 1, "total": 2}


def test_summary_zero_when_nothing_due(client, engine):
    """没有到期项（连用户都没有）→ 全 0，前端不显徽章。"""
    body = client.get("/review/summary").json()
    assert body == {"due_errors": 0, "due_vocab": 0, "total": 0}


# ── 2. build_deck 组卡 + record_surfaced ────────────────────────────────
def test_build_deck_composes_cards_and_records_surfaced(engine, monkeypatch):
    _seed(engine)

    # mock 批量出题：按候选顺序回两道题（错误在前、生词在后——都按 next_review_at 升序，同为 PAST，
    # 稳定排序保留插入顺序：先加的错误在前）。
    monkeypatch.setattr(
        "app.services.review.complete_structured",
        lambda convo, prompt, model: review.QuizBatch(
            questions=["昨天你做了什么？用「了」说说看。", "请用「银行」说一句话。"]
        ),
    )

    with Session(engine) as session:
        cards = review.build_deck(session, "dev", "small", NOW)

    # 两张卡：一张错误、一张生词。
    kinds = {c.kind for c in cards}
    assert kinds == {"error", "vocab"}
    assert len(cards) == 2

    err_card = next(c for c in cards if c.kind == "error")
    assert err_card.ref == "grammar|我昨天去了公园"
    assert err_card.correction == "我昨天去了公园。"
    assert err_card.error_type == "grammar"
    assert err_card.question  # 出到题了

    voc_card = next(c for c in cards if c.kind == "vocab")
    assert voc_card.ref == "银行"
    assert voc_card.word == "银行"
    assert voc_card.meaning_ja == "銀行"

    # record_surfaced 生效：两项的 last_surfaced_at 都被置成 NOW、surfaced_count +1。
    with Session(engine) as session:
        err = session.exec(select(StoredError)).first()
        voc = session.exec(select(VocabItem)).first()
    assert err.last_surfaced_at is not None
    assert err.surfaced_count == 1
    assert voc.last_surfaced_at is not None
    assert voc.surfaced_count == 1


def test_build_deck_empty_when_nothing_due(engine, monkeypatch):
    """没有到期项 → 空叠，且**一次 LLM 都不调**（出题函数不该被触碰）。"""

    def boom(*a, **k):
        raise AssertionError("没有候选就不该出题")

    monkeypatch.setattr("app.services.review.complete_structured", boom)
    with Session(engine) as session:
        cards = review.build_deck(session, "nobody", "small", NOW)
    assert cards == []


def test_build_deck_pads_when_llm_returns_too_few(engine, monkeypatch):
    """出题数 < 候选数 → 缺的用兜底题补齐，index 不错位（每张候选都拿到题）。"""
    _seed(engine)
    # 只回一道题（少于 2 个候选）。
    monkeypatch.setattr(
        "app.services.review.complete_structured",
        lambda convo, prompt, model: review.QuizBatch(questions=["唯一的一道题"]),
    )
    with Session(engine) as session:
        cards = review.build_deck(session, "dev", "small", NOW)
    assert len(cards) == 2
    assert all(c.question for c in cards)  # 都有题（第二张走兜底）


# ── 3. grade 对错两路 ────────────────────────────────────────────────────
def test_grade_correct_advances_srs(client, engine, monkeypatch):
    """判对 → mark_reviewed 推进 SRS（next_review_at 从过去拉到将来）。"""
    _seed(engine)
    monkeypatch.setattr(
        "app.services.review.complete_structured",
        lambda convo, prompt, model: review.GradeVerdict(correct=True, feedback="よくできました！"),
    )

    res = client.post(
        "/review/grade",
        json={
            "kind": "error",
            "ref": "grammar|我昨天去了公园",
            "question": "昨天你做了什么？",
            "answer": "我昨天去了公园。",
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["correct"] is True
    assert body["feedback"] == "よくできました！"

    # SRS 前进：next_review_at 被拉到将来（不再是 PAST）。
    with Session(engine) as session:
        err = session.exec(select(StoredError)).first()
    assert err.next_review_at.replace(tzinfo=UTC) > NOW
    assert err.interval_days > 0


def test_grade_wrong_leaves_srs_untouched(client, engine, monkeypatch):
    """判错 → SRS 不动（next_review_at 仍是过去的 PAST，下次到期还会再考）。"""
    _seed(engine)
    monkeypatch.setattr(
        "app.services.review.complete_structured",
        lambda convo, prompt, model: review.GradeVerdict(
            correct=False, feedback="惜しい！「了」を付けましょう。"
        ),
    )

    res = client.post(
        "/review/grade",
        json={
            "kind": "vocab",
            "ref": "银行",
            "question": "请用「银行」说一句话。",
            "answer": "不知道",
        },
    )
    assert res.status_code == 200
    assert res.json()["correct"] is False

    # 生词的 SRS 一点没动（interval 仍 0、next_review_at 仍是过去）。
    with Session(engine) as session:
        voc = session.exec(select(VocabItem)).first()
    assert voc.interval_days == 0.0
    assert voc.next_review_at.replace(tzinfo=UTC) == PAST


def test_grade_missing_item_returns_false_without_llm(client, engine, monkeypatch):
    """ref 对不上任何项 → correct=False + 提示，且不调 LLM。"""
    _seed(engine)

    def boom(*a, **k):
        raise AssertionError("找不到原项就不该调判官")

    monkeypatch.setattr("app.services.review.complete_structured", boom)

    res = client.post(
        "/review/grade",
        json={"kind": "error", "ref": "不存在的key", "question": "q", "answer": "a"},
    )
    assert res.status_code == 200
    assert res.json()["correct"] is False


# ── 4. start 出题失败 → 502 ──────────────────────────────────────────────
def test_start_llm_failure_returns_502(client, engine, monkeypatch):
    _seed(engine)

    def boom(*a, **k):
        raise RuntimeError("llm down")

    monkeypatch.setattr("app.services.review.complete_structured", boom)

    res = client.post("/review/start", json={"size": "small"})
    assert res.status_code == 502  # 明确报错，不是 500 堆栈


def test_start_returns_deck_on_success(client, engine, monkeypatch):
    _seed(engine)
    monkeypatch.setattr(
        "app.services.review.complete_structured",
        lambda convo, prompt, model: review.QuizBatch(questions=["题一", "题二"]),
    )
    res = client.post("/review/start", json={"size": "small"})
    assert res.status_code == 200
    cards = res.json()["cards"]
    assert len(cards) == 2
    assert {c["kind"] for c in cards} == {"error", "vocab"}
