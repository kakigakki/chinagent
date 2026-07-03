"""路由：错误识别 POST /detect（M2）+ 读取已存错误 GET /errors（M2.5）。

/detect：前端在用户发完消息后调用（和 /chat/stream 的流式回复**并行**），返回结构化错误
列表给前端渲染「纠错卡」；M2.5 起顺手把这些错误**按 user_id 落库**；
M3-d 起还带上「到期复习清单」让识别顺带判定答没答对，并把结果写回 SRS 状态。
/errors：取出该用户存过的所有错误 + SRS 进度（弱点仪表盘的数据源）。

user_id 从请求头 X-User-Id 取（前端 localStorage 生成的 uuid）；没带就归到 'dev' 兜底。
"""

import logging
from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.db import get_session
from app.routers.deps import get_user_id
from app.schemas.chat import ChatRequest
from app.schemas.error import ErrorList, StoredErrorOut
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

    # M3-d：先捞该用户「到期该复习」的错误点当**判定清单**。必须在 detect 之前查——
    # 和 /chat/stream 注入用的是同一个查询函数，保证"考的"和"判的"是同一批点。
    now = datetime.now(UTC)
    due = error_store.due_errors(session, user_id, now)

    # 带清单识别：errors=这轮犯的错，reviews=清单各点是否被正确用上。出错兜底成空结果，不会 500。
    result = detect_errors(msgs, user_id, checklist=due)

    # 落库 + SRS 回写同属「顺手存档」，单独 try/except——识别结果本身已经在手，
    # 数据库出问题（锁死/磁盘满…）不该殃及识别结果、让整个请求 500。失败只记日志。📘[手册:⑬]
    try:
        error_store.save_errors(session, user_id, result.errors)

        # 判定 → SRS 升级：把 "used_correctly" 的清单序号换算回 dedup_key。
        # item 从 1 起编号；越界（模型幻觉出清单外的序号）直接忽略，别炸。
        correct_keys = [
            due[r.item - 1].dedup_key
            for r in result.reviews
            if r.outcome == "used_correctly" and 1 <= r.item <= len(due)
        ]
        # 矛盾防御：同一轮"既判定答对、又识别出同一个点的错误"→ 以错误识别为准（不升级）。
        # 识别列表是更强的证据（有 original 片段），且上面 save_errors 已把它按复犯降级了。
        wrong_keys = {error_store.dedup_key(e) for e in result.errors}
        error_store.mark_reviewed(
            session, user_id, [k for k in correct_keys if k not in wrong_keys], now
        )
    except Exception:
        # logger.exception 会连堆栈一起打出来，便于事后排查；请求照常返回。
        logger.exception("saving detected errors failed (user_id=%s)", user_id)

    return result


@router.get("/errors", response_model=list[StoredErrorOut])
def my_errors(
    session: Session = Depends(get_session),
    user_id: str = Depends(get_user_id),
):
    rows = error_store.list_errors(session, user_id)
    # M3-e：弱点仪表盘要看 SRS 进度，响应从"纯错误内容"扩成带 occurrence_count / 掌握度 /
    # 下次复习时间的完整形状。model_validate(行) 直接按属性映射成 DTO。📘[手册:㉝]
    return [StoredErrorOut.model_validate(r) for r in rows]
