"""FastAPI 后端：把 AI 核心暴露成一个流式 HTTP 接口，给将来的 Vue3 前端用。

这一层是你学 "后端 + SSE 流式" 的地方：
- POST /chat/stream 接收对话历史，用 Server-Sent Events 逐字返回回复
- 已开启 CORS，方便本地 Vue 前端联调

📘 本文件涉及的难语法：① 导入 / ⑥ 装饰器 / ⑦ 列表推导式 / ④ 生成器yield /
   ⑪ Pydantic模型 / ③ f-string —— 详见 PYTHON_NOTES.md
"""

import json  # 标准库：Python 对象 <-> JSON 字符串互转

from fastapi import FastAPI  # Web 框架本体
from fastapi.middleware.cors import CORSMiddleware  # 处理跨域(CORS)的中间件
from fastapi.responses import (
    StreamingResponse,
)  # 「流式」响应：边生成边发，不一次性返回
from pydantic import BaseModel  # 数据校验：定义请求体的形状 📘[手册:⑪]

from .llm import stream_reply  # 从同包 llm.py 导入我们封装好的生成器 📘[手册:①]

# 创建应用实例。title 会显示在自动生成的 API 文档（/docs）里。
app = FastAPI(title="chinagent")

# 开发期允许所有来源访问（前端在 5173、后端在 8000，属于跨域，需要放行）。
# 上线前应把 allow_origins 收紧到具体的前端域名。
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # ["*"] = 允许任何来源
    allow_methods=["*"],  # 允许任何 HTTP 方法
    allow_headers=["*"],  # 允许任何请求头
)


# ── 请求体的形状（Pydantic 模型）📘[手册:⑪] ────────────────────────
# 继承 BaseModel 后，「字段名: 类型」就声明了一个会被自动校验的字段。
# 前端发来的 JSON 不符合这个形状时，FastAPI 会自动返回 422 错误。
class Message(BaseModel):
    role: str  # "user" | "assistant"（这里只标了是字符串，没细分）
    content: str


class ChatRequest(BaseModel):
    messages: list[Message]  # 「Message 的列表」——整段对话历史


# ── 路由：健康检查 ────────────────────────────────────────────────
# @app.get(...) 是装饰器：把下面的函数注册成「GET /health 的处理函数」。📘[手册:⑥]
@app.get("/health")
def health():
    return {"ok": True}  # 返回 dict，FastAPI 自动转成 JSON 响应


# ── 路由：流式对话 ────────────────────────────────────────────────
# POST /chat/stream。参数 req 标注成 ChatRequest，FastAPI 会自动把请求体 JSON
# 解析+校验成 ChatRequest 对象再传进来。📘[手册:⑥⑪]
@app.post("/chat/stream")
def chat_stream(req: ChatRequest):
    # 列表推导式：把每个 Pydantic 的 Message 对象转成普通 dict，给 stream_reply 用。📘[手册:⑦]
    # 等价于 JS 的 req.messages.map(m => ({role: m.role, content: m.content}))
    msgs = [{"role": m.role, "content": m.content} for m in req.messages]

    # 内部定义一个「生成器函数」，逐条产出 SSE 文本行。📘[手册:④]
    def event_generator():
        for text in stream_reply(msgs):  # 遍历 LLM 吐出的每一段文本
            # SSE 协议格式：每条事件是「data: <内容>」加一个空行(\n\n)。
            # json.dumps(...) 把字典转成 JSON 字符串；ensure_ascii=False 保留中文不转义。
            # f"..." 是字符串插值。📘[手册:③]
            yield f"data: {json.dumps({'text': text}, ensure_ascii=False)}\n\n"
        # 全部发完后，发一个结束标记，前端看到 [DONE] 就知道流结束了。
        yield "data: [DONE]\n\n"

    # 把生成器交给 StreamingResponse：FastAPI 会边拿边发，实现「打字机」流式效果。
    # media_type 声明这是 SSE 流。
    return StreamingResponse(event_generator(), media_type="text/event-stream")
