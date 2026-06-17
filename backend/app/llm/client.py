"""LLM 调用封装（支持 OpenAI / Anthropic 一键切换）。

这一层是你学 "LLM integration + streaming + 多供应商抽象" 的地方：
- 业务代码只调用 stream_reply() / complete_structured()，完全不关心底层用的是哪家。
- 供应商、模型、API Key 都来自 app.core.config.settings（集中配置）。
- streaming 封装成「逐段 yield 文本」；结构化输出用 instructor，传 Pydantic 模型即可。

📘 本文件涉及的难语法：① 导入 / ② 类型注解 / ④ 生成器yield / ⑤ with /
   ⑧ 解包* / ⑨ global+惰性初始化 / ⑩ 取默认值 / ⑳ TypeVar泛型 —— 详见 PYTHON_NOTES.md
"""

from typing import Any, TypeVar

from pydantic import BaseModel

from app.core.config import settings
from app.prompts import TUTOR_SYSTEM_PROMPT

# 裸客户端（streaming 用）和 instructor 客户端（结构化用）都惰性初始化、分供应商各存一份。
# 两家类型不同、调用方式也不同，分开存各自类型明确、互不干扰。📘[手册:⑨]
_openai_client = None
_anthropic_client = None
_instructor_openai = None
_instructor_anthropic = None


# ── OpenAI 流式实现 ───────────────────────────────────────────────
def _stream_openai(messages: list[dict], system: str):
    """OpenAI 流式：system 提示放进 messages 数组（role=system）。"""
    global _openai_client
    from openai import OpenAI

    if _openai_client is None:
        _openai_client = OpenAI(api_key=settings.openai_api_key)

    # 把系统提示词放到消息列表最前面。*messages 是「解包」。📘[手册:⑧]
    full_messages = [{"role": "system", "content": system}, *messages]
    stream = _openai_client.chat.completions.create(
        model=settings.model,
        messages=full_messages,
        # 新一代 OpenAI 模型用 max_completion_tokens（旧的 max_tokens 已弃用）。
        max_completion_tokens=2048,
        stream=True,
    )
    for chunk in stream:
        delta = chunk.choices[0].delta.content  # 可能是 None
        if delta:
            yield delta  # 吐一段、暂停，等外部要下一段 📘[手册:④]


# ── Anthropic 流式实现 ────────────────────────────────────────────
def _stream_anthropic(messages: list[dict], system: str):
    """Anthropic 流式：system 是单独的参数（不在 messages 里）。"""
    global _anthropic_client
    from anthropic import Anthropic

    if _anthropic_client is None:
        _anthropic_client = Anthropic(api_key=settings.anthropic_api_key)

    # Anthropic 的流式必须用 with：缩进块结束时自动关闭连接。📘[手册:⑤]
    with _anthropic_client.messages.stream(
        model=settings.model,
        max_tokens=1024,
        system=system,
        # 我们传普通 list[dict]，SDK 标注要求更严格的 TypedDict；运行时没问题。📘[手册:⑱]
        messages=messages,  # pyright: ignore[reportArgumentType]
    ) as stream:
        yield from stream.text_stream  # SDK 已把文本增量拆好；yield from 原样转发 📘[手册:④]


def stream_reply(messages: list[dict], system: str | None = None):
    """把对话历史发给 LLM，逐段 yield 回复文本（生成器）。供应商由配置决定。

    system 不传就用默认导师人格；M1 场景会传入「场景版系统提示词」。
    """
    system = system or TUTOR_SYSTEM_PROMPT  # `a or b`：None 时退回默认 📘[手册:⑩]
    if settings.provider == "anthropic":
        yield from _stream_anthropic(messages, system)
    else:
        yield from _stream_openai(messages, system)


# ════════════════════════════════════════════════════════════════════
# 结构化输出（M2）：让 LLM 直接返回一个 Pydantic 模型实例，而不是自由文本。
# 用 instructor 统一两家：传 response_model（Pydantic 类），它负责生成 schema、
# 解析、Pydantic 校验、失败自动重试。模型就是唯一真相源，不用手写 JSON schema。
# ════════════════════════════════════════════════════════════════════


def _get_instructor_client():
    """按供应商返回一个 instructor 包装过的客户端（第一次用时才创建）。"""
    global _instructor_openai, _instructor_anthropic
    import instructor

    if settings.provider == "anthropic":
        if _instructor_anthropic is None:
            from anthropic import Anthropic

            _instructor_anthropic = instructor.from_anthropic(
                Anthropic(api_key=settings.anthropic_api_key)
            )
        return _instructor_anthropic
    if _instructor_openai is None:
        from openai import OpenAI

        _instructor_openai = instructor.from_openai(OpenAI(api_key=settings.openai_api_key))
    return _instructor_openai


# TypeVar：让返回类型「跟着传入的模型类走」——传 ErrorList 进去就知道返回 ErrorList。📘[手册:⑳]
_TModel = TypeVar("_TModel", bound=BaseModel)


def complete_structured(
    messages: list[dict],
    system: str,
    response_model: type[_TModel],
    max_retries: int = 2,
) -> _TModel:
    """非流式：让 LLM 返回一个 response_model（Pydantic 类）的实例。供应商无关。"""
    client = _get_instructor_client()
    full_messages = [{"role": "system", "content": system}, *messages]
    # 限制输出长度的参数名两家不同：Anthropic 用 max_tokens；新一代 OpenAI 用
    # max_completion_tokens。标成 dict[str, Any] 是为了下面 **展开时不被 pyright 误判。📘[手册:⑱]
    token_limit: dict[str, Any] = (
        {"max_tokens": 2048}
        if settings.provider == "anthropic"
        else {"max_completion_tokens": 2048}
    )
    return client.chat.completions.create(
        model=settings.detect_model,
        messages=full_messages,
        response_model=response_model,
        max_retries=max_retries,
        **token_limit,
    )
