"""水平测评的数据模型（M5 Part C）。

「从已有对话估 HSK 档位」的轻量方案：不做独立多轮 onboarding 剧本，直接把用户在当前
对话里说过的中文喂给 LLM，估出一个 HSK 档位 + 一句面向用户的日语理由。

- AssessRequest.messages 复用 chat 的 Message 形状（role + content），前端把当前对话原样传来。
- AssessResult 既是 API 返回形状，又直接当「想要的输出结构」交给 LLM（同 ErrorList 的用法）——
  Pydantic 模型是唯一真相源，hsk_level 的 1~6 边界、reason 的「必须日语」都写成校验，
  校验不过 instructor 会让模型重做。

📘 本文件涉及的难语法：⑪ Pydantic模型 / ㉒ field_validator —— 详见 PYTHON_NOTES.md
"""

import re

from pydantic import BaseModel, Field, field_validator

from app.schemas.chat import Message

# 平假名 + 片假名区间（同 schemas/error.py 的思路）：reason 面向日本用户、必须是日语，
# "有没有假名"是"是不是日语"的可靠信号。
_KANA = re.compile(r"[぀-ヿ]")


class AssessRequest(BaseModel):
    # 当前对话历史（复用 chat 的 Message：role=user/assistant + content）。
    # Field(min_length=1)：空对话没法估档，校验层直接 422 拦下。
    # 「用户发言够不够」的判断放前端（<3 条不给测），后端只保底不为空。
    messages: list[Message] = Field(min_length=1)


class AssessResult(BaseModel):
    """估档结果：HSK 档位 + 一句面向用户的日语理由。"""

    # Field(ge=1, le=6)：档位必须落在 1~6；模型给出界外值 instructor 会让它重做。
    hsk_level: int = Field(ge=1, le=6)
    # 面向用户的一句话理由（日语，かな交じり）——展示在「你大概是 HSK n（理由）」里。
    reason: str

    @field_validator("reason")
    @classmethod
    def _reason_must_be_japanese(cls, v: str) -> str:
        if not _KANA.search(v):
            # 报错信息会被 instructor 转发给模型，写清楚"要怎么改"。
            raise ValueError("reason は必ず日本語（かな交じり）で書いてください")
        return v
