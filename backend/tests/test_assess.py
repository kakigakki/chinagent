"""水平测评路由 POST /assess 的单测（M5 Part C）。

不真调 LLM（monkeypatch complete_structured 返固定 AssessResult），验证：
1. /assess 返回形状 = {hsk_level, reason}，且原样透传服务层的估档结果。
2. 空对话（messages=[]）→ 422（AssessRequest.messages 的 min_length=1 校验层拦下）。
3. LLM 抽风 / 超时 → 502（明确报错，不是 500 堆栈），同 /vocab 补词、/scripts/generate 口径。

估档不落库、无状态——不需要临时数据库（区别于 vocab / custom_scripts 的测试）。

📘 本文件涉及的难语法：㉛ monkeypatch / ㉜ TestClient —— 详见 PYTHON_NOTES.md
"""

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.assess import AssessResult

client = TestClient(app)


# ── 1. 正常估档：透传服务层结果 ───────────────────────────────────────
def test_assess_returns_shape(monkeypatch):
    """/assess 走被 mock 的 complete_structured（经由 service），返回 {hsk_level, reason}。"""
    # 服务层 `from app.llm import complete_structured` 后按名调用，patch 服务模块里的这份引用。
    monkeypatch.setattr(
        "app.services.assess.complete_structured",
        lambda messages, system, response_model: AssessResult(
            hsk_level=3, reason="日常会話がしっかりできています"
        ),
    )

    res = client.post(
        "/assess",
        json={
            "messages": [
                {"role": "user", "content": "你好，我想练习中文"},
                {"role": "assistant", "content": "好呀，我们聊聊吧"},
                {"role": "user", "content": "我昨天去了超市买东西"},
            ]
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["hsk_level"] == 3
    assert body["reason"] == "日常会話がしっかりできています"


# ── 2. 空对话 → 422（校验层拦下，LLM 不会被调）────────────────────────
def test_assess_empty_messages_is_422():
    res = client.post("/assess", json={"messages": []})
    assert res.status_code == 422  # AssessRequest.messages min_length=1


# ── 3. LLM 失败 → 502（不是 500 堆栈）──────────────────────────────────
def test_assess_llm_failure_returns_502(monkeypatch):
    def boom(messages, system, response_model):
        raise RuntimeError("llm down")

    monkeypatch.setattr("app.services.assess.complete_structured", boom)

    res = client.post(
        "/assess",
        json={"messages": [{"role": "user", "content": "你好"}]},
    )
    assert res.status_code == 502  # 明确报错，不是 500
