"""/chat/stream 的 SSE 收尾语义测试（M2.9 Step1 的错误事件机制）。

约定（前端 chatApi.ts 依赖这套语义判断"正常结束"）：
- 正常走完 → 最后一条是 `data: [DONE]`
- 中途异常 → 发一条 `data: {"error": ...}`，且**不会**再发 [DONE]

不真调 LLM：monkeypatch 掉 stream_reply（一个正常吐字、一个中途抛异常）。📘[手册:㉛㉜]
M3-c 起 /chat/stream 还要查数据库（捞到期复习项）→ 测试同样用临时库，不碰开发库。
"""

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine

from app.db import get_session
from app.main import app
from app.routers import chat


@pytest.fixture
def client(tmp_path):
    """指向临时空库的测试客户端（chat 路由的 due_errors 查询落在临时库上）。📘[手册:㉜]"""
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    SQLModel.metadata.create_all(engine)

    def override_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    yield TestClient(app)
    app.dependency_overrides.clear()


def _post_stream(client: TestClient) -> str:
    """发一条最小合法请求，把 SSE 响应体整个读成文本。"""
    res = client.post("/chat/stream", json={"messages": [{"role": "user", "content": "你好"}]})
    assert res.status_code == 200
    return res.text


def test_stream_ok_ends_with_done(client, monkeypatch):
    """正常流：逐段正文 + 结尾 [DONE]。"""

    def fake_stream(msgs, system=None, user_id=None):
        yield "你"
        yield "好"

    # 打补丁要打在「使用方」chat 模块上：它 from app.llm import stream_reply 已经把名字拷走了。
    monkeypatch.setattr(chat, "stream_reply", fake_stream)
    body = _post_stream(client)
    assert 'data: {"text": "你"}' in body
    assert body.rstrip().endswith("data: [DONE]")


def test_stream_error_event_no_done(client, monkeypatch):
    """异常流：吐了一段后炸掉 → 有 error 事件、没有 [DONE]（前端据此报错而不是当正常回复）。"""

    def broken_stream(msgs, system=None, user_id=None):
        yield "半截"
        raise RuntimeError("LLM exploded")

    monkeypatch.setattr(chat, "stream_reply", broken_stream)
    body = _post_stream(client)
    assert '"error"' in body and "RuntimeError" in body
    assert "[DONE]" not in body
