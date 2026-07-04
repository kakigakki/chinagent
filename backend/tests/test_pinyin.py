"""拼音标注服务的单测（M3.5）。

annotate 是纯函数（零 LLM / 零网络），可以全覆盖：
1. 基础对齐：「你好」逐字配拼音、标点 p=None。
2. 多音字走词库：「银行」→ háng（逐字查会得 xíng——这是「必须整句喂 pypinyin」的证据）。
3. 边界：空串 / 纯 ASCII / 中日混排（假名 p=None）/ emoji / 换行。
4. 端点：POST /pinyin 的响应形状（顺带验证路由挂载）。
"""

from fastapi.testclient import TestClient

from app.main import app
from app.services.pinyin import annotate


def as_pairs(text: str) -> list[tuple[str, str | None]]:
    """把 token 列表压成 (字, 拼音) 元组列表，断言写起来短。"""
    return [(tok.t, tok.p) for tok in annotate(text)]


# ── 1. 基础对齐 ──────────────────────────────────────────────────────
def test_nihao_alignment_and_punctuation():
    assert as_pairs("你好，小梅！") == [
        ("你", "nǐ"),
        ("好", "hǎo"),
        ("，", None),  # 标点：p=None
        ("小", "xiǎo"),
        ("梅", "méi"),
        ("！", None),
    ]


def test_every_char_is_preserved_in_order():
    # 逐字对齐的硬性质：把 t 全拼回去必须**恰好还原原文**（一个字不多不少、顺序不变）。
    text = "早上好！我想去 ABC 银行取钱，行吗？😀"
    assert "".join(tok.t for tok in annotate(text)) == text


# ── 2. 多音字用词库（整句分析）───────────────────────────────────────
def test_polyphone_yinhang_uses_word_context():
    pairs = dict(as_pairs("我去银行取钱"))
    assert pairs["行"] == "háng"  # 「银行」的行 —— 词库判对


def test_polyphone_xing_in_other_context():
    pairs = dict(as_pairs("这是一行诗"))
    assert pairs["行"] == "xíng"  # 「一行诗」的行 —— 同一个字、不同上下文、不同读音


# ── 3. 边界 ─────────────────────────────────────────────────────────
def test_empty_string_returns_empty_list():
    assert annotate("") == []


def test_pure_ascii_all_none():
    assert as_pairs("hello!") == [(c, None) for c in "hello!"]


def test_japanese_kana_mixed_text():
    # 中日混排：假名（pypinyin 会把连续非汉字合并成一项，这里验证逐字拆回）p=None，汉字照常注音。
    pairs = as_pairs("こんにちは小梅")
    assert pairs[:5] == [(c, None) for c in "こんにちは"]
    assert pairs[5:] == [("小", "xiǎo"), ("梅", "méi")]


def test_emoji_and_newline_are_none():
    pairs = dict(as_pairs("你\n😀"))
    assert pairs["\n"] is None
    assert pairs["😀"] is None
    assert pairs["你"] == "nǐ"


# ── 4. 端点形状 ─────────────────────────────────────────────────────
def test_pinyin_endpoint():
    client = TestClient(app)  # 不用 with：不触发 lifespan，避免动到开发库 📘[手册:㉜]
    res = client.post("/pinyin", json={"text": "你好"})
    assert res.status_code == 200
    assert res.json() == {"tokens": [{"t": "你", "p": "nǐ"}, {"t": "好", "p": "hǎo"}]}


def test_pinyin_endpoint_rejects_empty_text():
    client = TestClient(app)
    assert client.post("/pinyin", json={"text": ""}).status_code == 422
