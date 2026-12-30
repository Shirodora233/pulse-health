from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class AppConfig:
    """Immutable application configuration loaded from environment variables."""

    database_url: str
    jwt_secret: str
    jwt_expire_minutes: int
    registration_enabled: bool = False
    cors_origins: list[str] = field(default_factory=list)
    upload_dir: str = "./uploads"
    llm_provider: str = "mock"
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str = ""
    llm_chat_model: str = "gpt-4o-mini"
    llm_vision_model: str = "gpt-4o-mini"
    llm_embedding_model: str = "text-embedding-3-small"
    llm_disable_thinking: bool = True
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    @classmethod
    def from_env(cls) -> AppConfig:
        raw_origins = os.getenv(
            "CORS_ORIGINS",
            "http://localhost:3000,http://127.0.0.1:3000",
        )
        origins = [item.strip() for item in raw_origins.split(",") if item.strip()]
        base_url = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        if base_url and not base_url.endswith("/v1"):
            base_url = f"{base_url}/v1"
        disable_thinking = os.getenv("LLM_DISABLE_THINKING", "true").lower() in {"1", "true", "yes"}
        return cls(
            database_url=os.getenv(
                "DATABASE_URL",
                "sqlite+aiosqlite:///./pulse_health.db",
            ),
            jwt_secret=os.getenv("JWT_SECRET", "dev-pulse-health-secret-key-change-me"),
            jwt_expire_minutes=int(os.getenv("JWT_EXPIRE_MINUTES", "10080")),
            registration_enabled=os.getenv("REGISTRATION_ENABLED", "false").lower() in {"1", "true", "yes"},
            cors_origins=origins,
            upload_dir=os.getenv("UPLOAD_DIR", "./uploads"),
            llm_provider=os.getenv("LLM_PROVIDER", "mock").lower(),
            llm_base_url=base_url,
            llm_api_key=os.getenv("LLM_API_KEY", ""),
            llm_chat_model=os.getenv("LLM_CHAT_MODEL", "gpt-4o-mini"),
            llm_vision_model=os.getenv("LLM_VISION_MODEL", "gpt-4o-mini"),
            llm_embedding_model=os.getenv("LLM_EMBEDDING_MODEL", ""),
            llm_disable_thinking=disable_thinking,
            gemini_api_key=os.getenv("GEMINI_API_KEY", ""),
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        )

    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")
