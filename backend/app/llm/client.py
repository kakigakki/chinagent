"""LLM 调用封装（支持 OpenAI / Anthropic 一键切换）。

这一层是你学 "LLM integration + streaming + 多供应商抽象" 的地方：
- 业务代码只调用 stream_reply() / complete_structured()，完全不关心底层用的是哪家。
- 供应商、模型、API Key 都来自 app.core.config.settings（集中配置）。
- streaming 封装成「逐段 yield 文本」；结构化输出用 instructor，传 Pydantic 模型即可。

可观测性（Langfuse）按官方建议「能集成就别手写」分两条路：
- **OpenAI（默认）走官方 drop-in**：把客户端换成 `langfuse.openai.OpenAI`，调用自动记成
  generation（model / token / 流式用量全自动）。tracing 关掉时退回裸 `openai.OpenAI`。
- **Anthropic 没有干净的 drop-in**：用 tracing.observe_generation() 手写一层包起来。

📘 本文件涉及的难语法：① 导入 / ② 类型注解 / ④ 生成器yield / ⑤ with /
   ⑧ 解包* / ⑨ global+惰性初始化 / ⑩ 取默认值 / ⑳ TypeVar泛型 / ㉓ contextmanager
   —— 详见 PYTHON_NOTES.md
"""

from typing import Any, TypeVar

from pydantic import BaseModel

from app.core.config import settings
from app.llm.tracing import enabled as tracing_on
from app.llm.tracing import observe_generation, usage_from_completion
from app.prompts import TUTOR_SYSTEM_PROMPT

# 所有 LLM 客户端统一的请求超时（秒）。SDK 默认超时很长（OpenAI 10 分钟），网络卡住时
# 一个请求会占着连接干等——统一收紧到 60 秒，超时 SDK 会抛异常，由上层转成明确的错误响应。
_TIMEOUT_SECONDS = 60.0

# 采样与长度参数（M2.9 调优）。以前完全没设 temperature（走 SDK 默认 1.0），对角色扮演
# 来说太"放飞"；两家的流式 max_tokens 还一边 2048 一边 1024——现在都收拢成常量，一处改两家生效。
_CHAT_TEMPERATURE = 0.75  # 对话：要自然有变化，但别胡接话
_STRUCTURED_TEMPERATURE = 0.1  # 结构化识别：要稳定可复现，越冷越好
_MAX_STREAM_TOKENS = 1024  # 对话回复的长度上限（prompt 要求短回复，1024 绰绰有余）

# 裸客户端（streaming 用）和 instructor 客户端（结构化用）都惰性初始化、分供应商各存一份。
# 两家类型不同、调用方式也不同，分开存各自类型明确、互不干扰。📘[手册:⑨]
_openai_client = None
_anthropic_client = None
_instructor_openai = None
_instructor_anthropic = None


# ── OpenAI 流式实现（走 Langfuse 官方 drop-in）────────────────────────
def _stream_openai(messages: list[dict], system: str, user_id: str | None = None):
    """OpenAI 流式：system 提示放进 messages 数组（role=system）。"""
    global _openai_client
    # 开了 tracing 就用 langfuse 的 drop-in（自动把这次调用记成 generation）；否则用裸 OpenAI。
    if tracing_on:
        # langfuse 文档钦定的公开用法，但它没列进 __all__，pyright 会误报私有导入，忽略之。
        from langfuse.openai import OpenAI  # pyright: ignore[reportPrivateImportUsage]
    else:
        from openai import OpenAI

    if _openai_client is None:
        _openai_client = OpenAI(api_key=settings.openai_api_key, timeout=_TIMEOUT_SECONDS)

    # 把系统提示词放到消息列表最前面。*messages 是「解包」。📘[手册:⑧]
    full_messages = [{"role": "system", "content": system}, *messages]
    extra: dict[str, Any] = {}
    if tracing_on:
        # 流式默认不回传 token 用量，必须显式要；name 是给 Langfuse 这条 trace 起的名字。
        extra["stream_options"] = {"include_usage": True}
        extra["name"] = "chat-response"
        if user_id:
            # 把这条 trace 归到对应用户（dashboard 可按用户筛选/算成本）。
            extra["metadata"] = {"langfuse_user_id": user_id}
    stream = _openai_client.chat.completions.create(
        model=settings.model,
        messages=full_messages,
        # 新一代 OpenAI 模型用 max_completion_tokens（旧的 max_tokens 已弃用）。
        max_completion_tokens=_MAX_STREAM_TOKENS,
        temperature=_CHAT_TEMPERATURE,
        stream=True,
        **extra,
    )
    for chunk in stream:
        # include_usage 会在最后多发一个「只有 usage、choices 为空」的尾包，跳过它。
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta.content  # 可能是 None
        if delta:
            yield delta  # 吐一段、暂停，等外部要下一段 📘[手册:④]


