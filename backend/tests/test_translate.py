"""翻译辅助·理解侧的单测（M4.6 Step 1）。

覆盖三个端点：
1. /segment：纯本地（jieba+pypinyin，真跑不 mock）——分词、汉字词带拼音、标点 py=None。
2. /define：monkeypatch complete_structured 返固定对象 → 断言响应形状（拼音本地算）；LLM 失败 → 502。
3. /translate：monkeypatch complete_structured → 断言 translation；LLM 失败 → 502。

/define、/translate 的 LLM 调用在 service 里走 `complete_structured`（模块内直接导入的引用），
所以 patch `app.services.translate.complete_structured` 这份引用。

📘 本文件涉及的难语法：㉛ monkeypatch / ㉜ TestClient —— 详见 PYTHON_NOTES.md
"""

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.translate import TranslateResponse, WordDef

client = TestClient(app)


# ── 1. /segment：纯本地分词 + 拼音 ────────────────────────────────────
def test_segment_splits_words_with_pinyin():
    """'我去银行' → 词列表；含汉字的词带词级带调拼音（银行→yín háng，词库消歧多音字）。"""
    res = client.post("/segment", json={"text": "我去银行"})
    assert res.status_code == 200
    tokens = res.json()["tokens"]
    # 逐词拼回原文，确保没漏字。
    assert "".join(t["t"] for t in tokens) == "我去银行"
    by_word = {t["t"]: t["py"] for t in tokens}
    assert "银行" in by_word
    assert by_word["银行"] == "yín háng"  # 词级拼音：háng 不是 xíng
    # 所有汉字词都有拼音（非 None）。
    for t in tokens:
        if any("一" <= ch <= "鿿" for ch in t["t"]):
            assert t["py"] is not None


def test_segment_punctuation_has_null_pinyin():
    """标点/外文这类不含汉字的 token → py=None（前端原样输出、不可点）。"""
    res = client.post("/segment", json={"text": "你好，世界"})
    assert res.status_code == 200
    tokens = res.json()["tokens"]
    comma = next(t for t in tokens if t["t"] == "，")
    assert comma["py"] is None


def test_segment_empty_text_is_422():
    """空文本被 min_length=1 拦下（422），不到 service。"""
    assert client.post("/segment", json={"text": ""}).status_code == 422


# ── 2. /define：语境查义（mock LLM）───────────────────────────────────
def test_define_returns_pinyin_and_meaning(monkeypatch):
    """拼音本地真算、meaning_ja 走被 mock 的 complete_structured；word 用请求里的原词。"""
    monkeypatch.setattr(
        "app.services.translate.complete_structured",
        lambda messages, system, model: WordDef(
            word="ignored", pinyin="ignored", meaning_ja="お金を扱う機関"
        ),
    )
    res = client.post("/define", json={"word": "银行", "context": "我去银行取钱"})
    assert res.status_code == 200
    body = res.json()
    assert body["word"] == "银行"  # 用传入的词，不信模型乱填的 word
    assert body["pinyin"] == "yín háng"  # 本地算，不信模型的 pinyin
    assert body["meaning_ja"] == "お金を扱う機関"


def test_define_llm_failure_returns_502(monkeypatch):
    def boom(messages, system, model):
        raise RuntimeError("llm down")

    monkeypatch.setattr("app.services.translate.complete_structured", boom)
    res = client.post("/define", json={"word": "银行", "context": "我去银行取钱"})
    assert res.status_code == 502


# ── 3. /translate：整句翻译（mock LLM）────────────────────────────────
def test_translate_returns_japanese(monkeypatch):
    monkeypatch.setattr(
        "app.services.translate.complete_structured",
        lambda messages, system, model: TranslateResponse(translation="今日は天気がいいですね。"),
    )
    res = client.post("/translate", json={"text": "今天天气真好。"})
    assert res.status_code == 200
    assert res.json()["translation"] == "今日は天気がいいですね。"


def test_translate_llm_failure_returns_502(monkeypatch):
    def boom(messages, system, model):
        raise RuntimeError("llm down")

    monkeypatch.setattr("app.services.translate.complete_structured", boom)
    res = client.post("/translate", json={"text": "今天天气真好。"})
    assert res.status_code == 502
