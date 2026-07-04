"""场景脚本的数据模型（Pydantic）。

只放「形状」；脚本库数据和引擎逻辑在 services/scripts.py。内置脚本与将来的
自定义脚本（M5）共用这一个结构。

📘 本文件涉及的难语法：② 类型注解 / ⑩ 取默认值 / ⑪ Pydantic模型 —— 详见 PYTHON_NOTES.md
"""

from pydantic import BaseModel


# 一个「对话节点」。脚本不写逐字稿，只写「这一步要干什么」，具体台词由 LLM 现场生成。
class Beat(BaseModel):
    intent: str  # 这一步要把对话推进到什么程度
    ai_prompt: str  # AI 这一步大致要说/问什么（方向，不是台词）
    expect: str  # 期待用户产出什么


class Script(BaseModel):
    id: str  # 唯一标识，如 "d1"
    title: str
    category: str  # business | daily | travel | social | interest | custom
    hsk_level: int  # HSK 等级 1~6，前端「按等级分组」用（M5 新增）📘[手册:②]
    level_range: str  # 展示用难度基准，如 "HSK 3"（hsk_level 的字符串门面）
    goal: str  # 用户要完成的沟通任务（一句话）
    roles: str  # AI 扮演谁 / 用户扮演谁
    target_points: list[str]  # 本场景要重点练/埋的语法·词汇·同形異義語
    interference_notes: str  # 对日本学习者的母语干扰提醒
    beats: list[Beat]  # 对话节点列表（按顺序推进）
    branches: str  # 自适应分支说明
    success: str  # 完成标志
    adapt_rules: str | None = None  # 留空就用引擎里的通用规则 📘[手册:②⑩]
