from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from datetime import date, datetime
from typing import Any
from uuid import UUID

from app.domain.entities import (
    ChatMessage,
    ChatSession,
    DailyPlanItem,
    HealthInsight,
    HealthProfile,
    MealLog,
    MemoryEntry,
    PendingAction,
    SleepLog,
    User,
    VitalRecord,
    WorkoutLog,
)
from app.domain.enums import ModuleType


class BaseUserRepository(ABC):
    @abstractmethod
    async def get_by_id(self, user_id: UUID) -> User | None: ...

    @abstractmethod
    async def get_by_email(self, email: str) -> User | None: ...

    @abstractmethod
    async def create(self, user: User) -> User: ...

    @abstractmethod
    async def update_user_and_profile(self, user: User, profile: HealthProfile) -> User: ...


class BaseVitalRepository(ABC):
    @abstractmethod
    async def add_many(self, records: list[VitalRecord]) -> list[VitalRecord]: ...

    @abstractmethod
    async def list_by_date(self, user_id: UUID, target_date: date) -> list[VitalRecord]: ...

    @abstractmethod
    async def list_by_range(self, user_id: UUID, start_date: date, end_date: date) -> list[VitalRecord]: ...

    @abstractmethod
    async def delete_by_user(self, user_id: UUID) -> None: ...


class BaseWorkoutRepository(ABC):
    @abstractmethod
    async def create(self, workout: WorkoutLog) -> WorkoutLog: ...

    @abstractmethod
    async def get_by_id(self, user_id: UUID, workout_id: UUID) -> WorkoutLog | None: ...

    @abstractmethod
    async def list_by_date(self, user_id: UUID, target_date: date) -> list[WorkoutLog]: ...

    @abstractmethod
    async def list_by_range(self, user_id: UUID, start_date: date, end_date: date) -> list[WorkoutLog]: ...

    @abstractmethod
    async def update(self, workout: WorkoutLog) -> WorkoutLog: ...

    @abstractmethod
    async def delete(self, user_id: UUID, workout_id: UUID) -> bool: ...

    @abstractmethod
    async def delete_by_user(self, user_id: UUID) -> None: ...


class BaseMealRepository(ABC):
    @abstractmethod
    async def create(self, meal: MealLog) -> MealLog: ...

    @abstractmethod
    async def get_by_id(self, user_id: UUID, meal_id: UUID) -> MealLog | None: ...

    @abstractmethod
    async def list_by_date(self, user_id: UUID, target_date: date) -> list[MealLog]: ...

    @abstractmethod
    async def list_by_range(self, user_id: UUID, start_date: date, end_date: date) -> list[MealLog]: ...

    @abstractmethod
    async def update(self, meal: MealLog) -> MealLog: ...

    @abstractmethod
    async def delete(self, user_id: UUID, meal_id: UUID) -> bool: ...

    @abstractmethod
    async def delete_by_user(self, user_id: UUID) -> None: ...


class BaseSleepRepository(ABC):
    @abstractmethod
    async def create(self, log: SleepLog) -> SleepLog: ...

    @abstractmethod
    async def get_by_id(self, user_id: UUID, sleep_id: UUID) -> SleepLog | None: ...

    @abstractmethod
    async def get_by_date(self, user_id: UUID, sleep_date: date) -> SleepLog | None: ...

    @abstractmethod
    async def list_by_range(self, user_id: UUID, start_date: date, end_date: date) -> list[SleepLog]: ...

    @abstractmethod
    async def update(self, log: SleepLog) -> SleepLog: ...

    @abstractmethod
    async def delete(self, user_id: UUID, sleep_id: UUID) -> bool: ...

    @abstractmethod
    async def delete_by_user(self, user_id: UUID) -> None: ...


