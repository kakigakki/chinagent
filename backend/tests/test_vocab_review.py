"""生词回灌小节 + /chat/stream 注入的单测（M4.5 Step 3）。

验证三件事：
1. build_vocab_section 空/非空：无到期词 → 空串（零注入）；有 → 含词+拼音+释义。
2. 自由聊天（无 script_id）+ 有到期生词 → system 里出现「生词复现」小节。
3. 场景模式（带 script_id）→ **不**注入生词小节（beat/纠错已占满，避免过载）。

LLM 不真调：monkeypatch stream_reply 捕获路由拼出的 system 再断言。📘[手册:㉛㉜]
"""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine

from app.db import get_session
from app.main import app
from app.models.vocab import VocabItem
from app.prompts import build_vocab_section
from app.routers import chat
from app.services.scripts import get_script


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


@pytest.fixture
def captured(monkeypatch):
    box: dict = {}

    def fake_stream(msgs, system=None, user_id=None):
        box["system"] = system
        yield "好"

    monkeypatch.setattr(chat, "stream_reply", fake_stream)
    return box


NAIVE_NOW = datetime.now(UTC).replace(tzinfo=None)


def seed_vocab(engine, due_at: datetime, user_id: str = "dev") -> None:
    """直插一个到期生词给默认用户 'dev'（请求不带 X-User-Id 时的兜底）。"""
    with Session(engine) as session:
        # ensure_user：VocabItem.user_id 有外键，得先有 users 行。
        from app.services import vocab_store

        vocab_store.ensure_user(session, user_id)
        session.add(
            VocabItem(
                user_id=user_id,
                word="银行",
                pinyin="yín háng",
                meaning_ja="お金を扱う機関",
                next_review_at=due_at,
            )
        )
        session.commit()


def post_chat(client, script_id: str | None = None) -> None:
    payload: dict = {"messages": [{"role": "user", "content": "你好"}]}
    if script_id:
        payload["script_id"] = script_id
    res = client.post("/chat/stream", json=payload)
    assert res.status_code == 200
    res.read()  # 耗尽流，确保 fake_stream 执行、system 已捕获


# ── 1. build_vocab_section 空/非空 ────────────────────────────────────
def test_build_vocab_section_empty():
    assert build_vocab_section([]) == ""  # 无到期词 → 零注入


def test_build_vocab_section_nonempty():
    row = VocabItem(user_id="u1", word="银行", pinyin="yín háng", meaning_ja="お金を扱う機関")
    section = build_vocab_section([row])
    assert "生词复现" in section
    assert "银行" in section
    assert "yín háng" in section
    assert "お金を扱う機関" in section


# ── 2. 自由聊天 + 到期生词 → 注入 ────────────────────────────────────
def test_free_chat_injects_vocab_section(client, engine, captured):
    seed_vocab(engine, NAIVE_NOW - timedelta(hours=1))  # 1 小时前到期

    post_chat(client)

    system = captured["system"]
    assert "生词复现" in system
    assert "银行" in system


# ── 3. 场景模式 → 不注入生词小节 ─────────────────────────────────────
def test_script_mode_does_not_inject_vocab(client, engine, captured):
    seed_vocab(engine, NAIVE_NOW - timedelta(hours=1))  # 就算有到期生词
    assert get_script("l5-interview") is not None

    post_chat(client, script_id="l5-interview")

    # 场景模式：生词小节绝不出现（beat/纠错已占满）。
    assert "生词复现" not in captured["system"]


# ── 4. 无到期生词 → 零注入 ────────────────────────────────────────────
def test_no_due_vocab_no_injection(client, engine, captured):
    seed_vocab(engine, NAIVE_NOW + timedelta(days=3))  # 有生词但 3 天后才到期

    post_chat(client)

    assert "生词复现" not in captured["system"]
