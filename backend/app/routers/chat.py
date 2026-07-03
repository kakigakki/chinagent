"""路由：流式对话 POST /chat/stream。

APIRouter 是 FastAPI 把路由按模块拆分的方式：每个文件建一个 router，最后在 main.py 用
app.include_router(...) 挂上去。这样 main.py 只负责"装配"，路由按领域各自独立。

📘 本文件涉及的难语法：① 导入 / ④ 生成器yield / ⑥ 装饰器 / ⑦ 列表推导式 / ③ f-string
   / ⑬ try-except —— 详见 PYTHON_NOTES.md
"""

import json
import logging

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.llm import stream_reply
from app.routers.deps import get_user_id
from app.schemas.chat import ChatRequest
from app.services.scripts import build_script_system_prompt, get_script

# 本模块专用的 logger（名字 = 模块路径），错误会打进 uvicorn 的日志里。
logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/chat/stream")
def chat_stream(req: ChatRequest, user_id: str = Depends(get_user_id)):
    msgs = [{"role": m.role, "content": m.content} for m in req.messages]  # 📘[手册:⑦]

    # 带了 script_id 且能查到脚本 → 用「场景版」系统提示词；否则 None（= 自由聊天）。
    system = None
    if req.script_id:
        script = get_script(req.script_id)
        if script:
            system = build_script_system_prompt(script)

    def event_generator():  # 生成器：逐条产出 SSE 文本行 📘[手册:④]
        # 整个 for 循环（含第一次迭代前的 LLM 建连）都包进 try：SSE 一旦开始发送，
        # HTTP 状态码已经是 200，中途出错没法再改成 500——唯一的通知手段就是往流里
        # 发一条「错误事件」。以前没有这层，异常会让流静默断掉，前端只看到半截回复。📘[手册:⑬]
        try:
            for text in stream_reply(msgs, system, user_id):
                # SSE 格式：每条「data: <内容>」+ 空行；ensure_ascii=False 保留中文。📘[手册:③]
                yield f"data: {json.dumps({'text': text}, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"  # 结束标记：只有完整走完才发，前端以它判断「正常结束」
        except Exception as exc:
            # 完整堆栈进服务端日志（排查用）；发给前端的只有简短分类信息，不泄露内部细节。
            logger.exception("chat stream failed")
            detail = f"{type(exc).__name__}: {exc}"
            yield f"data: {json.dumps({'error': detail}, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")
