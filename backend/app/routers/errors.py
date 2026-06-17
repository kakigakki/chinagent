"""路由：错误识别 POST /detect（M2）。

前端在用户发完消息后调用（和 /chat/stream 的流式回复**并行**，互不阻塞），
返回结构化错误列表给前端渲染「纠错卡」。
"""

from fastapi import APIRouter

from app.schemas.chat import ChatRequest
from app.schemas.error import ErrorList
from app.services.errors import detect_errors

router = APIRouter()


@router.post("/detect", response_model=ErrorList)
def detect(req: ChatRequest):
    msgs = [{"role": m.role, "content": m.content} for m in req.messages]
    return detect_errors(msgs)  # 出错会被 services 兜底成空列表，不会 500
