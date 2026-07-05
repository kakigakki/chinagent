"""路由：生词本（M4.5）。

- GET  /vocab           → 列出该用户的所有生词（弱点面板的"生词本"版）。
- POST /vocab {word}    → 补拼音(pypinyin)+日语释义(LLM) → 落库 → 返回这条生词。
- DELETE /vocab/{id}    → 删掉一个生词（带 user_id 越权校验）。
- POST /vocab/suggest {count, hsk_level?} → 小梅推荐 N 个候选，**只返回不落库**（用户勾选才加）。

user_id 从请求头 X-User-Id 取（同 chat / errors 路由），没带就归 'dev'。
补词的 LLM 调用失败要隔离（同 /detect 的 try/except 惯例）：不能让 LLM 抽风把加词请求打成 500。
"""

import logging
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from fastapi import status as http_status
from sqlmodel import Session

from app.db import get_session
from app.routers.deps import get_user_id
from app.schemas.vocab import (
    AddVocabRequest,
    SuggestRequest,
    SuggestResponse,
    VocabCheckRequest,
    VocabCheckResult,
    VocabOut,
)
from app.services import vocab, vocab_store
from app.services.vocab_judge import judge_vocab_usage

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/vocab", response_model=list[VocabOut])
def my_vocab(
    session: Session = Depends(get_session),
    user_id: str = Depends(get_user_id),
):
    """列出该用户的生词（最近加的在前）。前端按 mastery_state 分组展示。"""
    rows = vocab_store.list_vocab(session, user_id)
    # model_validate(行) 按同名属性映射成 DTO（from_attributes）；id 一并带出供删词用。📘[手册:㉝]
    return [VocabOut.model_validate(r) for r in rows]


@router.post("/vocab", response_model=VocabOut)
def add_vocab(
    req: AddVocabRequest,
    session: Session = Depends(get_session),
    user_id: str = Depends(get_user_id),
):
    """加词：拼音 + 日语释义 → 落库 → 返回这条生词。

    两条路（M4.6）：
    - 对话点词（source=clicked）：/define 已经算过 pinyin + meaning_ja，随请求带进来 →
      **直接用，跳过 fill_word 的 LLM 调用**（省一次 LLM、也和查义弹层显示的释义一致）。
    - 手动加词（缺 pinyin/meaning_ja）：拼音本地算，释义走一次 LLM（fill_word）。
      这次 LLM 可能失败（超时/抽风）——单独 try/except，失败给 502 明确报错（而非 500 堆栈）。
    """
    word = req.word.strip()
    # 两者都给（点词来源）→ 直接用，一次 LLM 都不走；否则回退到"本地拼音 + LLM 补释义"。
    if req.pinyin and req.meaning_ja:
        pinyin = req.pinyin
        meaning_ja = req.meaning_ja
    else:
        pinyin = vocab.word_pinyin(word)  # 零 LLM，稳
        try:
            fill = vocab.fill_word(word)  # 一次 LLM 调用补日语释义
        except Exception:
            logger.exception("filling vocab meaning failed (word=%s)", word)
            raise HTTPException(
                status_code=http_status.HTTP_502_BAD_GATEWAY,
                detail="意味の取得に失敗しました。しばらくしてからもう一度お試しください。",
            ) from None
        meaning_ja = fill.meaning_ja
    # UPSERT：同词已存在则原样返回（不覆盖进度），否则用 srs.initial_state 定初始 SRS 后插入。
    item = vocab_store.add_vocab(session, user_id, word, pinyin, meaning_ja, source=req.source)
    return VocabOut.model_validate(item)


@router.delete("/vocab/{item_id}", status_code=http_status.HTTP_204_NO_CONTENT)
def delete_vocab(
    item_id: int,
    session: Session = Depends(get_session),
    user_id: str = Depends(get_user_id),
):
    """删掉一个生词。带 user_id 校验：删别人的词会当"不存在" → 404。删成功返回 204（无内容）。"""
    ok = vocab_store.delete_vocab(session, user_id, item_id)
    if not ok:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="not found")
    # 204：FastAPI 对该状态码不返回 body。


