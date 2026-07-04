"""路由：语音输出与拼音标注（M3.5）——POST /tts + POST /pinyin。

/tts：文本 → mp3 字节（audio/mpeg）。前端拿到 blob 直接 new Audio() 播放。
      合成失败返回 502（上游服务问题）——前端 useAudio 据此走浏览器
      speechSynthesis 兜底，所以这里只需把失败**表达清楚**，不用兜底。
/pinyin：文本 → 逐字对齐的拼音 token 列表（纯本地计算，见 services/pinyin.py）。

两个端点都不碰数据库、不碰 LLM 文本链路——纯增量，对话主链路零改动。
"""

import logging

from fastapi import APIRouter, HTTPException, Response

from app.schemas.speech import PinyinRequest, PinyinResponse, TtsRequest
from app.services.pinyin import annotate
from app.services.tts import synthesize

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/tts")
def tts(req: TtsRequest) -> Response:
    """合成一句语音。返回原始 mp3 字节，而不是 JSON——所以用 fastapi.Response
    自己指定 media_type（默认的 JSONResponse 装不了二进制）。"""
    try:
        audio = synthesize(req.text)
    except Exception as exc:
        # 上游合成失败（无 key / 模型名不对 / 网络超时…）→ 502 Bad Gateway：
        # 「我们没问题，是上游服务出了问题」的标准语义。detail 保持简短，具体堆栈进日志。
        logger.exception("TTS synthesis failed")
        raise HTTPException(status_code=502, detail="TTS 合成失败") from exc
    return Response(content=audio, media_type="audio/mpeg")


@router.post("/pinyin", response_model=PinyinResponse)
def pinyin(req: PinyinRequest) -> PinyinResponse:
    """给文本逐字标注拼音（非汉字 p=null）。纯函数、无外部依赖，不需要错误兜底。"""
    return PinyinResponse(tokens=annotate(req.text))
