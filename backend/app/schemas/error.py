"""错误识别的数据模型（M2）。

ErrorList 既是 API 返回的形状，又作为「想要的输出结构」直接交给 LLM
（见 services/errors.py 的 complete_structured 调用）——Pydantic 模型是唯一真相源。

本里程碑(M2)只到"识别 + 展示"，持久化/SRS 字段(first_seen_at / mastery_state /
next_review_at 等)留到 M2.5 / M3 再加。

📘 本文件涉及的难语法：⑪ Pydantic模型 / ⑲ Literal 字面量类型 —— 详见 PYTHON_NOTES.md
"""

import re
from typing import Literal

from pydantic import BaseModel, field_validator

# 错误类型：与 PRD §7 的 type 字段一致。Literal[...] 表示只能是这几个字符串之一。📘[手册:⑲]
ErrorType = Literal["tone", "vocab", "false_friend", "grammar", "usage"]

# 平假名 + 片假名的 Unicode 区间。日语解释里几乎必然出现假名（助词 は/が/を/の…），
# 所以"有没有假名"是判断"是不是日语"的可靠信号。
_KANA = re.compile(r"[぀-ヿ]")


class ErrorRecord(BaseModel):
    type: ErrorType  # tone(声调)|vocab(词汇)|false_friend(同形異義語)|grammar(语法)|usage(用法)
    original: str  # 用户原话里错误的部分
    correction: str  # 正确说法
    explanation: str  # 为什么错（必须用日语解释，面向日本学习者）

    # ── Pydantic 校验器：把"求模型听话"变成"代码强制 + 自动重修" ──────
    # @field_validator("字段名")：校验某个字段。校验不过就 raise，
    # instructor 会把这个报错喂回给模型让它**重试**（直到合规或用尽 max_retries）。
    # 这就是结构化输出最"方便"的一招：约束写成代码，而不是靠 prompt 祈祷。📘[手册:㉒]
    @field_validator("explanation")
    @classmethod
    def _explanation_must_be_japanese(cls, v: str) -> str:
        if not _KANA.search(v):
            # 报错信息会被 instructor 转发给模型，所以写清楚"要怎么改"。
            raise ValueError("explanation は必ず日本語（かな交じり）で書いてください")
        return v


class ErrorList(BaseModel):
    errors: list[ErrorRecord]  # 一轮识别出的所有错误；没有错就是空列表