@router.post("/vocab/{item_id}/reviewed", response_model=VocabOut)
def review_vocab(
    item_id: int,
    session: Session = Depends(get_session),
    user_id: str = Depends(get_user_id),
):
    """手动「记住了」（M4.5 B 兜底）：用户自评掌握 → SRS 前进（间隔拉长、掌握度进一档）。

    生词的自然复现判定留到 M5；在那之前，这个按钮是生词 SRS 唯一的推进入口——
    不然到期生词会永远停在"待复习"、被反复回灌。id 对不上/越权 → 404。
    """
    row = vocab_store.mark_reviewed_by_id(session, user_id, item_id, datetime.now(UTC))
    if row is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="not found")
    return VocabOut.model_validate(row)


@router.post("/vocab/suggest", response_model=SuggestResponse)
def suggest_vocab(
    req: SuggestRequest,
    session: Session = Depends(get_session),
    user_id: str = Depends(get_user_id),
):
    """小梅推荐 N 个候选词。**只返回候选给前端确认，绝不落库**——用户勾选后前端再走 POST /vocab。

    结合已有生词避免重复推荐（从库里取当前用户的词表喂给 prompt）。
    推荐失败在 service 层已兜底成空列表，这里不会 500。
    """
    existing = [r.word for r in vocab_store.list_vocab(session, user_id)]
    candidates = vocab.suggest_words(req.count, req.hsk_level, existing)
    return SuggestResponse(candidates=candidates)


# 生词自动判定候选上限：把 prompt 长度和成本兜住（一般用户在学的词远少于此）。
_VOCAB_CHECK_CAP = 30
# 只judge**最新一轮**：用户最新发言 + 前一条小梅的话（作上下文）。
# 两个目的：① 每轮 token 恒定、不随对话变长而涨（成本可控）；
# ② 不重复判定过去轮次——否则整段历史每轮重发，早先用对的词会被反复 mark_reviewed、
#    一次正确使用被计成很多次、SRS 火箭式冲到 mastered。只看最新一轮 = 一次用对只计一次。
_VOCAB_CHECK_RECENT = 2


@router.post("/vocab/check", response_model=VocabCheckResult)
def check_vocab(
    req: VocabCheckRequest,
    session: Session = Depends(get_session),
    user_id: str = Depends(get_user_id),
):
    """生词自动判定（M4.7 二期 A）：自由聊天每轮用户发言后前端并排调一次。

    候选 = 该用户**未掌握**（mastery_state ≠ mastered）的生词；判官判「用户**最新一轮**里自然且
    正确用上了哪些」→ 命中的词 mark_reviewed 推进 SRS。无候选则不调 LLM 直接返回空。

    **只送最新一轮**给判官（见 _VOCAB_CHECK_RECENT）：既控成本、又杜绝"过去用对的词被反复计数"。

    **判定绝不打断对话**：候选查询 / 判官 / 写回任一步抽风都 catch 成空返回（记 warning、不 500）——
    同 /scripts/{id}/progress 的兜底口径。**完全独立于 detect**（另起判官）。
    """
    try:
        candidates = [
            r.word
            for r in vocab_store.list_vocab(session, user_id)
            if r.mastery_state != "mastered"
        ][:_VOCAB_CHECK_CAP]
        if not candidates:
            return VocabCheckResult(reviewed=[])  # 没在学的词 → 不调 LLM
        # 只取最新一轮（最后 N 条），不喂全历史——控成本 + 防重复标记。
        recent = req.messages[-_VOCAB_CHECK_RECENT:]
        matched = judge_vocab_usage(recent, candidates)
        if matched:
            vocab_store.mark_reviewed(session, user_id, matched, datetime.now(UTC))
        return VocabCheckResult(reviewed=matched)
    except Exception:
        logger.warning("vocab auto-judge failed (user_id=%s)", user_id, exc_info=True)
        return VocabCheckResult(reviewed=[])  # 判定是锦上添花，失败静默、不打断对话
