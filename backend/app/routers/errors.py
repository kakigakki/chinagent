"""路由：错误识别 POST /detect（M2）+ 读取已存错误 GET /errors（M2.5）。

/detect：前端在用户发完消息后调用（和 /chat/stream 的流式回复**并行**），返回结构化错误
列表给前端渲染「纠错卡」；M2.5 起顺手把这些错误**按 user_id 落库**。
/errors：取出该用户存过的所有错误（错题本 / 将来 M3 弱点仪表盘的数据源）。

user_id 从请求头 X-User-Id 取（前端 localStorage 生成的 uuid）；没带就归到 'dev' 兜底。
"""

import logging

from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.db import get_session
from app.routers.deps import get_user_id
from app.schemas.chat import ChatRequest
from app.schemas.error import ErrorList, ErrorRecord
from app.services import error_store
from app.services.errors import detect_errors

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/detect", response_model=ErrorList)
def detect(
    req: ChatRequest,
    session: Session = Depends(get_session),
    user_id: str = Depends(get_user_id),
):
    msgs = [{"role": m.role, "content": m.content} for m in req.messages]
    result = detect_errors(msgs, user_id)  # 出错会被 services 兜底成空列表，不会 500

    # M2.5：按用户落库。单独 try/except——落库只是「顺手存档」，识别结果本身已经在手，
    # 数据库出问题（锁死/磁盘满…）不该殃及识别结果、让整个请求 500。失败只记日志。📘[手册:⑬]
    try:
        error_store.save_errors(session, user_id, result.errors)
    except Exception:
        # logger.exception 会连堆栈一起打出来，便于事后排查；请求照常返回。
        logger.exception("saving detected errors failed (user_id=%s)", user_id)

    return result


@router.get("/errors", response_model=ErrorList)
def my_errors(
    session: Session = Depends(get_session),
    user_id: str = Depends(get_user_id),
):
    rows = error_store.list_errors(session, user_id)
    # 表行映射回 API 形状（复用 ErrorList）。存进去的 explanation 早已是日语，能过校验。
    return ErrorList(
        errors=[
            ErrorRecord(
                type=r.type,  # pyright: ignore[reportArgumentType]  库里是 str，运行期就是那几个字面量
                original=r.original,
                correction=r.correction,
                explanation=r.explanation,
            )
            for r in rows
        ]
    )
