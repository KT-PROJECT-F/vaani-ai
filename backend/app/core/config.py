"""All settings come from environment variables or the .env file.

Never read os.environ directly anywhere else.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    # App
    app_env: str = "development"
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:5173"

    # Database and cache
    database_url: str = "postgresql+psycopg://vaani:vaani@localhost:5432/vaani"
    redis_url: str = "redis://localhost:6379/0"

    # LLMs
    groq_api_key: str = ""
    groq_model_fast: str = "openai/gpt-oss-20b"
    groq_model_smart: str = "openai/gpt-oss-120b"
    google_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"

    # Local fallbacks (16 GB laptops only)
    enable_local_fallbacks: bool = False
    ollama_base_url: str = "http://localhost:11434"
    ollama_timeout_seconds: float = 90.0
    ollama_model: str = "llama3.1:8b"
    whisper_local_model: str = "small"

    # Speech
    max_audio_mb: int = 10
    max_image_mb: int = 5
    groq_whisper_model: str = "whisper-large-v3"
    stt_timeout_seconds: float = 8.0
    tts_voice_te: str = "te-IN-ShrutiNeural"
    tts_voice_hi: str = "hi-IN-SwaraNeural"
    tts_voice_en: str = "en-IN-NeerjaNeural"
    tts_timeout_seconds: float = 10.0

    # Observability
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"

    # Telegram
    telegram_bot_token: str = ""
    telegram_webhook_secret: str = ""

    # Rate limiting
    chat_rate_limit: str = "20/minute"
    voice_rate_limit: str = "10/minute"
    image_rate_limit: str = "5/minute"
    providers_rate_limit: str = "60/minute"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
