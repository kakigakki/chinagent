"""生词本路由的单测（M4.5 Step 2）。

验证四个端点，且 LLM 不真调（monkeypatch fill_word / suggest_words）：
1. POST /vocab：手动加词 → 补拼音+释义 → 落库 → 返回；GET /vocab 能查到。
2. POST /vocab 补释义失败 → 502（不是 500 堆栈），且不落库。
3. POST /vocab/suggest：**只返回候选，不落库**（关键约束）。
4. DELETE /vocab/{id}：本人删成功 204；删别人的 → 404。

数据库用 tmp_path 临时库（dependency_overrides 换掉 get_session），不碰开发库。

📘 本文件涉及的难语法：㉛ monkeypatch / ㉜ TestClient 与 dependency_overrides —— 详见 PYTHON_NOTES.md
"""

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine, select

from app.db import get_session
from app.main import app
from app.models.vocab import VocabItem
from app.schemas.vocab import VocabCandidate, VocabFill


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


# ── 1. 手动加词落库 + 列表 ────────────────────────────────────────────
def test_add_vocab_fills_and_persists(client, engine, monkeypatch):
    """POST /vocab：拼音真算（pypinyin）、释义走被 mock 的 fill_word、落库后 GET 能查到。"""
    # 路由是 `from app.services import vocab` 调用的，patch vocab.fill_word 这份引用。
    monkeypatch.setattr(
        "app.routers.vocab.vocab.fill_word",
        lambda word: VocabFill(meaning_ja="お金を扱う機関"),
    )

    res = client.post("/vocab", json={"word": "银行"})
    assert res.status_code == 200
    body = res.json()
    assert body["word"] == "银行"
    assert body["pinyin"] == "yín háng"  # 词级拼音真的算出来了
    assert body["meaning_ja"] == "お金を扱う機関"
    assert body["source"] == "manual"
    assert body["mastery_state"] == "to_review"
    assert "id" in body

    # 落库确认 + GET /vocab 能列出。
    with Session(engine) as session:
        rows = list(session.exec(select(VocabItem)).all())
    assert len(rows) == 1

    listed = client.get("/vocab").json()
    assert [v["word"] for v in listed] == ["银行"]


# ── 2. 补释义失败 → 502，不落库 ───────────────────────────────────────
def test_add_vocab_llm_failure_returns_502(client, engine, monkeypatch):
    def boom(word):
        raise RuntimeError("llm down")

    monkeypatch.setattr("app.routers.vocab.vocab.fill_word", boom)

    res = client.post("/vocab", json={"word": "银行"})
    assert res.status_code == 502  # 明确报错，不是 500 堆栈

    with Session(engine) as session:
        rows = list(session.exec(select(VocabItem)).all())
    assert rows == []  # LLM 失败时没有落库


# ── 3. 推荐只返候选、不落库（关键约束）───────────────────────────────
def test_suggest_returns_candidates_without_persisting(client, engine, monkeypatch):
    fake = [
        VocabCandidate(
            word="打招呼", pinyin="dǎ zhāo hū", meaning_ja="挨拶する", reason="よく使う"
        ),
        VocabCandidate(
            word="点菜", pinyin="diǎn cài", meaning_ja="料理を注文する", reason="レストランで"
        ),
    ]
    monkeypatch.setattr(
        "app.routers.vocab.vocab.suggest_words",
        lambda count, hsk_level, existing: fake,
    )

    res = client.post("/vocab/suggest", json={"count": 2})
    assert res.status_code == 200
    cands = res.json()["candidates"]
    assert [c["word"] for c in cands] == ["打招呼", "点菜"]

    # 关键：推荐**不落库**。
    with Session(engine) as session:
        rows = list(session.exec(select(VocabItem)).all())
    assert rows == []


# ── 3b. clicked 来源带 pinyin+meaning_ja → 跳过 LLM（M4.6）────────────
def test_add_vocab_clicked_skips_llm(client, engine, monkeypatch):
    """点词查义来的词带着已算好的 pinyin/meaning_ja → 直接落库，fill_word 零调用、source=clicked。"""
    calls = {"n": 0}

    def spy(word):
        calls["n"] += 1
        raise AssertionError("fill_word 不该被调用")

    monkeypatch.setattr("app.routers.vocab.vocab.fill_word", spy)

    res = client.post(
        "/vocab",
        json={
            "word": "打招呼",
            "source": "clicked",
            "pinyin": "dǎ zhāo hu",
            "meaning_ja": "挨拶する",
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["word"] == "打招呼"
    assert body["pinyin"] == "dǎ zhāo hu"  # 用请求里带的，不重算
    assert body["meaning_ja"] == "挨拶する"
    assert body["source"] == "clicked"
    assert calls["n"] == 0  # 关键：一次 LLM 都没走

    with Session(engine) as session:
        rows = list(session.exec(select(VocabItem)).all())
    assert len(rows) == 1
    assert rows[0].source == "clicked"


def test_add_vocab_clicked_missing_meaning_falls_back_to_llm(client, engine, monkeypatch):
    """只给 pinyin 不给 meaning_ja（半吊子）→ 视为没给，仍走 fill_word 补释义。"""
    monkeypatch.setattr(
        "app.routers.vocab.vocab.fill_word",
        lambda word: VocabFill(meaning_ja="お金を扱う機関"),
    )
    res = client.post(
        "/vocab",
        json={"word": "银行", "source": "clicked", "pinyin": "yín háng"},
    )
    assert res.status_code == 200
    assert res.json()["meaning_ja"] == "お金を扱う機関"  # 走了 LLM 补的


# ── 4. 删词 + 越权 ────────────────────────────────────────────────────
def test_delete_vocab(client, engine, monkeypatch):
    monkeypatch.setattr(
        "app.routers.vocab.vocab.fill_word",
        lambda word: VocabFill(meaning_ja="お金を扱う機関"),
    )
    item_id = client.post("/vocab", json={"word": "银行"}).json()["id"]

    # 本人删（不带 X-User-Id → 'dev'，加词也是 'dev'）：204。
    res = client.delete(f"/vocab/{item_id}")
    assert res.status_code == 204

    # 再删（已不存在）：404。
    res = client.delete(f"/vocab/{item_id}")
    assert res.status_code == 404


def test_delete_cross_user_is_404(client, engine, monkeypatch):
    monkeypatch.setattr(
        "app.routers.vocab.vocab.fill_word",
        lambda word: VocabFill(meaning_ja="お金を扱う機関"),
    )
    # owner 加词（带自己的 user id）。
    item_id = client.post("/vocab", json={"word": "银行"}, headers={"X-User-Id": "owner"}).json()[
        "id"
    ]
    # attacker 来删：越权 → 404，词还在。
    res = client.delete(f"/vocab/{item_id}", headers={"X-User-Id": "attacker"})
    assert res.status_code == 404
    with Session(engine) as session:
        assert len(list(session.exec(select(VocabItem)).all())) == 1
