"""/chat/stream 的「薄弱点复现」注入测试（M3-c，"小梅记得你的错"的核心体验）。

验证三件事：
1. 有到期错误点 → system prompt = 导师人格 + 「薄弱点复现」小节（含该点的 correction）。
2. 没有到期项（库空 / 都在未来）→ system 和原版**逐字一致**，零注入。
3. 场景模式 → 小节拼在「场景版提示词」之后（场景和回灌可以共存）。

LLM 不真调：monkeypatch 掉 stream_reply，把路由传进来的 system 捕获下来断言。📘[手册:㉛㉜]
"""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine

from app.db import get_session
from app.main import app
from app.models.error import StoredError
from app.prompts import TUTOR_SYSTEM_PROMPT
from app.routers import chat
from app.services.scripts import build_script_system_prompt, get_script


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
    """把 stream_reply 换成"记下 system 再吐一个字"的替身，返回捕获用的字典。"""
    box: dict = {}

    def fake_stream(msgs, system=None, user_id=None):
        box["system"] = system
        yield "好"

    monkeypatch.setattr(chat, "stream_reply", fake_stream)
    return box


def seed_error(engine, due_at: datetime) -> None:
    """直插一条错误记录给默认用户 'dev'（请求不带 X-User-Id 时的兜底）。"""
    with Session(engine) as session:
        session.add(
            StoredError(
                user_id="dev",
                type="grammar",
                original="一个书",
                correction="一本书",
                explanation="本の量詞は「本」です",
                dedup_key="grammar|一本书",
                next_review_at=due_at,  # naive UTC，和 SQLite 读回来的形状一致
            )
        )
        session.commit()


def post_chat(client, script_id: str | None = None) -> None:
    payload: dict = {"messages": [{"role": "user", "content": "你好"}]}
    if script_id:
        payload["script_id"] = script_id
    res = client.post("/chat/stream", json=payload)
    assert res.status_code == 200
    res.read()  # 把流耗尽，确保 fake_stream 真的被执行、system 已被捕获


NAIVE_NOW = datetime.now(UTC).replace(tzinfo=None)


# ── 1. 有到期项 → 注入小节 ───────────────────────────────────────────
def test_due_error_injects_review_section(client, engine, captured):
    seed_error(engine, NAIVE_NOW - timedelta(hours=1))  # 1 小时前就到期了

    post_chat(client)

    system = captured["system"]
    assert system.startswith(TUTOR_SYSTEM_PROMPT)  # 底座人格原封不动，小节只往后拼
    assert "薄弱点复现" in system
    assert "一本书" in system  # 该点的正确说法要在小节里（小梅出题的素材）


# ── 2. 无到期项 → 零注入，和原版逐字一致 ─────────────────────────────
def test_no_due_error_keeps_system_untouched(client, engine, captured):
    seed_error(engine, NAIVE_NOW + timedelta(days=3))  # 有记录但 3 天后才到期

    post_chat(client)

    assert captured["system"] == TUTOR_SYSTEM_PROMPT  # 逐字一致：连一个多余字符都没有


# ── 3. 场景模式 → 小节拼在场景提示词之后 ─────────────────────────────
def test_script_mode_appends_section_after_script_prompt(client, engine, captured):
    seed_error(engine, NAIVE_NOW - timedelta(hours=1))
    script = get_script("l5-interview")
    assert script is not None

    post_chat(client, script_id="l5-interview")

    system = captured["system"]
    assert system.startswith(build_script_system_prompt(script))  # 底座换成场景版
    assert "薄弱点复现" in system  # 回灌小节照样在（拼在场景提示词后面）
