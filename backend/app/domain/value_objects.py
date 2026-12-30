from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class DailyGoals:
    """Immutable daily fitness and nutrition goals for a user."""

    move_goal_kcal: float = 300.0
    exercise_goal_min: int = 30
    stand_goal_hrs: int = 12
    steps_goal: int = 8000
    calorie_goal_kcal: float = 2000.0
    fat_goal_g: float = 65.0
    protein_goal_g: float = 130.0
    carbs_goal_g: float = 230.0
    fiber_goal_g: float = 30.0


@dataclass(frozen=True)
class ActivityRings:
    """Value object encapsulating Apple-style three activity rings."""

    move_kcal: float
    move_goal: float
    exercise_min: int
    exercise_goal: int
    stand_hrs: int
    stand_goal: int

    def move_ratio(self) -> float:
        return round(min(self.move_kcal / max(self.move_goal, 1.0), 1.5), 3)

    def exercise_ratio(self) -> float:
        return round(min(self.exercise_min / max(self.exercise_goal, 1), 1.5), 3)

    def stand_ratio(self) -> float:
        return round(min(self.stand_hrs / max(self.stand_goal, 1), 1.5), 3)

    def to_dict(self) -> dict[str, Any]:
        return {
            "move_kcal": round(self.move_kcal, 1),
            "move_goal": round(self.move_goal, 1),
            "move_ratio": self.move_ratio(),
            "exercise_min": self.exercise_min,
            "exercise_goal": self.exercise_goal,
            "exercise_ratio": self.exercise_ratio(),
            "stand_hrs": self.stand_hrs,
            "stand_goal": self.stand_goal,
            "stand_ratio": self.stand_ratio(),
        }


@dataclass(frozen=True)
class MacroNutrients:
    """Immutable value object for meal or daily nutrition totals."""

    calories_kcal: float = 0.0
    fat_g: float = 0.0
    protein_g: float = 0.0
    carbs_g: float = 0.0
    fiber_g: float = 0.0

    def add(self, other: MacroNutrients) -> MacroNutrients:
        return MacroNutrients(
            calories_kcal=round(self.calories_kcal + other.calories_kcal, 1),
            fat_g=round(self.fat_g + other.fat_g, 1),
            protein_g=round(self.protein_g + other.protein_g, 1),
            carbs_g=round(self.carbs_g + other.carbs_g, 1),
            fiber_g=round(self.fiber_g + other.fiber_g, 1),
        )

    def to_dict(self) -> dict[str, float]:
        return {
            "calories_kcal": round(self.calories_kcal, 1),
            "fat_g": round(self.fat_g, 1),
            "protein_g": round(self.protein_g, 1),
            "carbs_g": round(self.carbs_g, 1),
            "fiber_g": round(self.fiber_g, 1),
        }


@dataclass(frozen=True)
class HeartVitalsSummary:
    """Aggregated heart rate and HRV baseline comparison."""

    latest_bpm: int
    min_bpm: int
    max_bpm: int
    daytime_avg_bpm: int
    daytime_status: str
    latest_hrv_ms: int
    hrv_baseline_ms: int
    hrv_delta_ms: int
    hrv_status: str
    vo2_max: float
    vo2_level: str
    updated_label: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "latest_bpm": self.latest_bpm,
            "min_bpm": self.min_bpm,
            "max_bpm": self.max_bpm,
            "daytime_avg_bpm": self.daytime_avg_bpm,
            "daytime_status": self.daytime_status,
            "latest_hrv_ms": self.latest_hrv_ms,
            "hrv_baseline_ms": self.hrv_baseline_ms,
            "hrv_delta_ms": self.hrv_delta_ms,
            "hrv_status": self.hrv_status,
            "vo2_max": round(self.vo2_max, 1),
            "vo2_level": self.vo2_level,
            "updated_label": self.updated_label,
        }


@dataclass(frozen=True)
class GuardrailResult:
    """Outcome of a safety or sanity check."""

    is_safe: bool
    warning_message: str = ""
    escalation_required: bool = False


@dataclass(frozen=True)
class ToolResult:
    """Structured result emitted by an Agent tool."""

    tool_name: str
    success: bool
    summary: str
    data: dict[str, Any] = field(default_factory=dict)
    pending_action_id: str | None = None
    requires_confirmation: bool = False


@dataclass(frozen=True)
class AgentEvent:
    """Server-Sent Event payload produced by HealthAgent."""

    event_type: str
    payload: dict[str, Any]
