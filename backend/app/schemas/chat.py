"""对话相关的请求体模型（Pydantic）。

放在 schemas/ 集中维护——路由(routers/)拿它做请求校验，业务(services/)拿它当数据形状。

📘 本文件涉及的难语法：② 类型注解 / ⑩ 取默认值 / ⑪ Pydantic模型 / ⑲ Literal —— 详见 PYTHON_NOTES.md
"""

from typing import Literal

from pydantic import BaseModel, Field


class Message(BaseModel):
    # Literal：只允许这两个角色。以前标成 str 时，恶意请求可以塞 role="system" 伪造系统
    # 提示词（prompt 注入）；改成 Literal 后 Pydantic 校验直接 422 拒绝。📘[手册:⑲]
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    # 整段对话历史。Field(min_length=1)：列表至少要有 1 条——空历史没有可回复的内容，
    # 直接在校验层拦下（422），不让它流进 LLM 调用。
    messages: list[Message] = Field(min_length=1)
    # 可选脚本 id：带上就进入「场景脚本模式」，不带(None)就是自由聊天 / 普通识别。📘[手册:②⑩]
    script_id: str | None = None
    # M3.1：场景 beat 指针（第几个节点，从 0 起）。指针由**前端持有**、随每次请求往返——
    # 后端保持无状态（和对话历史同一哲学）。None = 不用指针（自由聊天 / 兼容旧行为）。
    # Field(ge=0)：负数在校验层直接 422，不让它流进节点取值逻辑。
    beat_index: int | None = Field(default=None, ge=0)
    # M3.1：用户自报的 HSK 档位（1~6），升降档的第一个真实信号。前端存 localStorage 随请求带上；
    # None = 用户没设置（prompt 不注入，行为和以前一致）。
    hsk_level: int | None = Field(default=None, ge=1, le=6)
