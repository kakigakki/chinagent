"""水平测评路由 POST /assess/turn 的单测（M5 Part C 重做：自适应诊断问答）。

不真调 LLM（monkeypatch complete_structured 返固定 AssessTurn），验证：
1. 开场（qa=[]）→ 200，返回下一题形状 {done:false, question:...}，原样透传服务层结果。
2. 已问答历史 → 200，返回定档形状 {done:true, hsk_level, reason}。
3. 已问满 MAX_QUESTIONS 题 → 服务层带 force_finish（system 含收尾指令）。
4. LLM 抽风 / 超时 → 502（明确报错，不是 500 堆栈），同 /vocab 补词、/scripts/generate 口径。

诊断不落库、无状态——不需要临时数据库（区别于 vocab / custom_scripts 的测试）。

📘 本文件涉及的难语法：㉛ monkeypatch / ㉜ TestClient —— 详见 PYTHON_NOTES.md
"""

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.assess import AssessTurn
from app.services.assess import FORCE_FINISH_SUFFIX, MAX_QUESTIONS

client = TestClient(app)


# ── 1. 开场：空 qa → 返回第 1 题（done=false + question）────────────────
def test_assess_turn_opening_returns_question(monkeypatch):
    """/assess/turn 走被 mock 的 complete_structured，空 qa 返回下一题形状。"""
    # 服务层 `from app.llm import complete_structured` 后按名调用，patch 服务模块里的这份引用。
    monkeypatch.setattr(
        "app.services.assess.complete_structured",
        lambda messages, system, response_model: AssessTurn(
            done=False, question="你叫什么名字呀？"
        ),
    )

    res = client.post("/assess/turn", json={"qa": []})
    assert res.status_code == 200
    body = res.json()
    assert body["done"] is False
    assert body["question"] == "你叫什么名字呀？"
    assert body["hsk_level"] is None


# ── 2. 已问答历史 → 定档（done=true + hsk_level + reason）────────────────
def test_assess_turn_finish_returns_level(monkeypatch):
    monkeypatch.setattr(
        "app.services.assess.complete_structured",
        lambda messages, system, response_model: AssessTurn(
            done=True, hsk_level=4, reason="日常会話がしっかりできています"
        ),
    )

    res = client.post(
        "/assess/turn",
        json={
            "qa": [
                {"question": "你叫什么名字呀？", "answer": "我叫佐藤。"},
                {"question": "你昨天做了什么？", "answer": "昨天我去公司开会，晚上和朋友吃了火锅。"},
            ]
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["done"] is True
    assert body["hsk_level"] == 4
    assert body["reason"] == "日常会話がしっかりできています"


# ── 3. 问满上限 → 服务层追加 FORCE_FINISH_SUFFIX 强制收尾 ─────────────────
def test_assess_turn_force_finish_at_cap(monkeypatch):
    captured = {}

    def fake(messages, system, response_model):
        captured["system"] = system
        return AssessTurn(done=True, hsk_level=1, reason="まだ基礎的な段階です")

    monkeypatch.setattr("app.services.assess.complete_structured", fake)

    qa = [{"question": f"问题{i}？", "answer": "嗯..."} for i in range(1, MAX_QUESTIONS + 1)]
    res = client.post("/assess/turn", json={"qa": qa})
    assert res.status_code == 200
    # 到上限时 system 末尾必须带强制收尾指令。
    assert FORCE_FINISH_SUFFIX in captured["system"]


# ── 4. LLM 失败 → 502（不是 500 堆栈）──────────────────────────────────
def test_assess_turn_llm_failure_returns_502(monkeypatch):
    def boom(messages, system, response_model):
        raise RuntimeError("llm down")

    monkeypatch.setattr("app.services.assess.complete_structured", boom)

    res = client.post("/assess/turn", json={"qa": []})
    assert res.status_code == 502  # 明确报错，不是 500
