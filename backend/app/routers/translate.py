"""路由：翻译辅助·理解侧（M4.6）。

- POST /segment {text}          → 分词 + 每词拼音（纯本地 jieba+pypinyin，不会失败）。
- POST /define {word, context}  → 该词在这句里的语境日语义 + 拼音（一次 LLM）。
- POST /translate {text}        → 整句日语翻译（一次 LLM）。

/define、/translate 走一次 LLM，可能失败（超时/抽风）——单独 try/except，失败给 502
明确报错（同 /vocab 惯例），前端可提示"稍后再试"或退回原文。/segment 是纯本地计算，
不 try/except（真出错说明代码有 bug，该暴露）。

**设计铁律（PRD）**：这些端点只服务 UI 展示层，产出绝不进 /chat 的对话上下文——本路由
和对话历史、detect 完全隔离。
"""

import logging

from fastapi import APIRouter, HTTPException
from fastapi import status as http_status

from app.schemas.translate import (
    DefineRequest,
    SegmentRequest,
    SegmentResponse,
    TranslateRequest,
    TranslateResponse,
    WordDef,
)
from app.services import translate

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/segment", response_model=SegmentResponse)
def segment(req: SegmentRequest):
    """把小梅的一条消息切成「可点的词」+ 每词拼音。纯本地（jieba+pypinyin），无 LLM、不失败。"""
    tokens = translate.segment(req.text)
    return SegmentResponse(tokens=tokens)


@router.post("/define", response_model=WordDef)
def define(req: DefineRequest):
    """点词查义：拼音（零 LLM）+ 该词在 context 这句里的语境日语义（一次 LLM）。

    LLM 失败 → 502（不是 500 堆栈），同 /vocab 惯例。拼音是纯本地，不因此失败。
    """
    try:
        return translate.define_word(req.word.strip(), req.context)
    except Exception:
        logger.exception("defining word failed (word=%s)", req.word)
        raise HTTPException(
            status_code=http_status.HTTP_502_BAD_GATEWAY,
            detail="意味の取得に失敗しました。しばらくしてからもう一度お試しください。",
        ) from None


@router.post("/translate", response_model=TranslateResponse)
def translate_sentence(req: TranslateRequest):
    """整句翻译：把小梅的一句中文翻成日语全文（一次 LLM）。失败 → 502（同 /vocab 惯例）。"""
    try:
        return TranslateResponse(translation=translate.translate_sentence(req.text))
    except Exception:
        logger.exception("translating sentence failed")
        raise HTTPException(
            status_code=http_status.HTTP_502_BAD_GATEWAY,
            detail="翻訳に失敗しました。しばらくしてからもう一度お試しください。",
        ) from None
