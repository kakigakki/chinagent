"""脚本目标清单 + AI 判定通关 + 完成记录（本任务）的单测。

不真调 LLM（monkeypatch complete_structured 返固定 GoalProgress），验证：
1. 内置脚本带上了 goals（非空、1~3 个）。
2. judge_goals：编号 → bool[] 的转换（对齐 goals 顺序、越界过滤、空 goals 直接 []）。
3. record_completion：同一 (user, script) 调两次 → 次数 1→2；list_completions 带上该 script。
4. POST /scripts/{id}/progress：脚本不存在 → goals_met=[]；判官异常 → 全 False（不 500）。

数据库用 tmp_path 临时库（dependency_overrides 换掉 get_session），不碰开发库。

📘 本文件涉及的难语法：㉛ monkeypatch / ㉜ TestClient 与 dependency_overrides —— 详见 PYTHON_NOTES.md
"""

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine

from app.db import get_session
from app.main import app
from app.schemas.chat import Message
from app.services import completion_store, goal_judge
from app.services.goal_judge import GoalProgress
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


# ── 1. 内置脚本带 goals ────────────────────────────────────────────────
def test_builtin_script_has_goals():
    """便利店脚本应有 1~3 个用户可见小目标。"""
    script = get_script("d1")
    assert script is not None
    assert 1 <= len(script.goals) <= 3
    assert script.goals[0] == "跟店员打招呼"


# ── 2. judge_goals：编号 → bool[] 转换 ─────────────────────────────────
def test_judge_goals_maps_indices_to_bools(monkeypatch):
    """判官吐 [1, 2]（1-based）→ 对齐 goals 顺序的 [True, True, False]。"""
    monkeypatch.setattr(
        goal_judge,
        "complete_structured",
        lambda convo, system, response_model: GoalProgress(completed_indices=[1, 2]),
    )
    messages = [Message(role="user", content="你好，这个水多少钱？")]
    goals = ["跟店员打招呼", "问清商品价格", "完成结账"]
    assert goal_judge.judge_goals(messages, goals) == [True, True, False]


def test_judge_goals_filters_out_of_range(monkeypatch):
    """越界 / 重复 / 负数编号安全过滤（0、5、-1 都丢弃，只留合法的 2）。"""
    monkeypatch.setattr(
        goal_judge,
        "complete_structured",
        lambda convo, system, response_model: GoalProgress(completed_indices=[0, 2, 2, 5, -1]),
    )
    goals = ["a", "b", "c"]
    assert goal_judge.judge_goals([Message(role="user", content="x")], goals) == [
        False,
        True,
        False,
    ]


def test_judge_goals_empty_goals_short_circuits(monkeypatch):
    """空 goals → 直接 []，连 LLM 都不调（mock 成一调就炸来证明没被调用）。"""

    def _boom(*_a, **_k):
        raise AssertionError("complete_structured 不该被调用")

    monkeypatch.setattr(goal_judge, "complete_structured", _boom)
    assert goal_judge.judge_goals([Message(role="user", content="x")], []) == []


# ── 3. record_completion upsert + list_completions ────────────────────
def test_record_completion_upsert(engine):
    """同一 (user, script) 通关两次 → 次数 1→2；list_completions 带上该 script。"""
    with Session(engine) as session:
        assert completion_store.record_completion(session, "u1", "d1") == 1
        assert completion_store.record_completion(session, "u1", "d1") == 2
        assert completion_store.list_completions(session, "u1") == {"d1": 2}
        # 另一个脚本独立计数。
        assert completion_store.record_completion(session, "u1", "l2-order") == 1
        assert completion_store.list_completions(session, "u1") == {"d1": 2, "l2-order": 1}


# ── 4. /progress 端点降级路径 ──────────────────────────────────────────
def test_progress_unknown_script_returns_empty(client):
    """脚本不存在 → goals_met=[]（不炸、不 500）。"""
    resp = client.post(
        "/scripts/nope-not-a-script/progress",
        json={"messages": [{"role": "user", "content": "你好"}]},
    )
    assert resp.status_code == 200
    assert resp.json() == {"goals_met": []}


def test_progress_judge_failure_degrades_to_all_false(client, monkeypatch):
    """判官抛异常 → 路由 catch 成全 False（长度对齐脚本 goals），绝不 500。"""

    def _boom(*_a, **_k):
        raise RuntimeError("LLM 抽风")

    # 打在路由 import 进来的符号上。
    monkeypatch.setattr("app.routers.scripts.judge_goals", _boom)
    resp = client.post(
        "/scripts/d1/progress",
        json={"messages": [{"role": "user", "content": "你好"}]},
    )
    assert resp.status_code == 200
    d1 = get_script("d1")
    assert d1 is not None
    assert resp.json()["goals_met"] == [False] * len(d1.goals)


def test_complete_endpoint_records(client):
    """POST /complete → 累计次数（含本次），重复调 +1。"""
    r1 = client.post("/scripts/d1/complete")
    assert r1.status_code == 200
    assert r1.json() == {"script_id": "d1", "times_completed": 1}
    r2 = client.post("/scripts/d1/complete")
    assert r2.json()["times_completed"] == 2
    # completions 端点带上。
    comp = client.get("/scripts/completions")
    assert comp.json()["completions"]["d1"] == 2
