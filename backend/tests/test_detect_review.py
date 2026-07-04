"""/detect 的「答对判定 → SRS 回写」测试（M3-d）。

场景：用户之前犯过错（库里有到期的错误点），这轮 /detect 带着清单去识别，
模型返回的 reviews 判定要被换算成 SRS 升级/降级写回数据库。三个关键行为：
1. 判定 used_correctly → 该行按「答对」升级（间隔 1 天、进入巩固中）。
2. 同一轮"既判定答对、又识别出同一个点的错误"→ 以错误识别为准（复犯降级，不升级）。
3. 模型幻觉出清单外的序号（item 越界）→ 静默忽略，请求照常 200。

LLM 不真调（detect_errors 被 monkeypatch 成返回固定 DetectOutput），临时库套路
同 test_error_store.py。📘[手册:㉛㉜]
"""

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine, select

from app.db import get_session
from app.main import app
from app.models.error import StoredError
from app.schemas.error import DetectOutput, ErrorRecord, ReviewOutcome
from app.services import error_store, srs


def make_error() -> ErrorRecord:
    """测试用的固定错误记录（和 test_error_store 同款，dedup_key 可预期）。"""
    return ErrorRecord(
        type="grammar",
        original="一个书",
        correction="一本书",
        explanation="本の量詞は「本」です",
    )


@pytest.fixture
def engine(tmp_path):
    eng = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    SQLModel.metadata.create_all(eng)
    return eng


@pytest.fixture
def client(engine):
    """指向临时库的 API 测试客户端（dependency_overrides 换掉 get_session）。📘[手册:㉜]"""

    def override_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    yield TestClient(app)
    app.dependency_overrides.clear()


def seed_due_error(engine) -> str:
    """先给默认用户 'dev'（请求不带 X-User-Id 时的兜底）存一条错误。
    新错误点的初始状态是「立刻到期」→ /detect 查 due 清单时必然带上它。返回 dedup_key。"""
    with Session(engine) as session:
        error_store.save_errors(session, "dev", [make_error()])
    return error_store.dedup_key(make_error())


def fake_detect(result: DetectOutput):
    """造一个"返回固定结果"的 detect_errors 替身（签名和真函数对齐，含 M3.1 的 beat）。"""
    return lambda msgs, user_id, checklist=None, beat=None: result


def get_row(engine) -> StoredError:
    with Session(engine) as session:
        return session.exec(select(StoredError)).one()


def post_detect(client) -> None:
    res = client.post(
        "/detect",
        json={"messages": [{"role": "user", "content": "我买了一本书"}]},
    )
    assert res.status_code == 200


# ── 1. used_correctly → 升级 ─────────────────────────────────────────
def test_used_correctly_upgrades_srs(client, engine, monkeypatch):
    seed_due_error(engine)
    # 模型判定：清单第 1 点被正确用上了；这轮没有新错误。
    verdict = DetectOutput(errors=[], reviews=[ReviewOutcome(item=1, outcome="used_correctly")])
    monkeypatch.setattr("app.routers.errors.detect_errors", fake_detect(verdict))

    post_detect(client)

    row = get_row(engine)
    assert row.interval_days == srs.FIRST_INTERVAL_DAYS  # 首次答对 → 间隔 1 天
    assert row.mastery_state == "learning"
    assert row.occurrence_count == 1  # 没再犯，次数不动


# ── 2. 同轮既答对又再犯同点 → 以错误识别为准（降级）──────────────────
def test_repeat_offense_wins_over_used_correctly(client, engine, monkeypatch):
    seed_due_error(engine)
    # 自相矛盾的判定：reviews 说用对了，errors 里却又识别出同一个点的错误。
    verdict = DetectOutput(
        errors=[make_error()],  # dedup_key 和清单第 1 点相同 → 复犯
        reviews=[ReviewOutcome(item=1, outcome="used_correctly")],
    )
    monkeypatch.setattr("app.routers.errors.detect_errors", fake_detect(verdict))

    post_detect(client)

    row = get_row(engine)
    assert row.occurrence_count == 2  # 按复犯累计
    assert row.mastery_state == "to_review"  # 降级，而不是升级
    assert row.interval_days == srs.LAPSE_INTERVAL_DAYS


# ── 3. item 越界 → 忽略不炸 ──────────────────────────────────────────
def test_out_of_range_item_is_ignored(client, engine, monkeypatch):
    seed_due_error(engine)
    # 清单只有 1 条，模型却幻觉出第 5 条 → 应被路由的越界防御滤掉。
    verdict = DetectOutput(errors=[], reviews=[ReviewOutcome(item=5, outcome="used_correctly")])
    monkeypatch.setattr("app.routers.errors.detect_errors", fake_detect(verdict))

    post_detect(client)  # 200，不炸

    row = get_row(engine)
    assert row.interval_days == 0.0  # 状态原封不动（既没升级也没降级）
    assert row.mastery_state == "to_review"


# ── 4. not_attempted → 不奖不罚 ──────────────────────────────────────
def test_not_attempted_leaves_state_untouched(client, engine, monkeypatch):
    seed_due_error(engine)
    verdict = DetectOutput(errors=[], reviews=[ReviewOutcome(item=1, outcome="not_attempted")])
    monkeypatch.setattr("app.routers.errors.detect_errors", fake_detect(verdict))

    post_detect(client)

    row = get_row(engine)
    assert row.interval_days == 0.0
    assert row.mastery_state == "to_review"
    assert row.occurrence_count == 1
