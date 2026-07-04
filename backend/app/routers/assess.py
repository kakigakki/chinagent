"""路由：水平测评 POST /assess/turn（M5 Part C 重做：自适应诊断问答）。

前端在「onboarding 邀请」或「⚙ 设置里主动测评」时发起诊断，逐回合调用：把目前为止的
问答历史（qa）整包传来 → 后端返回下一步（下一题 or 定档）。空 qa = 开场，返回第 1 题；
done=true 时带 hsk_level + 日语理由，前端拿 hsk_level 写进 localStorage（同现有自报档位）。

无状态（同 /chat /detect）：问答历史由前端持有、随请求带来，后端不存、也不进对话历史。
LLM 调用可能失败（超时 / 抽风）——隔离成 502（同 /vocab 补词、/scripts/generate 的兜底），
不让 LLM 抽风把请求打成 500 堆栈。测评是"锦上添花"，失败前端内联提示即可。
"""

import logging

from fastapi import APIRouter, Depends, HTTPException
from fastapi import status as http_status

from app.routers.deps import get_user_id
from app.schemas.assess import AssessTurn, AssessTurnRequest
from app.services.assess import assess_turn as assess_turn_service

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/assess/turn", response_model=AssessTurn)
def assess_turn(
    req: AssessTurnRequest,
    user_id: str = Depends(get_user_id),
):
    """诊断的一个回合：看已问答历史 → 出下一题 或 收尾定档。

    LLM 抽风 / 超时 → 502（明确报错，不是 500 堆栈）。
    user_id 只用于 dep 统一（本期诊断不落库、也不按用户查历史）；问答历史全在 req.qa。
    """
    try:
        return assess_turn_service(req.qa)
    except Exception:
        logger.exception("assess turn failed (user_id=%s)", user_id)
        raise HTTPException(
            status_code=http_status.HTTP_502_BAD_GATEWAY,
            detail="レベル判定に失敗しました。しばらくしてからもう一度お試しください。",
        ) from None
