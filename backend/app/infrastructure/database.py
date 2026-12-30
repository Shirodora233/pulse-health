from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    text,
)
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class ORMBase(DeclarativeBase):
    """SQLAlchemy declarative base for all ORM models."""


class UserModel(ORMBase):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    locale: Mapped[str] = mapped_column(String(16), default="zh-CN", nullable=False)
    theme: Mapped[str] = mapped_column(String(16), default="system", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class HealthProfileModel(ORMBase):
    __tablename__ = "health_profiles"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    gender: Mapped[str] = mapped_column(String(32), default="unspecified", nullable=False)
    birth_year: Mapped[int] = mapped_column(Integer, default=1995, nullable=False)
    height_cm: Mapped[float] = mapped_column(Float, default=172.0, nullable=False)
    weight_kg: Mapped[float] = mapped_column(Float, default=68.0, nullable=False)
    move_goal_kcal: Mapped[float] = mapped_column(Float, default=300.0, nullable=False)
    exercise_goal_min: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    stand_goal_hrs: Mapped[int] = mapped_column(Integer, default=12, nullable=False)
    steps_goal: Mapped[int] = mapped_column(Integer, default=8000, nullable=False)
    calorie_goal_kcal: Mapped[float] = mapped_column(Float, default=2000.0, nullable=False)
    fat_goal_g: Mapped[float] = mapped_column(Float, default=65.0, nullable=False)
    protein_goal_g: Mapped[float] = mapped_column(Float, default=130.0, nullable=False)
    carbs_goal_g: Mapped[float] = mapped_column(Float, default=230.0, nullable=False)
    fiber_goal_g: Mapped[float] = mapped_column(Float, default=30.0, nullable=False)


class VitalRecordModel(ORMBase):
    __tablename__ = "vital_records"
    __table_args__ = (
        Index("ix_vital_user_metric_time", "user_id", "metric_type", "recorded_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    metric_type: Mapped[str] = mapped_column(String(32), nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(24), nullable=False)
    source: Mapped[str] = mapped_column(String(64), default="simulator", nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class WorkoutLogModel(ORMBase):
    __tablename__ = "workout_logs"
    __table_args__ = (Index("ix_workout_user_time", "user_id", "logged_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(64), default="walk", nullable=False)
    duration_min: Mapped[int] = mapped_column(Integer, nullable=False)
    calories_kcal: Mapped[float] = mapped_column(Float, nullable=False)
    distance_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    avg_bpm: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source: Mapped[str] = mapped_column(String(64), default="manual", nullable=False)
    logged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class MealLogModel(ORMBase):
    __tablename__ = "meal_logs"
    __table_args__ = (Index("ix_meal_user_time", "user_id", "logged_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    meal_type: Mapped[str] = mapped_column(String(32), default="meal", nullable=False)
    calories_kcal: Mapped[float] = mapped_column(Float, nullable=False)
    fat_g: Mapped[float] = mapped_column(Float, nullable=False)
    protein_g: Mapped[float] = mapped_column(Float, nullable=False)
    carbs_g: Mapped[float] = mapped_column(Float, nullable=False)
    fiber_g: Mapped[float] = mapped_column(Float, nullable=False)
    image_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    items_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    logged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SleepLogModel(ORMBase):
    __tablename__ = "sleep_logs"
    __table_args__ = (Index("ix_sleep_user_date", "user_id", "sleep_date"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    sleep_date: Mapped[date] = mapped_column(Date, nullable=False)
    bedtime: Mapped[str] = mapped_column(String(16), default="23:15", nullable=False)
    wake_time: Mapped[str] = mapped_column(String(16), default="07:00", nullable=False)
    duration_min: Mapped[int] = mapped_column(Integer, nullable=False)
    deep_min: Mapped[int] = mapped_column(Integer, nullable=False)
    rem_min: Mapped[int] = mapped_column(Integer, nullable=False)
    light_min: Mapped[int] = mapped_column(Integer, nullable=False)
    awake_min: Mapped[int] = mapped_column(Integer, nullable=False)
    sleep_score: Mapped[int] = mapped_column(Integer, nullable=False)
    avg_hr_bpm: Mapped[int | None] = mapped_column(Integer, nullable=True)
    avg_hrv_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    source: Mapped[str] = mapped_column(String(64), default="manual", nullable=False)
    logged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class DailyPlanModel(ORMBase):
    __tablename__ = "daily_plans"
    __table_args__ = (Index("ix_plan_user_date_mod", "user_id", "plan_date", "module"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    plan_date: Mapped[date] = mapped_column(Date, nullable=False)
    module: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    subtitle: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    target_value: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    unit: Mapped[str] = mapped_column(String(32), default="", nullable=False)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    linked_log_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    linked_log_type: Mapped[str | None] = mapped_column(String(16), nullable=True)


class HealthInsightModel(ORMBase):
    __tablename__ = "health_insights"
    __table_args__ = (Index("ix_insight_user_date_mod", "user_id", "insight_date", "module"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    insight_date: Mapped[date] = mapped_column(Date, nullable=False)
    module: Mapped[str] = mapped_column(String(32), nullable=False)
    severity: Mapped[str] = mapped_column(String(24), nullable=False)
    headline: Mapped[str] = mapped_column(String(160), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    data_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ChatSessionModel(ORMBase):
    __tablename__ = "chat_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    context_module: Mapped[str] = mapped_column(String(32), default="overview", nullable=False)
    title: Mapped[str] = mapped_column(String(160), default="New Chat", nullable=False)
    summary_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    compacted_before_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ChatMessageModel(ORMBase):
    __tablename__ = "chat_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("chat_sessions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    role: Mapped[str] = mapped_column(String(24), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    attachments_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    action_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PendingActionModel(ORMBase):
    __tablename__ = "pending_actions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False
    )
    action_type: Mapped[str] = mapped_column(String(48), nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class MemoryEntryModel(ORMBase):
    __tablename__ = "memory_entries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding_json: Mapped[list[float]] = mapped_column(JSON, default=list, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.9, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class DatabaseManager:
    """Encapsulates async SQLAlchemy engine, schema initialization, and session factory."""

    def __init__(self, database_url: str) -> None:
        self._database_url = database_url
        self._engine: AsyncEngine = create_async_engine(
            database_url,
            echo=False,
            future=True,
        )
        self._session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
            bind=self._engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

    @property
    def session_factory(self) -> async_sessionmaker[AsyncSession]:
        return self._session_factory

    async def initialize(self) -> None:
        async with self._engine.begin() as conn:
            if self._database_url.startswith("postgresql"):
                await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            await conn.run_sync(ORMBase.metadata.create_all)
            if self._database_url.startswith("postgresql"):
                await conn.execute(
                    text("ALTER TABLE chat_sessions ADD COLUMN IF NOT EXISTS summary_text TEXT NOT NULL DEFAULT ''")
                )
                await conn.execute(
                    text("ALTER TABLE chat_sessions ADD COLUMN IF NOT EXISTS compacted_before_at TIMESTAMPTZ")
                )
                await conn.execute(
                    text("ALTER TABLE daily_plans ADD COLUMN IF NOT EXISTS linked_log_id VARCHAR(36)")
                )
                await conn.execute(
                    text("ALTER TABLE daily_plans ADD COLUMN IF NOT EXISTS linked_log_type VARCHAR(16)")
                )

    async def dispose(self) -> None:
        await self._engine.dispose()

    @staticmethod
    def to_uuid(raw: str | UUID) -> UUID:
        return raw if isinstance(raw, UUID) else UUID(raw)
