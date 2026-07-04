"""自定义脚本（M5 Part B）的单测。

不真调 LLM（monkeypatch complete_structured 返固定 Script），验证：
1. generate：把 description/hsk_level 造成 Script 草稿 → category=custom / id=draft / level_range 跟随。
2. save：落库 + id 前缀 custom- + list_custom 能查回来。
3. delete_custom：越权（删别人的）→ False，行还在。
4. GET /scripts：内置 + 该用户自定义合并返回。
5. POST /scripts/generate LLM 失败 → 502（不是 500 堆栈）。

数据库用 tmp_path 临时库（dependency_overrides 换掉 get_session），不碰开发库。

📘 本文件涉及的难语法：㉛ monkeypatch / ㉜ TestClient 与 dependency_overrides —— 详见 PYTHON_NOTES.md
"""

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine, select

from app.db import get_session
from app.main import app
from app.models.custom_script import CustomScript
from app.schemas.script import Beat, Script
from app.services import custom_scripts
from app.services.scripts import list_scripts


def _fake_script() -> Script:
    """一个固定的、字段填全的 Script（模拟 LLM 产出）。id/category 故意填"错"，验证服务层会规整。"""
    return Script(
        id="whatever",  # generate 应覆盖成 draft
        title="跟房东谈租房",
        category="daily",  # generate 应覆盖成 custom
        hsk_level=3,
        level_range="HSK 9",  # generate 应覆盖成 HSK 3
        goal="向房东咨询房子并就租金达成一致",
        roles="AI = 房东；用户 = 租客",
        target_points=["租金 / 押金", "能不能便宜点", "看房时间", "押一付三"],
        interference_notes="家賃(JP) → 中文「房租 / 租金」；敷金(JP) → 「押金」",
        beats=[
            Beat(intent="问房", ai_prompt="回应用户问房", expect="用户问房子还在不在"),
            Beat(intent="约看房", ai_prompt="约时间", expect="用户提议看房时间"),
            Beat(intent="谈价", ai_prompt="回应砍价", expect="用户说能不能便宜点"),
            Beat(intent="确认", ai_prompt="确认付款方式", expect="用户确认押一付三"),
        ],
        branches="卡住 → 给选项；进阶 → 房东临时涨价逼用户应对",
        success="谈定租金并约定下一步",
    )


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


# ── 1. generate：造草稿、规整元字段、不落库 ──────────────────────────────
def test_generate_returns_draft(monkeypatch):
    """generate 走被 mock 的 complete_structured，产出 category=custom / id=draft / level_range 跟随的草稿。"""
    monkeypatch.setattr(
        "app.services.custom_scripts.complete_structured",
        lambda messages, system, response_model, model=None: _fake_script(),
    )
    script = custom_scripts.generate("跟中国房东谈租房", 3)
    assert script.id == "draft"  # 占位，未落库
    assert script.category == "custom"
    assert script.hsk_level == 3
    assert script.level_range == "HSK 3"
    assert len(script.beats) == 4


# ── 2. save：落库 + id 前缀 + list_custom 查回来 ─────────────────────────
def test_save_persists_with_custom_prefix(engine):
    with Session(engine) as session:
        saved = custom_scripts.save(session, "u1", _fake_script())
    assert saved.id.startswith("custom-")
    assert saved.category == "custom"

    # 落库确认。
    with Session(engine) as session:
        rows = list(session.exec(select(CustomScript)).all())
        assert len(rows) == 1
        assert rows[0].id == saved.id
        assert rows[0].user_id == "u1"

        # list_custom 能反序列化查回来（含正式 id）。
        listed = custom_scripts.list_custom(session, "u1")
    assert [s.id for s in listed] == [saved.id]
    assert listed[0].title == "跟房东谈租房"


# ── 3. delete_custom 越权 → False ────────────────────────────────────────
def test_delete_cross_user_is_false(engine):
    with Session(engine) as session:
        saved = custom_scripts.save(session, "owner", _fake_script())
    # attacker 来删：越权 → False，行还在。
    with Session(engine) as session:
        assert custom_scripts.delete_custom(session, "attacker", saved.id) is False
        assert len(list(session.exec(select(CustomScript)).all())) == 1
    # 本人删：True。
    with Session(engine) as session:
        assert custom_scripts.delete_custom(session, "owner", saved.id) is True


# ── 4. GET /scripts 合并内置 + 自定义 ────────────────────────────────────
def test_get_scripts_merges_builtin_and_custom(client, engine):
    builtin_count = len(list_scripts())
    # 先存一个自定义脚本。
    with Session(engine) as session:
        custom_scripts.save(session, "dev", _fake_script())  # 不带头 → user_id='dev'

    res = client.get("/scripts")
    assert res.status_code == 200
    body = res.json()
    assert len(body) == builtin_count + 1
    # 内置在前、自定义随后。
    assert body[0]["id"] == "d1"
    assert body[-1]["category"] == "custom"
    assert body[-1]["id"].startswith("custom-")


def test_get_scripts_isolates_by_user(client, engine):
    """A 用户的自定义脚本不该出现在 B 用户的列表里。"""
    with Session(engine) as session:
        custom_scripts.save(session, "A", _fake_script())

    listed_b = client.get("/scripts", headers={"X-User-Id": "B"}).json()
    assert all(not s["id"].startswith("custom-") for s in listed_b)


# ── 5. POST /scripts/generate LLM 失败 → 502 ────────────────────────────
def test_generate_llm_failure_returns_502(client, monkeypatch):
    def boom(messages, system, response_model, model=None):
        raise RuntimeError("llm down")

    monkeypatch.setattr("app.services.custom_scripts.complete_structured", boom)

    res = client.post("/scripts/generate", json={"description": "谈租房", "hsk_level": 3})
    assert res.status_code == 502  # 明确报错，不是 500 堆栈


# ── 6. POST /scripts/generate 返草稿、不落库 ─────────────────────────────
def test_generate_endpoint_does_not_persist(client, engine, monkeypatch):
    monkeypatch.setattr(
        "app.services.custom_scripts.complete_structured",
        lambda messages, system, response_model, model=None: _fake_script(),
    )
    res = client.post("/scripts/generate", json={"description": "谈租房", "hsk_level": 3})
    assert res.status_code == 200
    assert res.json()["id"] == "draft"
    assert res.json()["category"] == "custom"
    # 关键：生成不落库。
    with Session(engine) as session:
        assert list(session.exec(select(CustomScript)).all()) == []


# ── 7. POST /scripts 保存端点 → 返正式 id ────────────────────────────────
def test_save_endpoint_returns_real_id(client, engine):
    payload = _fake_script().model_dump()
    res = client.post("/scripts", json=payload)
    assert res.status_code == 200
    assert res.json()["id"].startswith("custom-")

    listed = client.get("/scripts").json()
    assert any(s["id"].startswith("custom-") for s in listed)
