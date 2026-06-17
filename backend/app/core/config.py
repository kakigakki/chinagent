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
_DEFAULT_MODELS = {
    "openai": "gpt-5.4-nano",  # 便宜快的小模型
    "anthropic": "claude-opus-4-8",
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
        # 错误识别模型：单独设了就用，否则沿用对话模型。
        return self.chinagent_detect_model or self.model


# 模块级单例：整个应用共用这一个配置对象（import 时即读取 .env 并校验）。
settings = Settings()
