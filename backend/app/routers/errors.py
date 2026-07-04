"""路由：错误识别 POST /detect（M2）+ 读取已存错误 GET /errors（M2.5）。

/detect：前端在用户发完消息后调用（和 /chat/stream 的流式回复**并行**），返回结构化错误
列表给前端渲染「纠错卡」；M2.5 起顺手把这些错误**按 user_id 落库**；
M3-d 起还带上「到期复习清单」让识别顺带判定答没答对，并把结果写回 SRS 状态。
/errors：取出该用户存过的所有错误 + SRS 进度（弱点仪表盘的数据源）。

user_id 从请求头 X-User-Id 取（前端 localStorage 生成的 uuid）；没带就归到 'dev' 兜底。
"""

import logging
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from fastapi import status as http_status
from sqlmodel import Session

from app.db import get_session
from app.routers.deps import get_user_id
from app.schemas.chat import ChatRequest
from app.schemas.error import DetectResponse, StoredErrorOut
from app.schemas.script import Beat
from app.services import error_store
from app.services.errors import detect_errors
from app.services.scripts import get_script_for

logger = logging.getLogger(__name__)

router = APIRouter()


def _resolve_beat(
    session: Session, user_id: str, script_id: str | None, beat_index: int | None
) -> Beat | None:
    """把请求里的 (script_id, beat_index) 解析成当前节点；解析不出就 None（不判定）。

    None 的三种情况：没带场景 / 脚本 id 查不到 / 指针越界（收尾模式，没有节点可判）。
    都静默降级成「不做节点判定」——detect 的形状不变，只是 beat_completed 是 None。
    M5：解析走 get_script_for（先内置、再该用户自定义），自定义脚本也能被 /detect 判节点。
    """
    if script_id is None or beat_index is None:
        return None
    script = get_script_for(session, user_id, script_id)
    if script is None or beat_index >= len(script.beats):
        return None
    return script.beats[beat_index]


# response_model=DetectResponse：errors + beat_completed 外露；DetectOutput 里的 reviews
# 只用于服务端 SRS 回写，序列化时被 response_model 过滤掉，不发给前端。
@router.post("/detect", response_model=DetectResponse)
def detect(
    req: ChatRequest,
    session: Session = Depends(get_session),
    user_id: str = Depends(get_user_id),
):
    msgs = [{"role": m.role, "content": m.content} for m in req.messages]

    # M3-d：先捞该用户「到期该复习」的错误点当**判定清单**。必须在 detect 之前查。
    # M4.7 一期：判定清单**显式** respect_cooldown=False（不看冷却、也不记录浮现）。
    # 原因（并发）：detect 和 /chat/stream 是并行请求，chat 刚把某点标记为"刚浮现"（进冷却），
    # detect 仍要能判它这轮用对没——若这里也开冷却过滤会把刚浮现的点排除、漏判。浮现的记录
    # 统一只在 chat 做（record_surfaced），detect 只读判定、不写浮现，两边不竞态、不双计。
    now = datetime.now(UTC)
    due = error_store.due_errors(session, user_id, now, respect_cooldown=False)

    # M3.1：场景模式下再解析出「当前节点」，让这次调用顺带判定节点完没完成。
    beat = _resolve_beat(session, user_id, req.script_id, req.beat_index)

    # 带清单识别：errors=这轮犯的错，reviews=清单各点是否被正确用上，
    # beat_completed=当前节点完没完成（无场景时 None）。出错兜底成空结果，不会 500。
    result = detect_errors(msgs, user_id, checklist=due, beat=beat)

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


@router.post("/errors/{item_id}/reviewed", response_model=StoredErrorOut)
def review_error(
    item_id: int,
    session: Session = Depends(get_session),
    user_id: str = Depends(get_user_id),
):
    """手动「✓ 我会了」（M4.7 R3 逃生阀，仿 /vocab/{id}/reviewed）：用户在弱点面板自评已掌握
    → SRS 前进（间隔拉长、掌握度进一档），下次不再天天冒。

    这是给"小梅问了、用户其实会了、但没在对话里重新产出该点"这种（原本 SRS 一步不动、
    每 session 都问）情况的确定性出口。id 对不上 / 越权（不是自己的行）→ 404。
    """
    row = error_store.mark_reviewed_by_id(session, user_id, item_id, datetime.now(UTC))
    if row is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="not found")
    return StoredErrorOut.model_validate(row)
