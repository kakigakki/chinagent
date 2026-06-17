"""对话相关的请求体模型（Pydantic）。

放在 schemas/ 集中维护——路由(routers/)拿它做请求校验，业务(services/)拿它当数据形状。

📘 本文件涉及的难语法：② 类型注解 / ⑩ 取默认值 / ⑪ Pydantic模型 —— 详见 PYTHON_NOTES.md
"""

from pydantic import BaseModel


class Message(BaseModel):
    role: str  # "user" | "assistant"
    content: str


class ChatRequest(BaseModel):
    messages: list[Message]  # 整段对话历史
    # 可选脚本 id：带上就进入「场景脚本模式」，不带(None)就是自由聊天 / 普通识别。📘[手册:②⑩]
    script_id: str | None = None