# ── Anthropic 流式实现（手写 Langfuse 记录）──────────────────────────
def _stream_anthropic(messages: list[dict], system: str):
    """Anthropic 流式：system 是单独的参数（不在 messages 里）。"""
    global _anthropic_client
    from anthropic import Anthropic

    if _anthropic_client is None:
        _anthropic_client = Anthropic(api_key=settings.anthropic_api_key, timeout=_TIMEOUT_SECONDS)

    full_messages = [{"role": "system", "content": system}, *messages]
    # Anthropic 没官方 drop-in，手写一层 Langfuse 记录：一边 yield、一边把每段攒进 chunks，
    # 流结束后用 join 出的全文回填 output。📘[手册:㉓]
    with observe_generation("chat-response", settings.model, full_messages) as gen:
        chunks: list[str] = []
        # Anthropic 的流式必须用 with：缩进块结束时自动关闭连接。📘[手册:⑤]
        with _anthropic_client.messages.stream(
            model=settings.model,
            max_tokens=_MAX_STREAM_TOKENS,
            temperature=_CHAT_TEMPERATURE,
            system=system,
            # 我们传普通 list[dict]，SDK 标注要求更严格的 TypedDict；运行时没问题。📘[手册:⑱]
            messages=messages,  # pyright: ignore[reportArgumentType]
        ) as stream:
            for text in stream.text_stream:  # SDK 已把文本增量拆好
                chunks.append(text)
                yield text
        gen.update(output="".join(chunks))


def stream_reply(messages: list[dict], system: str | None = None, user_id: str | None = None):
    """把对话历史发给 LLM，逐段 yield 回复文本（生成器）。供应商由配置决定。

    system 不传就用默认导师人格；M1 场景会传入「场景版系统提示词」。
    user_id 用于把 trace 归到对应用户（目前仅 OpenAI drop-in 路径生效）。
    tracing 各自在两个实现里处理（OpenAI 自动 / Anthropic 手写），这里只管按供应商分发。
    """
    system = system or TUTOR_SYSTEM_PROMPT  # `a or b`：None 时退回默认 📘[手册:⑩]
    if settings.provider == "anthropic":
        # 注：user_id 暂未挂到 Anthropic 的 trace（次要供应商，v4 设 trace user_id 较绕，后补）。
        yield from _stream_anthropic(messages, system)  # 原样转发一串文本 📘[手册:④]
    else:
        yield from _stream_openai(messages, system, user_id)


# ════════════════════════════════════════════════════════════════════
# 结构化输出（M2）：让 LLM 直接返回一个 Pydantic 模型实例，而不是自由文本。
# 用 instructor 统一两家：传 response_model（Pydantic 类），它负责生成 schema、
# 解析、Pydantic 校验、失败自动重试。模型就是唯一真相源，不用手写 JSON schema。
# OpenAI 把 instructor 套在 drop-in 上 → 结构化调用也自动进 Langfuse；Anthropic 手写包。
# ════════════════════════════════════════════════════════════════════


