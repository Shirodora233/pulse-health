from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    email: str = Field(min_length=4, max_length=255)
    password: str = Field(min_length=6, max_length=128)
    display_name: str = Field(default="Pulse User", max_length=120)
    locale: str = Field(default="zh-CN")


class LoginRequest(BaseModel):
    email: str
    password: str


class DemoAuthRequest(BaseModel):
    locale: str = Field(default="zh-CN")


class ProfileUpdateRequest(BaseModel):
    display_name: str | None = None
    locale: str | None = None
    theme: str | None = None
    gender: str | None = None
    birth_year: int | None = None
    height_cm: float | None = None
    weight_kg: float | None = None
    move_goal_kcal: float | None = None
    exercise_goal_min: int | None = None
    stand_goal_hrs: int | None = None
    steps_goal: int | None = None
    calorie_goal_kcal: float | None = None
    fat_goal_g: float | None = None
    protein_goal_g: float | None = None
    carbs_goal_g: float | None = None
    fiber_goal_g: float | None = None


class CreateWorkoutRequest(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    category: str = Field(default="walk")
    duration_min: int = Field(ge=1, le=600)
    calories_kcal: float | None = Field(default=None, ge=0, le=4000)
    distance_km: float | None = Field(default=None, ge=0)
    avg_bpm: int | None = Field(default=None, ge=30, le=230)


class UpdateWorkoutRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    category: str | None = None
    duration_min: int | None = Field(default=None, ge=1, le=600)
    calories_kcal: float | None = Field(default=None, ge=0, le=4000)
    distance_km: float | None = Field(default=None, ge=0)
    avg_bpm: int | None = Field(default=None, ge=30, le=230)


class CreateMealRequest(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    meal_type: str = Field(default="meal")
    calories_kcal: float = Field(ge=0, le=5000)
    fat_g: float = Field(default=0.0, ge=0)
    protein_g: float = Field(default=0.0, ge=0)
    carbs_g: float = Field(default=0.0, ge=0)
    fiber_g: float = Field(default=0.0, ge=0)
    image_url: str | None = None
    items: list[dict[str, Any]] = Field(default_factory=list)


class UpdateMealRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    meal_type: str | None = None
    calories_kcal: float | None = Field(default=None, ge=0, le=5000)
    fat_g: float | None = Field(default=None, ge=0)
    protein_g: float | None = Field(default=None, ge=0)
    carbs_g: float | None = Field(default=None, ge=0)
    fiber_g: float | None = Field(default=None, ge=0)


class CreatePlanRequest(BaseModel):
    module: str = Field(default="fitness")
    plan_date: str | None = None
    title: str = Field(min_length=1, max_length=160)
    subtitle: str = Field(default="", max_length=255)
    target_value: float = Field(default=0.0, ge=0)
    unit: str = Field(default="", max_length=32)


class UpdatePlanRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    subtitle: str | None = Field(default=None, max_length=255)
    target_value: float | None = Field(default=None, ge=0)
    unit: str | None = Field(default=None, max_length=32)


class CreateChatSessionRequest(BaseModel):
    context_module: str = Field(default="overview")
    title: str = Field(default="New Chat")


class ConfirmActionRequest(BaseModel):
    payload: dict[str, Any] | None = None


class SimulateDataRequest(BaseModel):
    scenario: str = Field(default="hrv_watch")


class ImportDataRequest(BaseModel):
    format: str = Field(default="json")
    content: str | None = None
    records: list[dict[str, Any]] = Field(default_factory=list)


class CreateMemoryRequest(BaseModel):
    category: str = Field(default="preference")
    content: str = Field(min_length=1, max_length=240)


class ProactiveSuggestionRequest(BaseModel):
    date: str | None = None
    module: str = Field(default="overview")
    local_time: str = Field(default="12:00")
    force_refresh: bool = Field(default=False)


class ApplyProactivePlanRequest(BaseModel):
    date: str | None = None
    proposed_action: dict[str, Any]


class CreateSleepRequest(BaseModel):
    sleep_date: str | None = None
    bedtime: str = Field(default="23:15", max_length=16)
    wake_time: str = Field(default="07:00", max_length=16)
    duration_min: int = Field(ge=30, le=1200)
    deep_min: int | None = Field(default=None, ge=0, le=600)
    rem_min: int | None = Field(default=None, ge=0, le=600)
    awake_min: int | None = Field(default=None, ge=0, le=300)
    sleep_score: int | None = Field(default=None, ge=1, le=100)
    notes: str = Field(default="", max_length=500)


class UpdateSleepRequest(BaseModel):
    bedtime: str | None = Field(default=None, max_length=16)
    wake_time: str | None = Field(default=None, max_length=16)
    duration_min: int | None = Field(default=None, ge=30, le=1200)
    deep_min: int | None = Field(default=None, ge=0, le=600)
    rem_min: int | None = Field(default=None, ge=0, le=600)
    awake_min: int | None = Field(default=None, ge=0, le=300)
    sleep_score: int | None = Field(default=None, ge=1, le=100)
    notes: str | None = Field(default=None, max_length=500)
