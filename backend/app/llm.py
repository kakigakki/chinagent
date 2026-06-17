"""LLM 调用封装（支持 OpenAI / Anthropic 一键切换）。

这一层是你学 "LLM integration + streaming + 多供应商抽象" 的地方：
- 业务代码（main.py）只调用 stream_reply()，完全不关心底层用的是哪家。
- 通过 .env 里的 LLM_PROVIDER 切换供应商，改一行即可。
- 两家的 streaming 都封装成同样的「逐段 yield 文本」接口。

📘 本文件涉及的难语法：① 导入 / ② 类型注解 / ④ 生成器yield / ⑤ with /
   ⑧ 解包* / ⑨ global+惰性初始化 / ⑩ 取默认值 —— 详见 PYTHON_NOTES.md
"""

# ── 导入区 📘[手册:①] ──────────────────────────────────────────────
import os  # 标准库：读环境变量等。用法写成 os.xxx

from dotenv import load_dotenv  # 第三方库：把 .env 文件里的变量读进环境变量

# load_dotenv() 必须「先于」下面用到 Key 的库执行，所以特意放在这里。
# 它会找到 .env 文件并把里面的 OPENAI_API_KEY 等塞进 os.environ。
load_dotenv()

# 下面这行故意放在 load_dotenv() 之后（不在文件最顶部），所以加 noqa 关掉检查告警。
# 📘[手册:① noqa]
from .prompts import TUTOR_SYSTEM_PROMPT  # noqa: E402  从同包 prompts.py 导入系统提示词

# ── 配置区 ────────────────────────────────────────────────────────
# 供应商：openai（默认）| anthropic。在 .env 里设 LLM_PROVIDER=anthropic 即可切回。
# os.getenv("键", "默认值")：环境变量没设时用默认值。.lower() 转小写防大小写写错。📘[手册:⑩]
PROVIDER = os.getenv("LLM_PROVIDER", "openai").lower()

# 各家默认用「较强」的模型；想更快/更省，在 .env 里用 CHINAGENT_MODEL 覆盖。
# 这是一个「字典」(dict)，类似 JS 的对象 {键: 值}。
_DEFAULT_MODELS = {
    "openai": "gpt-5.4-nano",  # 便宜快的小模型；想要质量更高可换 gpt-5.4 / gpt-4o
    "anthropic": "claude-opus-4-8",  # 更省/更快可换：claude-sonnet-4-6
}
# 先看环境变量 CHINAGENT_MODEL；没设(返回 None=假值)就用字典里该供应商的默认。📘[手册:⑩]
# 字典.get(键, 兜底)：键不存在时返回兜底值，不会报错。
MODEL = os.getenv("CHINAGENT_MODEL") or _DEFAULT_MODELS.get(PROVIDER, "gpt-4o")

# 模块级变量：整个文件共享，相当于「模块单例」。先置 None，第一次用时才真正创建客户端。
# 这样没填 Key 时也能 import 本模块、启动服务（惰性初始化）。📘[手册:⑨]
#
# ⚠️ 两家客户端**分开存**（不要共用一个 _client）：
#   它们的类型不同（OpenAI / Anthropic），调用方式也不同（.chat.completions vs .messages）。
#   若共用一个变量，类型检查器会推断它「可能是任意一家」，于是在 OpenAI 分支里
#   访问 .chat 会被警告「Anthropic 没有 .chat」——分开存就各自类型明确、互不干扰。
_openai_client = None
_anthropic_client = None


# ── OpenAI 流式实现 ───────────────────────────────────────────────
def _stream_openai(messages: list[dict], system: str):  # 参数是「字典的列表」📘[手册:②]
    """OpenAI 流式：system 提示放进 messages 数组（role=system）。"""
    global _openai_client  # 声明：下面要给「模块级」变量赋值，不是新建局部变量 📘[手册:⑨]
    from openai import OpenAI  # 用到时才 import，避免没装/没配时拖累整个模块

    if _openai_client is None:  # 第一次调用才创建客户端（惰性初始化）
        _openai_client = OpenAI()  # 自动读取环境变量 OPENAI_API_KEY

    # 把系统提示词放到消息列表最前面。*messages 是「解包」：把已有消息摊开拼进来。📘[手册:⑧]
    full_messages = [{"role": "system", "content": system}, *messages]

    # stream=True：让 OpenAI 以「一段段」的方式返回，而不是等全部生成完。
    stream = _openai_client.chat.completions.create(
        model=MODEL,
        messages=full_messages,
        # 新一代 OpenAI 模型用 max_completion_tokens（旧的 max_tokens 已弃用）。
        # nano 若是推理型模型，推理也吃 token，所以留宽裕些防止回复被截断。
        max_completion_tokens=2048,
        stream=True,
    )
    # 遍历流：每个 chunk 是一小块。delta.content 是这一小块新增的文本。📘[手册:④]
    for chunk in stream:
        delta = chunk.choices[0].delta.content  # 可能是 None（比如最后的结束块）
        if delta:  # 非空才吐出去（None 和空串都跳过）
            yield delta  # yield：吐出一段、暂停，等外部要下一段


# ── Anthropic 流式实现 ────────────────────────────────────────────
def _stream_anthropic(messages: list[dict], system: str):
    """Anthropic 流式：system 是单独的参数（不在 messages 里）。"""
    global _anthropic_client
    from anthropic import Anthropic

    if _anthropic_client is None:
        _anthropic_client = Anthropic()  # 自动读取环境变量 ANTHROPIC_API_KEY

    # Anthropic 的流式必须用 with：缩进块结束时会自动关闭连接。📘[手册:⑤]
    with _anthropic_client.messages.stream(
        model=MODEL,
        max_tokens=1024,
        system=system,  # 注意：这里 system 是独立参数，和 OpenAI 不同
        # messages 我们传的是普通的 list[dict]，而 SDK 的类型标注要求更严格的 TypedDict
        #（MessageParam，role 要是字面量 "user"/"assistant"）。运行时完全没问题，
        # 这里只是「类型标注」层面的差异，所以精准关掉这一条告警。📘[手册:⑱]
        messages=messages,  # pyright: ignore[reportArgumentType]
    ) as stream:
        for text in stream.text_stream:  # SDK 已经帮你把文本增量拆好了
            yield text


# ── 对外统一入口 ──────────────────────────────────────────────────
def stream_reply(messages: list[dict], system: str | None = None):
    """把对话历史发给 LLM，逐段 yield 回复文本（生成器）。

    messages: [{"role": "user"|"assistant", "content": "..."}, ...]
    system:   系统提示词。不传(None)就用默认导师人格 TUTOR_SYSTEM_PROMPT；
              M1 的脚本场景会传入「场景版系统提示词」(见 engine.build_script_system_prompt)。
    底层用 OpenAI 还是 Anthropic 由 LLM_PROVIDER 决定。
    """
    # `a or b`：system 为 None(假值) 时退回默认导师提示词。📘[手册:⑩]
    system = system or TUTOR_SYSTEM_PROMPT
    # yield from：把子生成器的所有产出原样转发出去。📘[手册:④]
    if PROVIDER == "anthropic":
        yield from _stream_anthropic(messages, system)
    else:
        yield from _stream_openai(messages, system)
