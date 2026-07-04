"""翻译辅助·理解侧的数据形状（M4.6）。

三个端点的请求/响应都在这里。分工同 speech.py / vocab.py：routers/ 拿它做请求校验
（长度上限在校验层直接 422 拦下），services/ 拿它当"想要的输出结构"喂给 LLM / 序列化。

- /segment：把小梅的一条消息切成「可点的词」，每词顺带带调拼音（纯本地 jieba+pypinyin）。
  关键决定见 design.md：分词和拼音注音一次返回，前端「词可点 + 词上带 ruby」两功能共存。
- /define：点一个词 → 拼音 + **语境**日语义（这个词在这句里的意思，不是干巴巴词典义）。
- /translate：小梅整条回复的日语全文翻译。

define / translate 的 meaning_ja / translation 都校验含假名（面向日本学习者，复用
error/vocab schema 的假名 validator 思路——校验一 raise，instructor 会让模型重做）。

📘 本文件涉及的难语法：⑪ Pydantic模型 / ㉒ field_validator —— 详见 PYTHON_NOTES.md
"""

import re

from pydantic import BaseModel, Field, field_validator

# 平假名 + 片假名区间：判断"是不是日语"的可靠信号（同 error/vocab schema）。
_KANA = re.compile(r"[぀-ヿ]")


# ── /segment：分词 + 每词拼音 ─────────────────────────────────────────
class SegmentRequest(BaseModel):
    # 分词是纯本地计算（jieba + pypinyin，无 LLM），上限宽松些（2000 字防滥用即可，同 /pinyin）。
    text: str = Field(min_length=1, max_length=2000)


class SegmentToken(BaseModel):
    """一个分词单元：t = 词（可能是词/标点/外文片段），py = 词级带调拼音或 None。

    含汉字的词 py 是空格分隔的带调拼音（如「银行」→「yín háng」）；标点/外文/空白
    这类没有拼音的 py=None——前端据此决定「这词可点 + 套 ruby」还是「原样不可点输出」。
    """

    t: str
    py: str | None


class SegmentResponse(BaseModel):
    tokens: list[SegmentToken]


# ── /define：点词查义（语境义）────────────────────────────────────────
class DefineRequest(BaseModel):
    # 要查的词：1~20 字（同 AddVocabRequest.word，防误传整句进来）。
    word: str = Field(min_length=1, max_length=20)
    # 该词所在的整句（给 LLM 做"语境义"的上下文）；上限同分词。
    context: str = Field(min_length=1, max_length=2000)


class WordDef(BaseModel):
    """点词查义的结果：词 + 拼音 + 语境日语义。

    只有 meaning_ja 由 LLM 产（走含假名校验）；pinyin 走 pypinyin 零 LLM、word 原样回填，
    所以这两个字段不参与 LLM 输出——见 services/translate.define_word 的拼装。
    """

    word: str
    pinyin: str
    meaning_ja: str

    @field_validator("meaning_ja")
    @classmethod
    def _must_be_japanese(cls, v: str) -> str:
        if not _KANA.search(v):
            raise ValueError("meaning_ja は必ず日本語（かな交じり）で書いてください")
        return v


# ── /translate：整句翻译 ──────────────────────────────────────────────
class TranslateRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class TranslateResponse(BaseModel):
    """整句翻译结果。translation 校验含假名（日语译文必然带假名）。"""

    translation: str

    @field_validator("translation")
    @classmethod
    def _must_be_japanese(cls, v: str) -> str:
        if not _KANA.search(v):
            raise ValueError("translation は必ず日本語（かな交じり）で書いてください")
        return v