def _get_instructor_openai():
    """instructor 包装的 OpenAI 客户端。tracing 开时套在 drop-in 上，调用自动被追踪。"""
    global _instructor_openai
    import instructor

    if tracing_on:
        # langfuse 文档钦定的公开用法，但它没列进 __all__，pyright 会误报私有导入，忽略之。
        from langfuse.openai import OpenAI  # pyright: ignore[reportPrivateImportUsage]
    else:
        from openai import OpenAI

    if _instructor_openai is None:
        _instructor_openai = instructor.from_openai(
            OpenAI(api_key=settings.openai_api_key, timeout=_TIMEOUT_SECONDS)
        )
    return _instructor_openai


def _get_instructor_anthropic():
    """instructor 包装的 Anthropic 客户端（追踪靠外面的 observe_generation 手写）。"""
    global _instructor_anthropic
    import instructor

    if _instructor_anthropic is None:
        from anthropic import Anthropic

        _instructor_anthropic = instructor.from_anthropic(
            Anthropic(api_key=settings.anthropic_api_key, timeout=_TIMEOUT_SECONDS)
        )
    return _instructor_anthropic


# TypeVar：让返回类型「跟着传入的模型类走」——传 ErrorList 进去就知道返回 ErrorList。📘[手册:⑳]
_TModel = TypeVar("_TModel", bound=BaseModel)


def complete_structured(
    messages: list[dict],
    system: str,
    response_model: type[_TModel],
    max_retries: int = 2,
    user_id: str | None = None,
    model: str | None = None,
) -> _TModel:
    """非流式：让 LLM 返回一个 response_model（Pydantic 类）的实例。供应商无关。

    user_id 用于把 trace 归到对应用户（目前仅 OpenAI drop-in 路径生效）。
    model（M5）：结构化任务**默认走便宜的识别档**（settings.detect_model）——识别 / 补词 / 翻译
    这类窄任务小模型够用。但个别任务（如自定义脚本生成，要造出粒度对齐内置脚本的完整场景）
    对质量要求更高，可显式传入对话档模型名（settings.model）覆盖。None = 沿用识别档，旧调用不变。📘[手册:⑩]
    """
    # 没显式指定就沿用识别档（保持所有旧调用一字不变）。📘[手册:⑩]
    used_model = model or settings.detect_model
    full_messages = [{"role": "system", "content": system}, *messages]
    # 限制输出长度的参数名两家不同：Anthropic 用 max_tokens；新一代 OpenAI 用
    # max_completion_tokens。标成 dict[str, Any] 是为了下面 **展开时不被 pyright 误判。📘[手册:⑱]
    token_limit: dict[str, Any] = (
        {"max_tokens": 2048}
        if settings.provider == "anthropic"
        else {"max_completion_tokens": 2048}
    )

    if settings.provider == "anthropic":
        # Anthropic：手写 Langfuse 记录。create_with_completion 比 create 多返回一个
        # 「原始 completion」，里头带 token 用量，拿来喂给 Langfuse 算成本。
        client = _get_instructor_anthropic()
        with observe_generation("error-detection", used_model, full_messages, token_limit) as gen:
            result, completion = client.chat.completions.create_with_completion(
                model=used_model,
                messages=full_messages,
                response_model=response_model,
                max_retries=max_retries,
                temperature=_STRUCTURED_TEMPERATURE,
                **token_limit,
            )
            gen.update(output=result.model_dump(), usage_details=usage_from_completion(completion))
            return result

    # OpenAI：instructor 套在 drop-in 上，调用自动进 Langfuse；tracing 开时给 trace 起个名 + 归属用户。
    client = _get_instructor_openai()
    extra: dict[str, Any] = {}
    if tracing_on:
        extra["name"] = "error-detection"
        if user_id:
            extra["metadata"] = {"langfuse_user_id": user_id}
    return client.chat.completions.create(
        model=used_model,
        messages=full_messages,
        response_model=response_model,
        max_retries=max_retries,
        temperature=_STRUCTURED_TEMPERATURE,
        **extra,
        **token_limit,
    )
