from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import AppConfig
from app.core.container import DIContainer


class ApplicationBootstrap:
    """Encapsulates FastAPI application assembly, middleware, and lifecycle hooks."""

    def __init__(self, config: AppConfig | None = None) -> None:
        self._config = config or AppConfig.from_env()
        self._container = DIContainer(self._config)

    @property
    def container(self) -> DIContainer:
        return self._container

    @asynccontextmanager
    async def _lifespan(self, _app: FastAPI) -> AsyncIterator[None]:
        await self._container.db.initialize()
        yield
        await self._container.db.dispose()

    def create_app(self) -> FastAPI:
        application = FastAPI(
            title="Pulse Health API",
            version="0.1.0",
            description="Pure OOP Agent-Driven Health Companion Backend",
            lifespan=self._lifespan,
        )

        application.add_middleware(
            CORSMiddleware,
            allow_origins=self._config.cors_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

        upload_path = Path(self._config.upload_dir)
        upload_path.mkdir(parents=True, exist_ok=True)
        application.mount("/uploads", StaticFiles(directory=str(upload_path)), name="uploads")

        api_v1 = APIRouter(prefix="/api/v1")
        api_v1.include_router(self._container.auth_controller.router)
        api_v1.include_router(self._container.profile_controller.build_router())
        api_v1.include_router(self._container.health_controller.build_router())
        api_v1.include_router(self._container.chat_controller.build_router())
        api_v1.include_router(self._container.data_controller.build_router())
        application.include_router(api_v1)

        @application.get("/health", tags=["System"])
        async def health_check() -> dict[str, str]:
            return {"status": "ok", "llm_provider": self._config.llm_provider}

        return application


bootstrap = ApplicationBootstrap()
app = bootstrap.create_app()
