"""错误识别的数据模型（M2）。

ErrorList 既是 API 返回的形状，又作为「想要的输出结构」直接交给 LLM
（见 services/errors.py 的 complete_structured 调用）——Pydantic 模型是唯一真相源。

本里程碑(M2)只到"识别 + 展示"，持久化/SRS 字段(first_seen_at / mastery_state /
next_review_at 等)留到 M2.5 / M3 再加。

📘 本文件涉及的难语法：⑪ Pydantic模型 / ⑲ Literal 字面量类型 —— 详见 PYTHON_NOTES.md
"""

from typing import Literal

from pydantic import BaseModel

# 错误类型：与 PRD §7 的 type 字段一致。Literal[...] 表示只能是这几个字符串之一。📘[手册:⑲]
ErrorType = Literal["tone", "vocab", "false_friend", "grammar", "usage"]


class ErrorRecord(BaseModel):
    type: ErrorType  # tone(声调)|vocab(词汇)|false_friend(同形異義語)|grammar(语法)|usage(用法)
    original: str  # 用户原话里错误的部分
    correction: str  # 正确说法
    explanation: str  # 为什么错（用日语解释，面向日本学习者）


class ErrorList(BaseModel):
    errors: list[ErrorRecord]  # 一轮识别出的所有错误；没有错就是空列表
