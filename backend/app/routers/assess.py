"""路由：水平测评 POST /assess（M5 Part C）。

前端在「onboarding 提示」或「⚙ 主动重测」时调用，传当前对话历史 → 返回估出的 HSK 档位 +
一句面向用户的日语理由。前端拿 hsk_level 写进 localStorage（同现有自报档位），
让后续对话难度按这个档走。

无状态（同 /chat /detect）：对话历史由前端持有、随请求带来，后端不存。
LLM 调用可能失败（超时 / 抽风）——隔离成 502（同 /vocab 补词、/scripts/generate 的兜底），
不让 LLM 抽风把请求打成 500 堆栈。测评是"锦上添花"，失败前端内联提示即可。
"""

import logging

from fastapi import APIRouter, Depends, HTTPException
from fastapi import status as http_status

from app.routers.deps import get_user_id
from app.schemas.assess import AssessRequest, AssessResult
from app.services.assess import assess as assess_service

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/assess", response_model=AssessResult)
def assess(
    req: AssessRequest,
    user_id: str = Depends(get_user_id),
):
    """从当前对话估用户的 HSK 档位。LLM 抽风 / 超时 → 502（明确报错，不是 500 堆栈）。

    user_id 只用于 dep 统一（本期估档不落库、也不按用户查历史）；对话历史全在 req.messages。
    """
    try:
        return assess_service(req.messages)
    except Exception:
        logger.exception("assessing hsk level failed (user_id=%s)", user_id)
        raise HTTPException(
            status_code=http_status.HTTP_502_BAD_GATEWAY,
            detail="レベル判定に失敗しました。しばらくしてからもう一度お試しください。",
        ) from None
