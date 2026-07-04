"""TTS 语音合成服务（M3.5）：文本 → mp3 字节。

和 llm/client.py 同一套抽象思路：业务代码只调 synthesize()，供应商由配置
（settings.tts_provider）决定。M3.5 立的钩子在 07-04 兑现：
- openai：官方 SDK 的 audio.speech（默认，音色 nova=女声）
- azure：Speech REST API + SSML（中文音色公认最强，默认晓晓=年轻女声）
再接别家（ElevenLabs…）时加一个 _synthesize_xxx 分支即可，调用方零改动。

成本对策（PRD §7：音频比文本贵）：进程内 LRU 缓存——同一句话只真合成一次，
第二次直接回缓存字节。小梅的纠错"正确说法"、常用短句命中率会很高。

刻意**不走 Langfuse**：tracing 那层是给 LLM 调用记 token/成本的，TTS 不是 LLM 调用。

📘 本文件涉及的难语法：② 类型注解 / ⑨ global+惰性初始化 / ㊲ lru_cache —— 详见 PYTHON_NOTES.md
"""

import functools
import re

from app.core.config import settings

# 朗读前剥掉"非语音字符"（07-04）：emoji 会被 TTS 念出来（"笑脸绘文字"之类），很出戏。
# 前端已剥一层，这里是防御性的第二道（CLI 等其它调用方也受益），并让缓存键归一
# （「你好😄」「你好✨」→ 同一条缓存）。Python 标准库 re 不支持 \p{...} Unicode 属性，
# 所以用显式区段：emoji 本体 + 杂项/装饰符号 + 星星箭头 + 国旗对 + 变体选择符 + 零宽连接符。
_NON_SPEECH = re.compile(
    "["
    "\U0001f000-\U0001faff"  # 麻将牌 ~ 扩展象形补充（绝大多数 emoji 本体）
    "\u2600-\u27bf"  # 杂项符号 + 装饰符号（☀ ✨ ❤ ♪ 等）
    "\u2b00-\u2bff"  # ⭐ ⬆ 等
    "\U0001f1e6-\U0001f1ff"  # 区域指示符（国旗是它成对组成的）
    "\ufe00-\ufe0f"  # 变体选择符（把普通字符 emoji 化的后缀，不可见）
    "\u200d"  # 零宽连接符（组合 emoji 的胶水，不可见——所以必须写转义，别用字面字符）
    "]+"
)


def _strip_non_speech(text: str) -> str:
    """去掉 emoji 等不该被念出来的字符，收拢剥离后残留的连续空格。"""
    return re.sub(r" {2,}", " ", _NON_SPEECH.sub("", text)).strip()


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


def _synthesize_azure(text: str) -> bytes:
    """Azure Speech 语音合成：REST 一发入魂，不引入 SDK（httpx 本来就是 openai 的依赖）。

    协议：POST https://{region}.tts.speech.microsoft.com/cognitiveservices/v1
    - 鉴权走请求头 Ocp-Apim-Subscription-Key（订阅 key 直连，不用先换 token）。
    - 请求体是 SSML（一种描述"怎么读"的 XML）：<voice name=音色>要读的话</voice>。
      文本要做 XML 转义（`<` `&` 之类会破坏 SSML 结构）——用标准库 saxutils.escape。
    - X-Microsoft-OutputFormat 指定输出 mp3（和 openai 路径保持同一格式，前端无感）。
    """
    from xml.sax.saxutils import escape

    import httpx

    if not (settings.azure_speech_key and settings.azure_speech_region):
        raise RuntimeError("Azure TTS 未配置：需要 AZURE_SPEECH_KEY + AZURE_SPEECH_REGION（.env）")

    ssml = (
        f"<speak version='1.0' xml:lang='zh-CN'>"
        f"<voice name='{settings.tts_voice}'>{escape(text)}</voice></speak>"
    )
    response = httpx.post(
        f"https://{settings.azure_speech_region}.tts.speech.microsoft.com/cognitiveservices/v1",
        content=ssml.encode("utf-8"),
        headers={
            "Ocp-Apim-Subscription-Key": settings.azure_speech_key,
            "Content-Type": "application/ssml+xml",
            "X-Microsoft-OutputFormat": "audio-24khz-48kbitrate-mono-mp3",
            "User-Agent": "chinagent",  # Azure 要求带 UA，缺了部分层级会 400
        },
        timeout=_TIMEOUT_SECONDS,
    )
    response.raise_for_status()  # 非 2xx 抛异常 → 路由层转 502 → 前端走浏览器兜底
    return response.content


# lru_cache：把「text → mp3 字节」的结果缓存在进程内，同参调用直接回缓存。📘[手册:㊲]
# - maxsize=256：最多缓 256 句，满了淘汰最久没用的（LRU），内存可控（256 句 ≈ 几十 MB 顶天）。
# - 参数只有 text（str 可哈希 ✓），返回 bytes（不可变，缓存安全 ✓）。
# - 合成抛异常时 lru_cache **不缓存异常**——失败不会毒化缓存，下次重试照常真调。
# - provider 是启动时定死的配置，不进缓存键（运行中不会变）。
@functools.lru_cache(maxsize=256)
def _synthesize_cached(text: str) -> bytes:
    # 按 provider 分发；未知值落到 openai（配置层已有默认）。
    if settings.tts_provider.lower() == "azure":
        return _synthesize_azure(text)
    return _synthesize_openai(text)


def synthesize(text: str) -> bytes:
    """把一句文本合成为 mp3 字节。业务代码的唯一入口，不感知供应商与缓存。

    先剥非语音字符再进缓存——剥离后的文本才是缓存键（emoji 不同的同一句话共用缓存）。
    剥完空了（纯表情输入）直接报错：让路由转 502，别白花一次合成调用。
    """
    clean = _strip_non_speech(text)
    if not clean:
        raise ValueError("剥离表情符号后没有可朗读的文本")
    return _synthesize_cached(clean)