class BasePlanRepository(ABC):
    @abstractmethod
    async def get_by_id(self, user_id: UUID, plan_id: UUID) -> DailyPlanItem | None: ...

    @abstractmethod
    async def list_by_date_and_module(
        self, user_id: UUID, plan_date: date, module: ModuleType
    ) -> list[DailyPlanItem]: ...

    @abstractmethod
    async def list_by_range(
        self, user_id: UUID, start_date: date, end_date: date
    ) -> list[DailyPlanItem]: ...

    @abstractmethod
    async def replace_for_date_and_module(
        self, user_id: UUID, plan_date: date, module: ModuleType, items: list[DailyPlanItem]
    ) -> list[DailyPlanItem]: ...

    @abstractmethod
    async def create(self, item: DailyPlanItem) -> DailyPlanItem: ...

    @abstractmethod
    async def update(self, item: DailyPlanItem) -> DailyPlanItem: ...

    @abstractmethod
    async def delete(self, user_id: UUID, plan_id: UUID) -> bool: ...

    @abstractmethod
    async def unlink_by_log_id(self, user_id: UUID, log_id: UUID) -> None: ...

    @abstractmethod
    async def toggle(self, user_id: UUID, plan_id: UUID) -> DailyPlanItem | None: ...

    @abstractmethod
    async def delete_by_user(self, user_id: UUID) -> None: ...


class BaseInsightRepository(ABC):
    @abstractmethod
    async def get_cached(
        self, user_id: UUID, insight_date: date, module: ModuleType
    ) -> HealthInsight | None: ...

    @abstractmethod
    async def save(self, insight: HealthInsight) -> HealthInsight: ...


class BaseChatRepository(ABC):
    @abstractmethod
    async def create_session(self, session: ChatSession) -> ChatSession: ...

    @abstractmethod
    async def get_session(self, user_id: UUID, session_id: UUID) -> ChatSession | None: ...

    @abstractmethod
    async def list_sessions(self, user_id: UUID, limit: int = 20) -> list[ChatSession]: ...

    @abstractmethod
    async def add_message(self, message: ChatMessage) -> ChatMessage: ...

    @abstractmethod
    async def list_messages(self, session_id: UUID, limit: int = 200) -> list[ChatMessage]: ...

    @abstractmethod
    async def list_uncompacted_messages(
        self, session_id: UUID, after_ts: datetime | None
    ) -> list[ChatMessage]: ...

    @abstractmethod
    async def update_session_compaction(
        self, session_id: UUID, summary_text: str, compacted_before_at: datetime
    ) -> None: ...


class BasePendingActionRepository(ABC):
    @abstractmethod
    async def create(self, action: PendingAction) -> PendingAction: ...

    @abstractmethod
    async def get_by_id(self, user_id: UUID, action_id: UUID) -> PendingAction | None: ...

    @abstractmethod
    async def list_by_ids(self, action_ids: list[UUID]) -> dict[UUID, PendingAction]: ...

    @abstractmethod
    async def update(self, action: PendingAction) -> PendingAction: ...


class BaseMemoryRepository(ABC):
    @abstractmethod
    async def create(self, entry: MemoryEntry) -> MemoryEntry: ...

    @abstractmethod
    async def update(self, entry: MemoryEntry) -> MemoryEntry: ...

    @abstractmethod
    async def list_all(self, user_id: UUID) -> list[MemoryEntry]: ...

    @abstractmethod
    async def search_similar(
        self, user_id: UUID, query_embedding: list[float], top_k: int = 5
    ) -> list[MemoryEntry]: ...

    @abstractmethod
    async def delete(self, user_id: UUID, memory_id: UUID) -> bool: ...


class BaseLLMProvider(ABC):
    """Strategy interface for pluggable LLM & multimodal providers."""

    @property
    def is_live(self) -> bool:
        return True

    @abstractmethod
    async def complete_json(
        self, system_prompt: str, user_prompt: str
    ) -> dict[str, Any]: ...

    @abstractmethod
    async def chat_with_tools(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> dict[str, Any]: ...

    @abstractmethod
    async def stream_text(
        self, messages: list[dict[str, str]]
    ) -> AsyncIterator[str]: ...

    @abstractmethod
    async def analyze_meal_image(
        self, prompt: str, image_bytes: bytes, mime_type: str
    ) -> dict[str, Any]: ...

    @abstractmethod
    async def embed_text(self, text: str) -> list[float]: ...


class BaseWearableAdapter(ABC):
    """Adapter interface for wearable / simulator / file health ingestion."""

    source_name: str

    @abstractmethod
    def parse_records(self, user_id: UUID, raw_payload: dict[str, Any]) -> list[VitalRecord]: ...

    def parse_workouts(self, user_id: UUID, raw_payload: dict[str, Any]) -> list[WorkoutLog]:
        return []


class BaseFileStorage(ABC):
    """Abstraction for persisting uploaded meal images."""

    @abstractmethod
    async def save_image(self, user_id: UUID, filename: str, content: bytes) -> str: ...
