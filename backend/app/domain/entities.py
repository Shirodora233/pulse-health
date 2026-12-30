from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from app.domain.enums import (
    ActionStatus,
    ActionType,
    ChatRole,
    InsightSeverity,
    MemoryCategory,
    MetricType,
    ModuleType,
)
from app.domain.value_objects import DailyGoals, MacroNutrients


@dataclass
class HealthProfile:
    """User physiological profile and daily target configuration."""

    user_id: UUID
    gender: str = "unspecified"
    birth_year: int = 1995
    height_cm: float = 172.0
    weight_kg: float = 68.0
    goals: DailyGoals = field(default_factory=DailyGoals)

    def update_goals(self, new_goals: DailyGoals) -> None:
        self.goals = new_goals


@dataclass
class User:
    """Core user aggregate root."""

    id: UUID
    email: str
    password_hash: str
    display_name: str
    is_demo: bool = False
    locale: str = "zh-CN"
    theme: str = "system"
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    profile: HealthProfile | None = None

    @classmethod
    def create(
        cls,
        email: str,
        password_hash: str,
        display_name: str,
        is_demo: bool = False,
        locale: str = "zh-CN",
    ) -> User:
        uid = uuid4()
        profile = HealthProfile(user_id=uid)
        return cls(
            id=uid,
            email=email.strip().lower(),
            password_hash=password_hash,
            display_name=display_name.strip() or "Pulse User",
            is_demo=is_demo,
            locale=locale,
            profile=profile,
        )


@dataclass
class VitalRecord:
    """Time-series biometric/wearable record."""

    id: UUID
    user_id: UUID
    metric_type: MetricType
    value: float
    unit: str
    source: str
    recorded_at: datetime

    @classmethod
    def create(
        cls,
        user_id: UUID,
        metric_type: MetricType,
        value: float,
        unit: str,
        source: str = "simulator",
        recorded_at: datetime | None = None,
    ) -> VitalRecord:
        return cls(
            id=uuid4(),
            user_id=user_id,
            metric_type=metric_type,
            value=value,
            unit=unit,
            source=source,
            recorded_at=recorded_at or datetime.now(timezone.utc),
        )


@dataclass
class WorkoutLog:
    """Logged physical activity record."""

    id: UUID
    user_id: UUID
    title: str
    category: str
    duration_min: int
    calories_kcal: float
    distance_km: float | None = None
    avg_bpm: int | None = None
    source: str = "manual"
    logged_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @classmethod
    def create(
        cls,
        user_id: UUID,
        title: str,
        category: str,
        duration_min: int,
        calories_kcal: float,
        distance_km: float | None = None,
        avg_bpm: int | None = None,
        source: str = "manual",
        logged_at: datetime | None = None,
    ) -> WorkoutLog:
        return cls(
            id=uuid4(),
            user_id=user_id,
            title=title,
            category=category,
            duration_min=max(duration_min, 1),
            calories_kcal=round(max(calories_kcal, 0.0), 1),
            distance_km=round(distance_km, 2) if distance_km is not None else None,
            avg_bpm=avg_bpm,
            source=source,
            logged_at=logged_at or datetime.now(timezone.utc),
        )


@dataclass
class MealLog:
    """Logged food intake record."""

    id: UUID
    user_id: UUID
    title: str
    meal_type: str
    macros: MacroNutrients
    image_url: str | None = None
    items: list[dict[str, Any]] = field(default_factory=list)
    logged_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @classmethod
    def create(
        cls,
        user_id: UUID,
        title: str,
        meal_type: str,
        macros: MacroNutrients,
        image_url: str | None = None,
        items: list[dict[str, Any]] | None = None,
        logged_at: datetime | None = None,
    ) -> MealLog:
        return cls(
            id=uuid4(),
            user_id=user_id,
            title=title,
            meal_type=meal_type,
            macros=macros,
            image_url=image_url,
            items=items or [],
            logged_at=logged_at or datetime.now(timezone.utc),
        )


@dataclass
class SleepLog:
    """Logged nightly sleep record with stage breakdown."""

    id: UUID
    user_id: UUID
    sleep_date: date
    bedtime: str
    wake_time: str
    duration_min: int
    deep_min: int
    rem_min: int
    light_min: int
    awake_min: int
    sleep_score: int
    avg_hr_bpm: int | None = None
    avg_hrv_ms: int | None = None
    notes: str = ""
    source: str = "manual"
    logged_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def efficiency_pct(self) -> int:
        if self.duration_min <= 0:
            return 0
        asleep = max(self.duration_min - self.awake_min, 0)
        return min(100, int(round((asleep / self.duration_min) * 100)))

    @classmethod
    def create(
        cls,
        user_id: UUID,
        sleep_date: date,
        bedtime: str,
        wake_time: str,
        duration_min: int,
        deep_min: int | None = None,
        rem_min: int | None = None,
        light_min: int | None = None,
        awake_min: int | None = None,
        sleep_score: int | None = None,
        avg_hr_bpm: int | None = None,
        avg_hrv_ms: int | None = None,
        notes: str = "",
        source: str = "manual",
    ) -> SleepLog:
        dur = max(int(duration_min), 30)
        d_min = int(deep_min) if deep_min is not None else int(round(dur * 0.20))
        r_min = int(rem_min) if rem_min is not None else int(round(dur * 0.22))
        a_min = int(awake_min) if awake_min is not None else int(round(dur * 0.06))
        l_min = int(light_min) if light_min is not None else max(dur - d_min - r_min - a_min, 0)
        if sleep_score is None:
            dur_pts = min(dur / 480.0, 1.0) * 55.0
            deep_pts = min((d_min / max(dur, 1)) / 0.20, 1.0) * 25.0
            eff_pts = max(0.0, 1.0 - (a_min / max(dur, 1)) * 2.5) * 20.0
            calc_score = max(35, min(99, int(round(dur_pts + deep_pts + eff_pts))))
        else:
            calc_score = max(1, min(100, int(sleep_score)))
        return cls(
            id=uuid4(),
            user_id=user_id,
            sleep_date=sleep_date,
            bedtime=bedtime,
            wake_time=wake_time,
            duration_min=dur,
            deep_min=d_min,
            rem_min=r_min,
            light_min=l_min,
            awake_min=a_min,
            sleep_score=calc_score,
            avg_hr_bpm=avg_hr_bpm,
            avg_hrv_ms=avg_hrv_ms,
            notes=notes.strip(),
            source=source,
        )


