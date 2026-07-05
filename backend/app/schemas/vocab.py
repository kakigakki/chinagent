"""生词本的数据形状（DTO）（M4.5）。

放在 schemas/：路由拿它做请求校验、业务/LLM 拿它当"想要的输出结构"、响应拿它序列化。
和表模型 models/vocab.py 的分工同 error 那对：DTO 管"对外/对 LLM 的形状 + 校验"，
表模型管"库里一行长啥样"。

- VocabOut：对外的一条生词（不暴露 id/user_id 之外的存储细节；id 前端删词要用）。
- AddVocabRequest / SuggestRequest：两个 POST 的请求体。
- VocabCandidate / SuggestResponse：小梅推荐的候选（只返回给前端确认，不落库）。
- VocabFill：手动加词时 LLM 补全的结构（pinyin 由 pypinyin 出，故这里只要 meaning_ja；
  但为让"补词"这一次 structured 调用形状自洽，仍收 meaning_ja 一个字段）。

📘 本文件涉及的难语法：⑪ Pydantic模型 / ⑲ Literal / ㉒ field_validator / ㉝ from_attributes
   —— 详见 PYTHON_NOTES.md
"""

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.chat import Message

# 生词来源三态：clicked（对话点词，M4.6 接线）/ manual（手动）/ suggested（推荐后勾选）。
VocabSource = Literal["clicked", "manual", "suggested"]

# 平假名 + 片假名区间：判断"是不是日语"的可靠信号（复用 error schema 的思路）。
_KANA = re.compile(r"[぀-ヿ]")


class VocabOut(BaseModel):
    """对外的一条生词：词 + 拼音 + 日语释义 + 来源 + SRS 掌握进度 + id（删词用）。"""

    # from_attributes=True：允许 model_validate(数据库行) 直接从 ORM 对象属性读值建模型。📘[手册:㉝]
    model_config = ConfigDict(from_attributes=True)

    id: int  # 前端 DELETE /vocab/{id} 要用
    word: str
    pinyin: str
    meaning_ja: str
    source: VocabSource
    mastery_state: Literal["to_review", "learning", "mastered"]  # SRS 掌握度
    interval_days: float
    next_review_at: datetime  # 下次该复习（naive UTC）
    added_at: datetime  # 加入时间（naive UTC）


class AddVocabRequest(BaseModel):
    """POST /vocab 的请求体：一个词 + 来源，pinyin / meaning_ja 缺省由后端补。

    M4.6 扩展：接对话点词查义（/define）来的词——那条词的 pinyin/meaning_ja 已在查义时
    算过一次，随请求一起传进来，路由就**跳过 fill_word 的 LLM 调用**直接用（省一次 LLM）。
    - source：clicked（对话点词）/ manual（手动）/ suggested（推荐后勾选），默认 manual。
    - pinyin / meaning_ja：可选；两者都给才跳过 LLM，只给一个视为没给（走原补全逻辑）。
    """

    # 1~20 字：太短没意义、太长多半不是"一个词"（防误用成整句）。
    word: str = Field(min_length=1, max_length=20)
    source: VocabSource = "manual"  # 生词来源三态（VocabSource = Literal[...]）📘[手册:⑲]
    # 点词来源会带上已算好的拼音/释义；手动加词不带（None）→ 路由走 fill_word 补。
    pinyin: str | None = None
    meaning_ja: str | None = None


class SuggestRequest(BaseModel):
    """POST /vocab/suggest 的请求体：要几个候选 + 可选的 HSK 档位（辅助定难度）。"""

    count: int = Field(default=5, ge=1, le=8)  # 一次最多推 8 个，别刷屏
    hsk_level: int | None = Field(default=None, ge=1, le=6)  # 用户自报档位（可选）


class VocabFill(BaseModel):
    """手动加词时，LLM 为一个词补出的结构（本期只要 meaning_ja；pinyin 走 pypinyin 零 LLM）。

    meaning_ja 校验必须含假名（面向日本学习者）——校验一 raise，instructor 会让模型重做。📘[手册:㉒]
    """

    meaning_ja: str

    @field_validator("meaning_ja")
    @classmethod
    def _must_be_japanese(cls, v: str) -> str:
        if not _KANA.search(v):
            raise ValueError("meaning_ja は必ず日本語（かな交じり）で書いてください")
        return v


class VocabCandidate(BaseModel):
    """小梅推荐的一个候选词：词 + 拼音 + 日语释义 + 推荐理由（给用户判断要不要收）。

    meaning_ja 同样校验含假名。pinyin 让模型一起产（推荐是一次调用出 N 个，若也走 pypinyin
    要逐个补、代码更绕；推荐档模型出拼音够用，落库时用户勾选后前端把整条回传即可）。
    """

    word: str
    pinyin: str
    meaning_ja: str
    reason: str  # 为什么推荐（如「点餐场景常用」）——日语，给用户看

    @field_validator("meaning_ja")
    @classmethod
    def _must_be_japanese(cls, v: str) -> str:
        if not _KANA.search(v):
            raise ValueError("meaning_ja は必ず日本語（かな交じり）で書いてください")
        return v


class SuggestResponse(BaseModel):
    """POST /vocab/suggest 的响应：一组候选。**只返回给前端确认，不落库**（用户勾选才加）。"""

    candidates: list[VocabCandidate]


# ── 生词自动判定（M4.7 二期 A，独立判官，和 detect 解耦）────────────────────
class VocabCheckRequest(BaseModel):
    """POST /vocab/check 的请求体：把当前对话历史送去给「生词判官」判定。

    messages 复用 chat 的 Message（role/content），前端自由聊天每轮用户发言后并排调一次。
    """

    messages: list[Message]


class VocabCheckResult(BaseModel):
    """判官 + 写回的结果：本轮被判「用对」并已推进 SRS 的词（供前端可选刷新；静默也无妨）。"""

    reviewed: list[str]
