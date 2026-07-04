"""集中配置（pydantic-settings）。

把原来散落在各处的 os.getenv 收拢成一个**带类型、带默认值、会自动校验**的 Settings 对象。
- 字段名 ↔ 环境变量：大小写不敏感自动匹配（llm_provider ↔ LLM_PROVIDER）。
- 从 .env 读取（env_file），所以不再需要 python-dotenv 手动 load。
- API Key 也读进来，显式传给 SDK 客户端（比依赖"SDK 自己去翻环境变量"更清晰）。

用法：别处 `from app.core.config import settings`，然后 `settings.model` / `settings.provider`。

📘 本文件涉及的难语法：⑪ Pydantic模型 / ㉑ @property 属性方法 —— 详见 PYTHON_NOTES.md
"""

from pydantic_settings import BaseSettings, SettingsConfigDict

# 各供应商的默认模型；CHINAGENT_MODEL 没设时按 provider 取这里的默认。
# M2.9 起按任务分工：**对话用中档模型**（多约束角色扮演是难活，nano 撑不起"自然"），
# **错误识别用便宜小模型**（任务窄、有 schema 约束，小模型够用）——质量花在刀刃上。
_DEFAULT_MODELS = {
    "openai": "gpt-5.4-mini",  # 中档：角色扮演/对话质量明显好于 nano，价格仍可控
    "anthropic": "claude-opus-4-8",
}
# 识别模型选型（M4 evals 定稿，2026-07-04）：mini。黄金集 52 例实测——
# mini F1=87.0%（判定 12/12），gpt-5.4 反而 79.1%（过度保守，语用类全漏）且贵 2.9 倍；
# nano 此前连「一个书」都漏检（M3 实测），已出局。数据见 evals/results/ 与任务归档的
# research/model-comparison.md。想复核：uv run python evals/run_detect.py --model <名字>。
_DEFAULT_DETECT_MODELS = {
    "openai": "gpt-5.4-mini",
    "anthropic": "claude-haiku-4-5-20251001",  # haiku 本身比 nano 档强不少，暂不动
}


class Settings(BaseSettings):
    # model_config 告诉 pydantic-settings：从 .env 读、忽略不认识的多余变量。
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # API Key（从 .env / 环境变量读）。None = 没配，调用时 SDK 会再报错。
    openai_api_key: str | None = None
    anthropic_api_key: str | None = None

    # 供应商与模型选择。
    llm_provider: str = "openai"  # ↔ LLM_PROVIDER
    chinagent_model: str | None = None  # ↔ CHINAGENT_MODEL（覆盖默认对话模型）
    chinagent_detect_model: str | None = None  # ↔ CHINAGENT_DETECT_MODEL（覆盖错误识别模型）

    # Langfuse 可观测性（可选）。两个 key 都配了才开启 tracing；没配就自动空转，不影响开发。
    # 我们丢掉了 python-dotenv，.env 只被 pydantic-settings 读，不会进 os.environ；所以
    # 这里把 key 读进来、再显式传给 Langfuse 客户端（和 OpenAI key 的处理方式一致）。
    langfuse_public_key: str | None = None  # ↔ LANGFUSE_PUBLIC_KEY
    langfuse_secret_key: str | None = None  # ↔ LANGFUSE_SECRET_KEY
    # host 两个变量名都认：Python SDK 惯用 LANGFUSE_HOST，Langfuse CLI / 官方 skill 惯用
    # LANGFUSE_BASE_URL。读哪个由下面 langfuse_url 决定；两个都没设就默认 EU cloud
    # （美区项目要填 https://us.cloud.langfuse.com，否则 key 验证 401）。
    langfuse_host: str | None = None  # ↔ LANGFUSE_HOST
    langfuse_base_url: str | None = None  # ↔ LANGFUSE_BASE_URL（等价别名）

    # 数据库（M2.5）。SQLite，零运维；文件落在后端工作目录下。sqlite:/// 后跟相对路径。
    database_url: str = "sqlite:///./chinagent.db"  # ↔ DATABASE_URL

    # TTS 语音合成（M3.5）。provider 钩子在 07-04 兑现：openai / azure 可切
    # （同 llm_provider 的思路：业务代码不动，改配置即可）。
    tts_provider: str = "openai"  # ↔ TTS_PROVIDER（"openai" | "azure"）
    chinagent_tts_model: str | None = (
        None  # ↔ CHINAGENT_TTS_MODEL（覆盖默认 TTS 模型，仅 openai 用）
    )
    chinagent_tts_voice: str | None = None  # ↔ CHINAGENT_TTS_VOICE（覆盖默认音色）
    # Azure Speech（中文音色公认最强）。两个都配了才可用：
    # portal.azure.com → 创建「语音服务」资源（免费层 F0：每月 50 万字符神经语音）→ 密钥和区域。
    azure_speech_key: str | None = None  # ↔ AZURE_SPEECH_KEY
    azure_speech_region: str | None = None  # ↔ AZURE_SPEECH_REGION（如 japaneast）

    # @property：把方法当属性用（settings.provider 而不是 settings.provider()）。📘[手册:㉑]
    @property
    def provider(self) -> str:
        return self.llm_provider.lower()

    @property
    def model(self) -> str:
        # 对话模型：环境变量优先，否则按供应商取默认。
        return self.chinagent_model or _DEFAULT_MODELS.get(self.provider, "gpt-4o")

    @property
    def detect_model(self) -> str:
        # 错误识别模型：单独设了就用，否则按供应商取「便宜档」默认。
        # 注意不再沿用对话模型——对话已升中档，识别跟着升就白花钱了（M2.9 分工）。
        return self.chinagent_detect_model or _DEFAULT_DETECT_MODELS.get(
            self.provider, "gpt-5.4-nano"
        )

    @property
    def tts_model(self) -> str:
        # TTS 模型：默认用 gpt-4o-mini-tts（新一代、更自然）。
        # 退路：若真实冒烟发现该模型名 404，把这里的默认值改成 "tts-1"（老牌稳定档）即可。
        return self.chinagent_tts_model or "gpt-4o-mini-tts"

    @property
    def tts_voice(self) -> str:
        # 音色按 provider 取默认，配合小梅的**可爱小女孩**人设（07-04 改版）：
        # - azure：晓双（zh-CN-XiaoshuangNeural）——儿童系可爱音，且唯一带 chat 风格（对话更自然）
        # - openai：nova（女声；OpenAI 没有等价的儿童音，够用）
        if self.chinagent_tts_voice:
            return self.chinagent_tts_voice
        return "zh-CN-XiaoshuangNeural" if self.tts_provider.lower() == "azure" else "nova"

    @property
    def langfuse_url(self) -> str:
        # 两个变量名任选其一即可；都没设就回落 EU cloud。规整成一个值给 SDK 用。
        return self.langfuse_host or self.langfuse_base_url or "https://cloud.langfuse.com"

    @property
    def tracing_enabled(self) -> bool:
        # 两个 Langfuse key 都在才开启；缺任意一个就当没配，tracing 整个空转。
        return bool(self.langfuse_public_key and self.langfuse_secret_key)


# 模块级单例：整个应用共用这一个配置对象（import 时即读取 .env 并校验）。
settings = Settings()