@dataclass
class DailyPlanItem:
    """Single item in Today's Plan for Fitness or Food."""

    id: UUID
    user_id: UUID
    plan_date: date
    module: ModuleType
    title: str
    subtitle: str
    target_value: float
    unit: str
    is_completed: bool = False
    sort_order: int = 0
    linked_log_id: UUID | None = None
    linked_log_type: str | None = None

    def toggle(self) -> bool:
        self.is_completed = not self.is_completed
        return self.is_completed

    @classmethod
    def create(
        cls,
        user_id: UUID,
        plan_date: date,
        module: ModuleType,
        title: str,
        subtitle: str,
        target_value: float,
        unit: str,
        is_completed: bool = False,
        sort_order: int = 0,
    ) -> DailyPlanItem:
        return cls(
            id=uuid4(),
            user_id=user_id,
            plan_date=plan_date,
            module=module,
            title=title,
            subtitle=subtitle,
            target_value=target_value,
            unit=unit,
            is_completed=is_completed,
            sort_order=sort_order,
        )


@dataclass
class HealthInsight:
    """Cached proactive insight or module status summary."""

    id: UUID
    user_id: UUID
    insight_date: date
    module: ModuleType
    severity: InsightSeverity
    headline: str
    body: str
    data_hash: str
    generated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class ChatSession:
    """Conversational thread tied to a user and optional context module."""

    id: UUID
    user_id: UUID
    context_module: ModuleType
    title: str
    summary_text: str = ""
    compacted_before_at: datetime | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @classmethod
    def create(cls, user_id: UUID, context_module: ModuleType, title: str = "New Chat") -> ChatSession:
        now = datetime.now(timezone.utc)
        return cls(
            id=uuid4(),
            user_id=user_id,
            context_module=context_module,
            title=title,
            created_at=now,
            updated_at=now,
        )


@dataclass
class ChatMessage:
    """Single message within a ChatSession."""

    id: UUID
    session_id: UUID
    role: ChatRole
    content: str
    attachments: list[dict[str, Any]] = field(default_factory=list)
    action_id: UUID | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @classmethod
    def create(
        cls,
        session_id: UUID,
        role: ChatRole,
        content: str,
        attachments: list[dict[str, Any]] | None = None,
        action_id: UUID | None = None,
    ) -> ChatMessage:
        return cls(
            id=uuid4(),
            session_id=session_id,
            role=role,
            content=content,
            attachments=attachments or [],
            action_id=action_id,
        )


@dataclass
class PendingAction:
    """Human-in-the-loop confirmation state machine entity."""

    id: UUID
    user_id: UUID
    session_id: UUID
    action_type: ActionType
    payload: dict[str, Any]
    status: ActionStatus = ActionStatus.PENDING
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    resolved_at: datetime | None = None

    def confirm(self, updated_payload: dict[str, Any] | None = None) -> None:
        if self.status != ActionStatus.PENDING:
            raise ValueError(f"Cannot confirm action in status '{self.status.value}'")
        if updated_payload:
            self.payload = {**self.payload, **updated_payload}
        self.status = ActionStatus.CONFIRMED
        self.resolved_at = datetime.now(timezone.utc)

    def cancel(self) -> None:
        if self.status != ActionStatus.PENDING:
            raise ValueError(f"Cannot cancel action in status '{self.status.value}'")
        self.status = ActionStatus.CANCELLED
        self.resolved_at = datetime.now(timezone.utc)

    @classmethod
    def create(
        cls,
        user_id: UUID,
        session_id: UUID,
        action_type: ActionType,
        payload: dict[str, Any],
    ) -> PendingAction:
        return cls(
            id=uuid4(),
            user_id=user_id,
            session_id=session_id,
            action_type=action_type,
            payload=payload,
        )


@dataclass
class MemoryEntry:
    """Long-term personalized user memory with optional semantic vector."""

    id: UUID
    user_id: UUID
    category: MemoryCategory
    content: str
    embedding: list[float] = field(default_factory=list)
    confidence: float = 0.9
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @classmethod
    def create(
        cls,
        user_id: UUID,
        category: MemoryCategory,
        content: str,
        embedding: list[float] | None = None,
        confidence: float = 0.9,
    ) -> MemoryEntry:
        return cls(
            id=uuid4(),
            user_id=user_id,
            category=category,
            content=content.strip(),
            embedding=embedding or [],
            confidence=confidence,
        )
