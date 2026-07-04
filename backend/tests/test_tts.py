"""/tts 端点与缓存的单测（M3.5）。**不真调 OpenAI**——真实合成冒烟由主会话做。

monkeypatch 把 services/tts 的 _synthesize_openai 换成计数假货，验证三件事：
1. 同一文本请求两次，只真合成一次（lru_cache 命中）；Content-Type 正确、字节非空。
2. 超长 text（>300 字）→ 422（校验层拦截，合成函数完全没被碰）。
3. 合成抛异常 → 502（前端据此走 speechSynthesis 兜底），且异常不毒化缓存（重试会再真调）。

📘 手册：㉛ monkeypatch / ㉜ TestClient —— 详见 PYTHON_NOTES.md
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import tts


@pytest.fixture(autouse=True)
def clear_tts_cache(monkeypatch):
    """每个测试前后清空 lru_cache——缓存是进程级的，不清会让测试互相污染。

    同时把 provider 钉死成 openai：开发者本地 .env 可能设了 TTS_PROVIDER=azure，
    不钉死的话 monkeypatch 打在 openai 分支上、请求却走 azure 分支 → **真调外部 API**。
    测试必须与本地环境无关（azure 分支的测试自己再改回 azure）。
    """
    from app.core.config import settings

    monkeypatch.setattr(settings, "tts_provider", "openai")
    tts._synthesize_cached.cache_clear()
    yield
    tts._synthesize_cached.cache_clear()


@pytest.fixture
def client():
    return TestClient(app)  # 不用 with：不触发 lifespan，避免动到开发库 📘[手册:㉜]


# ── 1. 缓存命中：同文本两次只合成一次 ─────────────────────────────────
def test_same_text_synthesized_once(client, monkeypatch):
    calls = {"n": 0}

    def fake_synthesize(text: str) -> bytes:
        calls["n"] += 1
        return b"fake-mp3-bytes"

    # 打点打在「lru_cache 内侧」的 _synthesize_openai 上：缓存命中就不会走到它。
    monkeypatch.setattr(tts, "_synthesize_openai", fake_synthesize)

    res1 = client.post("/tts", json={"text": "你好，我是小梅"})
    res2 = client.post("/tts", json={"text": "你好，我是小梅"})

    assert res1.status_code == res2.status_code == 200
    assert res1.headers["content-type"] == "audio/mpeg"
    assert res1.content == b"fake-mp3-bytes"  # 字节原样透传、非空
    assert res2.content == res1.content
    assert calls["n"] == 1  # ★ 第二次命中缓存，没有再真合成


def test_different_text_synthesized_separately(client, monkeypatch):
    calls = {"n": 0}

    def fake_synthesize(text: str) -> bytes:
        calls["n"] += 1
        return f"audio-of-{text}".encode()

    monkeypatch.setattr(tts, "_synthesize_openai", fake_synthesize)

    client.post("/tts", json={"text": "你好"})
    client.post("/tts", json={"text": "再见"})
    assert calls["n"] == 2  # 不同文本各合成一次，互不串味


# ── 2. 超长文本 → 422（成本防线）────────────────────────────────────
def test_too_long_text_rejected(client, monkeypatch):
    calls = {"n": 0}

    def fake_synthesize(text: str) -> bytes:
        calls["n"] += 1
        return b"x"

    monkeypatch.setattr(tts, "_synthesize_openai", fake_synthesize)

    res = client.post("/tts", json={"text": "好" * 301})
    assert res.status_code == 422
    assert calls["n"] == 0  # 校验层就拦下了，合成函数没被碰


# ── 3. 合成失败 → 502，且异常不毒化缓存 ──────────────────────────────
def test_synthesis_failure_returns_502_and_is_not_cached(client, monkeypatch):
    calls = {"n": 0}

    def flaky_synthesize(text: str) -> bytes:
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("upstream boom")  # 第一次挂
        return b"recovered"  # 第二次恢复

    monkeypatch.setattr(tts, "_synthesize_openai", flaky_synthesize)

    assert client.post("/tts", json={"text": "你好"}).status_code == 502
    # lru_cache 不缓存异常 → 重试会再次真调，并成功。
    res = client.post("/tts", json={"text": "你好"})
    assert res.status_code == 200
    assert res.content == b"recovered"
    assert calls["n"] == 2


# ── 4. Azure provider（07-04）：分发、SSML、未配置报错 ─────────────────
def test_azure_provider_dispatch_and_ssml(client, monkeypatch):
    """TTS_PROVIDER=azure 时走 Azure 分支；SSML 含晓晓音色 + XML 转义后的文本。"""
    from app.core.config import settings

    captured = {}

    class FakeResponse:
        content = b"azure-mp3"

        def raise_for_status(self):
            pass

    def fake_post(url, content=None, headers=None, timeout=None):
        captured["url"] = url
        captured["ssml"] = content.decode("utf-8")
        captured["key"] = headers["Ocp-Apim-Subscription-Key"]
        return FakeResponse()

    import httpx

    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setattr(settings, "tts_provider", "azure")
    monkeypatch.setattr(settings, "azure_speech_key", "test-key")
    monkeypatch.setattr(settings, "azure_speech_region", "japaneast")

    res = client.post("/tts", json={"text": "你好 <朋友> & 再见"})
    assert res.status_code == 200
    assert res.content == b"azure-mp3"
    assert "japaneast.tts.speech.microsoft.com" in captured["url"]
    assert "zh-CN-XiaoshuangNeural" in captured["ssml"]  # 默认音色随 provider 切成晓双（可爱人设）
    assert "&lt;朋友&gt; &amp;" in captured["ssml"]  # XML 转义生效，SSML 不会被文本弄坏
    assert captured["key"] == "test-key"


def test_azure_without_credentials_returns_502(client, monkeypatch):
    """选了 azure 但没配 key/region → 明确报错 → 路由 502（前端走浏览器兜底）。"""
    from app.core.config import settings

    monkeypatch.setattr(settings, "tts_provider", "azure")
    monkeypatch.setattr(settings, "azure_speech_key", None)
    monkeypatch.setattr(settings, "azure_speech_region", None)

    assert client.post("/tts", json={"text": "你好"}).status_code == 502


# ── 5. emoji 剥离（07-04）：不念表情、缓存键归一、纯表情 502 ──────────────
def test_emoji_stripped_and_cache_normalized(client, monkeypatch):
    """emoji 被剥掉才合成；只差 emoji 的两句话共用同一条缓存。"""
    seen = []

    def fake_synthesize(text: str) -> bytes:
        seen.append(text)
        return b"mp3"

    monkeypatch.setattr(tts, "_synthesize_openai", fake_synthesize)

    client.post("/tts", json={"text": "你好呀😄！"})
    client.post("/tts", json={"text": "你好呀✨！"})  # 剥完同文 → 缓存命中
    assert seen == ["你好呀！"]  # 只真合成一次，且送去合成的文本不含 emoji


def test_pure_emoji_returns_502(client, monkeypatch):
    """纯表情消息：没有可朗读内容 → 502（合成函数零调用，不白花钱）。"""
    calls = {"n": 0}

    def fake_synthesize(text: str) -> bytes:
        calls["n"] += 1
        return b"x"

    monkeypatch.setattr(tts, "_synthesize_openai", fake_synthesize)
    assert client.post("/tts", json={"text": "😄🎉❤️"}).status_code == 502
    assert calls["n"] == 0
