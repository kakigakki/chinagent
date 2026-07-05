"""路由：翻卡复习模式（M4.7 二期 B）。

- GET  /review/summary → 到期待复习数（错误 + 生词），供入口徽章。
- POST /review/start {size} → 发一叠复习卡（捞到期 → 批量出题 → 组卡）。
- POST /review/grade {kind,ref,question,answer} → 判分（对则推进 SRS）。

user_id 从请求头 X-User-Id 取（同 chat / vocab 路由），没带就 'dev'。

失败隔离（同 /vocab 的 try/except 惯例）：
- summary 出错 → 全 0（不 500，徽章隐藏，绝不因数个数把入口打崩）。
- start / grade 出错（多半是 LLM 抽风）→ 502 + 日语 detail，前端可重试 / 退出（而非 500 堆栈）。

**完全独立于 detect / beat / 目标判官 / 生词判官**：另起的 service（services/review.py），
那些一字不动。
"""

import logging
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from fastapi import status as http_status
from sqlmodel import Session

from app.db import get_session
from app.routers.deps import get_user_id
from app.schemas.review import (
    GradeRequest,
    GradeResult,
    ReviewDeck,
    ReviewStartRequest,
    ReviewSummary,
)
from app.services import review

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/review/summary", response_model=ReviewSummary)
def review_summary(
    session: Session = Depends(get_session),
    user_id: str = Depends(get_user_id),
):
    """到期待复习数（错误 + 生词），供入口徽章。出错静默兜底成全 0（徽章隐，不 500）。"""
    try:
        return review.summary(session, user_id, datetime.now(UTC))
    except Exception:
        logger.warning("review summary failed (user_id=%s)", user_id, exc_info=True)
        # 徽章是锦上添花：数不出来就当"没有到期"，绝不因它把入口打崩。
        return ReviewSummary(due_errors=0, due_vocab=0, total=0)


@router.post("/review/start", response_model=ReviewDeck)
def review_start(
    req: ReviewStartRequest,
    session: Session = Depends(get_session),
    user_id: str = Depends(get_user_id),
):
    """发一叠复习卡（捞到期 → 批量出题 → 记浮现 → 组卡）。出题失败 → 502（前端可重试/退出）。"""
    try:
        cards = review.build_deck(session, user_id, req.size, datetime.now(UTC))
    except Exception:
        logger.exception("building review deck failed (user_id=%s)", user_id)
        raise HTTPException(
            status_code=http_status.HTTP_502_BAD_GATEWAY,
            detail="復習問題の生成に失敗しました。しばらくしてからもう一度お試しください。",
        ) from None
    return ReviewDeck(cards=cards)


@router.post("/review/grade", response_model=GradeResult)
def review_grade(
    req: GradeRequest,
    session: Session = Depends(get_session),
    user_id: str = Depends(get_user_id),
):
    """判分：判对错 + 一句日语反馈（对则推进 SRS）。判分失败 → 502（前端可重试）。"""
    try:
        return review.grade(session, user_id, req, datetime.now(UTC))
    except Exception:
        logger.exception("grading review answer failed (user_id=%s)", user_id)
        raise HTTPException(
            status_code=http_status.HTTP_502_BAD_GATEWAY,
            detail="採点に失敗しました。しばらくしてからもう一度お試しください。",
        ) from None
