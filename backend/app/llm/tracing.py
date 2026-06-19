"""Langfuse 可观测性接入（可选；没配密钥就整个空转，不影响本地开发）。

为什么要它：LLM 应用最常见的"故障"不是抛异常，而是**模型悄悄返回了次优结果**
——HTTP 200、前端看着正常，但内容其实不对（比如之前 try/except 把检测结果吞成空列表
那次）。普通日志 / Sentry 抓不到这种"质量"问题。Langfuse 把**每一次** LLM 调用的
完整 input / output / model / token / 延迟存下来，在 dashboard 里直接看见证据。

两条接入路线（Langfuse 官方建议：能用框架集成就别手写）：
- **OpenAI（默认供应商）走官方 drop-in**：client.py 用 `from langfuse.openai import OpenAI`，
  调用自动记成 generation——model / token / 延迟 / 流式用量全自动，最省代码。本模块只负责
  把凭证导进 os.environ（drop-in 从那读）。
- **Anthropic 没有干净的官方 drop-in，用本模块的 observe_generation() 手写一层**包起来。

设计原则：
- **可选**：没配 LANGFUSE_* 两个 key（enabled=False）时，drop-in 不启用、observe_generation()
  空转，开发完全不受影响。
- **业务侧零判空**：没开 tracing 时 observe_generation() 也返回一个"假"对象，
  业务代码无脑 `with ... as gen: gen.update(...)` 即可，不用到处写 if。

📘 本文件涉及的难语法：㉓ contextlib.contextmanager / ㉔ getattr 动态取属性
   —— 详见 PYTHON_NOTES.md
"""

import os
from contextlib import contextmanager
from typing import Any

from app.core.config import settings

# 对外的总开关：配齐了 key 才开 tracing。client.py 用它决定 OpenAI 走 drop-in 还是裸客户端。
enabled = settings.tracing_enabled

# 模块级单例：开了 tracing 就建一个 Langfuse 客户端，否则保持 None。
# import 本模块时执行一次（和 settings 单例一个套路）。
_client = None
if enabled:
    # 关键：langfuse 的 OpenAI drop-in（langfuse.openai）和默认客户端都从 **os.environ**
    # 读凭证。我们丢了 python-dotenv，.env 只进了 pydantic-settings、没进 os.environ，所以
    # 这里手动导出去——而且必须在 import langfuse 之前，否则它拿不到 key 就以"没配置"初始化。
    os.environ["LANGFUSE_PUBLIC_KEY"] = settings.langfuse_public_key or ""
    os.environ["LANGFUSE_SECRET_KEY"] = settings.langfuse_secret_key or ""
    # langfuse_url 把 LANGFUSE_HOST / LANGFUSE_BASE_URL 两个变量名规整成一个；SDK 只认 HOST。
    os.environ["LANGFUSE_HOST"] = settings.langfuse_url

    from langfuse import get_client

    # get_client()：拿到「从上面这些 env 配好的」全局默认客户端。drop-in 用的也是它，
    # 所以两条路（自动集成 + 手写 wrapper）共享同一个客户端、同一个上报通道。
    _client = get_client()


class _NullGen:
    """没开 tracing 时的占位"生成记录"：update() 啥也不做。

    有了它，业务侧就不用写 `if gen: gen.update(...)`——开没开 tracing，调用代码长一个样。
    """

    def update(self, **_kwargs: Any) -> None:
        pass


@contextmanager
def observe_generation(
    name: str,
    model: str,
    messages: list[dict],
    model_parameters: dict | None = None,
):
    """把一次 LLM 调用包成一条 Langfuse「generation」记录。📘[手册:㉓]

    用法：
        with observe_generation("chat", model, full_messages) as gen:
            ... 调模型、拿到结果 ...
            gen.update(output=文本或dict, usage_details={"input":.., "output":..})

    没开 tracing 时 yield 一个 _NullGen（update 空转）；开了就 yield 真正的
    LangfuseGeneration，with 块结束时自动结算这条记录的耗时并上报。
    """
    if _client is None:
        yield _NullGen()
        return
    with _client.start_as_current_observation(
        name=name,
        as_type="generation",
        input=messages,
        model=model,
        model_parameters=model_parameters,
    ) as gen:
        yield gen


def usage_from_completion(completion: Any) -> dict | None:
    """从原始 completion 里抽出 token 用量，喂给 Langfuse 让它算成本。

    两家字段名不同：OpenAI 是 prompt_tokens / completion_tokens，
    Anthropic 是 input_tokens / output_tokens。getattr 取不到就给 None。📘[手册:㉔]
    取不到任何用量就返回 None（Langfuse 仍能按 model + 文本自行估算）。
    """
    usage = getattr(completion, "usage", None)
    if usage is None:
        return None
    inp = getattr(usage, "prompt_tokens", None) or getattr(usage, "input_tokens", None)
    out = getattr(usage, "completion_tokens", None) or getattr(usage, "output_tokens", None)
    details: dict[str, int] = {}
    if inp is not None:
        details["input"] = inp
    if out is not None:
        details["output"] = out
    return details or None


def flush() -> None:
    """把缓冲里还没发出去的 trace 立刻发完。

    Langfuse 是后台批量上报的，进程突然退出可能丢最后几条；所以在应用关闭时调一次。
    没开 tracing 就空转。
    """
    if _client is not None:
        _client.flush()
