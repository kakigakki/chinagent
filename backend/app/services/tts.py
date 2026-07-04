"""TTS 语音合成服务（M3.5）：文本 → mp3 字节。

和 llm/client.py 同一套抽象思路：业务代码只调 synthesize()，供应商由配置
（settings.tts_provider）决定，现在只有 OpenAI 一家——但分发结构先立好，
将来接别家（Azure / ElevenLabs…）时加一个 _synthesize_xxx 分支即可，调用方零改动。

成本对策（PRD §7：音频比文本贵）：进程内 LRU 缓存——同一句话只真合成一次，
第二次直接回缓存字节。小梅的纠错"正确说法"、常用短句命中率会很高。

刻意**不走 Langfuse**：tracing 那层是给 LLM 调用记 token/成本的，TTS 不是 LLM 调用。

📘 本文件涉及的难语法：② 类型注解 / ⑨ global+惰性初始化 / ㊲ lru_cache —— 详见 PYTHON_NOTES.md
"""

import functools

from app.core.config import settings

# 请求超时（秒），同 llm/client.py 的惯例：SDK 默认超时太长，网络卡住会占着连接干等。
_TIMEOUT_SECONDS = 60.0

# OpenAI 客户端惰性初始化：没配 key 也能 import 本模块，错误延后到真正调用时。📘[手册:⑨]
_openai_client = None


def _get_openai_client():
    global _openai_client
    from openai import OpenAI

    if _openai_client is None:
        _openai_client = OpenAI(api_key=settings.openai_api_key, timeout=_TIMEOUT_SECONDS)
    return _openai_client


def _synthesize_openai(text: str) -> bytes:
    """OpenAI 语音合成：audio.speech.create → 二进制响应，.content 就是 mp3 字节。

    （默认输出格式就是 mp3，不用显式传 response_format。）
    """
    response = _get_openai_client().audio.speech.create(
        model=settings.tts_model,
        voice=settings.tts_voice,
        input=text,
    )
    return response.content


# lru_cache：把「text → mp3 字节」的结果缓存在进程内，同参调用直接回缓存。📘[手册:㊲]
# - maxsize=256：最多缓 256 句，满了淘汰最久没用的（LRU），内存可控（256 句 ≈ 几十 MB 顶天）。
# - 参数只有 text（str 可哈希 ✓），返回 bytes（不可变，缓存安全 ✓）。
# - 合成抛异常时 lru_cache **不缓存异常**——失败不会毒化缓存，下次重试照常真调。
@functools.lru_cache(maxsize=256)
def _synthesize_cached(text: str) -> bytes:
    # 按 provider 分发（现在只有 openai；未知值也落到 openai，配置层已有默认）。
    return _synthesize_openai(text)


def synthesize(text: str) -> bytes:
    """把一句文本合成为 mp3 字节。业务代码的唯一入口，不感知供应商与缓存。"""
    return _synthesize_cached(text)
