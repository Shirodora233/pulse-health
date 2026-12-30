from __future__ import annotations

from abc import ABC, abstractmethod
from collections import defaultdict
from datetime import date, timedelta
from statistics import mean
from typing import Any
from uuid import UUID

from app.domain.entities import PendingAction
from app.domain.enums import ActionType, MemoryCategory, MetricType, ModuleType
from app.domain.repositories import (
    BaseMealRepository,
    BasePendingActionRepository,
    BasePlanRepository,
    BaseSleepRepository,
    BaseUserRepository,
    BaseVitalRepository,
    BaseWorkoutRepository,
)
from app.domain.services import (
    AnomalyDetector,
    CalorieEstimator,
    NutritionBalanceEvaluator,
    RingProgressCalculator,
)
from app.domain.value_objects import DailyGoals, ToolResult


class BaseTool(ABC):
    """Abstract base class for all Agent tools."""

    name: str
    description: str
    requires_confirmation: bool = False

    def openai_schema(self) -> dict[str, Any] | None:
        return None

    @abstractmethod
    async def execute(self, user_id: UUID, session_id: UUID, args: dict[str, Any]) -> ToolResult: ...


class LogWorkoutTool(BaseTool):
    """Queues a workout log as a PendingAction (HITL) with estimated calories."""

    name: str = "log_workout"
    description: str = "Queue a workout activity for user confirmation before saving."
    requires_confirmation: bool = True

    def openai_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": "Queue a user's workout or physical activity for confirmation before logging.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string", "description": "Short workout title in user's language"},
                        "category": {
                            "type": "string",
                            "enum": ["walk", "brisk_walk", "run", "cycling", "yoga", "stretch", "recovery", "strength", "hiit", "swim"],
                        },
                        "duration_min": {"type": "integer", "description": "Duration in minutes"},
                        "calories_kcal": {"type": "number", "description": "Optional estimated active calories burned"},
                        "distance_km": {"type": "number", "description": "Optional distance in km"},
                    },
                    "required": ["title", "category", "duration_min"],
                },
            },
        }

    def __init__(
        self,
        user_repo: BaseUserRepository,
        action_repo: BasePendingActionRepository,
        calorie_estimator: CalorieEstimator,
    ) -> None:
        self._user_repo = user_repo
        self._action_repo = action_repo
        self._estimator = calorie_estimator

    async def execute(self, user_id: UUID, session_id: UUID, args: dict[str, Any]) -> ToolResult:
        user = await self._user_repo.get_by_id(user_id)
        weight_kg = user.profile.weight_kg if (user and user.profile) else 68.0
        duration_min = int(args.get("duration_min", 20))
        category = str(args.get("category", "walk"))
        title = str(args.get("title", "Evening Walk"))
        calories = float(
            args.get(
                "calories_kcal",
                self._estimator.estimate_workout_calories(category, duration_min, weight_kg),
            )
        )
        payload = {
            "title": title,
            "category": category,
            "duration_min": duration_min,
            "calories_kcal": round(calories, 1),
            "distance_km": args.get("distance_km"),
            "avg_bpm": args.get("avg_bpm"),
        }
        action = PendingAction.create(
            user_id=user_id,
            session_id=session_id,
            action_type=ActionType.LOG_WORKOUT,
            payload=payload,
        )
        await self._action_repo.create(action)
        return ToolResult(
            tool_name=self.name,
            success=True,
            summary=f"{title} · {duration_min} min (+{int(round(calories))} kcal)",
            data=payload,
            pending_action_id=str(action.id),
            requires_confirmation=True,
        )


class LogMealTool(BaseTool):
    """Queues a meal log (text or vision-estimated) as a PendingAction (HITL)."""

    name: str = "log_meal"
    description: str = "Queue a meal intake record with macros for user confirmation."
    requires_confirmation: bool = True

    def openai_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": "Queue a meal or food item with estimated calories and macros for user confirmation.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string", "description": "Meal title in user's language"},
                        "meal_type": {"type": "string", "enum": ["breakfast", "lunch", "dinner", "snack", "meal"]},
                        "calories_kcal": {"type": "number"},
                        "protein_g": {"type": "number"},
                        "fat_g": {"type": "number"},
                        "carbs_g": {"type": "number"},
                        "fiber_g": {"type": "number"},
                    },
                    "required": ["title", "calories_kcal", "protein_g", "fat_g", "carbs_g"],
                },
            },
        }

    def __init__(self, action_repo: BasePendingActionRepository) -> None:
        self._action_repo = action_repo

    async def execute(self, user_id: UUID, session_id: UUID, args: dict[str, Any]) -> ToolResult:
        payload = {
            "title": str(args.get("title", "Balanced Meal")),
            "meal_type": str(args.get("meal_type", "meal")),
            "calories_kcal": round(float(args.get("calories_kcal", 450.0)), 1),
            "protein_g": round(float(args.get("protein_g", 28.0)), 1),
            "fat_g": round(float(args.get("fat_g", 15.0)), 1),
            "carbs_g": round(float(args.get("carbs_g", 48.0)), 1),
            "fiber_g": round(float(args.get("fiber_g", 7.0)), 1),
            "image_url": args.get("image_url"),
            "items": args.get("items", []),
        }
        action = PendingAction.create(
            user_id=user_id,
            session_id=session_id,
            action_type=ActionType.LOG_MEAL,
            payload=payload,
        )
        await self._action_repo.create(action)
        return ToolResult(
            tool_name=self.name,
            success=True,
            summary=f"{payload['title']} · {int(payload['calories_kcal'])} kcal",
            data=payload,
            pending_action_id=str(action.id),
            requires_confirmation=True,
        )


class LogSleepTool(BaseTool):
    """Queues a nightly sleep record as a PendingAction (HITL)."""

    name: str = "log_sleep"
    description: str = "Queue a sleep record (bedtime, wake time, duration, optional stages) for user confirmation."
    requires_confirmation: bool = True

    def openai_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": "Queue a user's sleep record for confirmation before saving.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "sleep_date": {"type": "string", "description": "ISO date YYYY-MM-DD (defaults to today)"},
                        "bedtime": {"type": "string", "description": "HH:MM bedtime (e.g. 23:30)"},
                        "wake_time": {"type": "string", "description": "HH:MM wake time (e.g. 07:15)"},
                        "duration_min": {"type": "integer", "description": "Total sleep duration in minutes"},
                        "deep_min": {"type": "integer", "description": "Optional deep sleep minutes"},
                        "rem_min": {"type": "integer", "description": "Optional REM sleep minutes"},
                        "awake_min": {"type": "integer", "description": "Optional awake minutes"},
                        "notes": {"type": "string", "description": "Optional sleep quality notes"},
                    },
                    "required": ["duration_min"],
                },
            },
        }

    def __init__(self, action_repo: BasePendingActionRepository) -> None:
        self._action_repo = action_repo

    async def execute(self, user_id: UUID, session_id: UUID, args: dict[str, Any]) -> ToolResult:
        dur = max(int(args.get("duration_min", 450)), 30)
        bedtime = str(args.get("bedtime") or "23:15")
        wake_time = str(args.get("wake_time") or "07:00")
        hrs = dur // 60
        mins = dur % 60
        payload = {
            "title": f"{bedtime} – {wake_time} ({hrs}h {mins}m)",
            "sleep_date": str(args.get("sleep_date") or date.today().isoformat()),
            "bedtime": bedtime,
            "wake_time": wake_time,
            "duration_min": dur,
            "deep_min": args.get("deep_min"),
            "rem_min": args.get("rem_min"),
            "awake_min": args.get("awake_min"),
            "notes": str(args.get("notes") or ""),
        }
        action = PendingAction.create(
            user_id=user_id,
            session_id=session_id,
            action_type=ActionType.LOG_SLEEP,
            payload=payload,
        )
        await self._action_repo.create(action)
        return ToolResult(
            tool_name=self.name,
            success=True,
            summary=f"Sleep · {hrs}h {mins}m ({bedtime}–{wake_time})",
            data=payload,
            pending_action_id=str(action.id),
            requires_confirmation=True,
        )


class GetRecentSleepTool(BaseTool):
    """Read-only tool allowing the Agent to query nightly sleep logs and stage trends."""

    name: str = "get_recent_sleep"
    description: str = "Fetch nightly sleep logs (score, duration, deep/REM/light/awake) over the past N days."
    requires_confirmation: bool = False

    def __init__(self, sleep_repo: BaseSleepRepository) -> None:
        self._sleep_repo = sleep_repo

    def openai_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": "Query the user's nightly sleep records and stages over the last N days.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "days": {
                            "type": "integer",
                            "description": "Number of nights to look back (1 to 30, default 7)",
                        }
                    },
                },
            },
        }

    async def execute(self, user_id: UUID, session_id: UUID, args: dict[str, Any]) -> ToolResult:
        days = max(1, min(int(args.get("days", 7)), 30))
        end = date.today()
        start = end - timedelta(days=days - 1)
        logs = await self._sleep_repo.list_by_range(user_id, start, end)
        items = [
            {
                "date": s.sleep_date.isoformat(),
                "bedtime": s.bedtime,
                "wake_time": s.wake_time,
                "duration_min": s.duration_min,
                "sleep_score": s.sleep_score,
                "deep_min": s.deep_min,
                "rem_min": s.rem_min,
                "light_min": s.light_min,
                "awake_min": s.awake_min,
                "efficiency_pct": s.efficiency_pct(),
                "notes": s.notes,
            }
            for s in logs
        ]
        return ToolResult(
            tool_name=self.name,
            success=True,
            summary=f"Found {len(items)} sleep records in the last {days} days.",
            data={"days": days, "count": len(items), "sleep_logs": items},
        )


class QueryHealthContextTool(BaseTool):
    """Read-only tool retrieving live rings, heart/HRV, meals, and plans."""

    name: str = "query_health_context"
    description: str = "Read today's rings, vitals, nutrition totals, and plans."
    requires_confirmation: bool = False

    def __init__(
        self,
        user_repo: BaseUserRepository,
        vital_repo: BaseVitalRepository,
        workout_repo: BaseWorkoutRepository,
        meal_repo: BaseMealRepository,
        plan_repo: BasePlanRepository,
        ring_calc: RingProgressCalculator,
        nutrition_eval: NutritionBalanceEvaluator,
        anomaly_detector: AnomalyDetector,
        sleep_repo: BaseSleepRepository | None = None,
    ) -> None:
        self._user_repo = user_repo
        self._vital_repo = vital_repo
        self._workout_repo = workout_repo
        self._meal_repo = meal_repo
        self._plan_repo = plan_repo
        self._ring_calc = ring_calc
        self._nutrition_eval = nutrition_eval
        self._anomaly_detector = anomaly_detector
        self._sleep_repo = sleep_repo

    async def execute(self, user_id: UUID, session_id: UUID, args: dict[str, Any]) -> ToolResult:
        target = date.today()
        user = await self._user_repo.get_by_id(user_id)
        goals = user.profile.goals if (user and user.profile) else DailyGoals()
        day_vitals = await self._vital_repo.list_by_date(user_id, target)
        baseline_vitals = await self._vital_repo.list_by_range(user_id, target - timedelta(days=7), target - timedelta(days=1))
        workouts = await self._workout_repo.list_by_date(user_id, target)
        meals = await self._meal_repo.list_by_date(user_id, target)
        fitness_plans = await self._plan_repo.list_by_date_and_module(user_id, target, ModuleType.FITNESS)
        food_plans = await self._plan_repo.list_by_date_and_module(user_id, target, ModuleType.FOOD)
        sleep_plans = await self._plan_repo.list_by_date_and_module(user_id, target, ModuleType.SLEEP)
        today_sleep = await self._sleep_repo.get_by_date(user_id, target) if self._sleep_repo else None

        rings, steps = self._ring_calc.calculate(workouts, day_vitals, goals)
        macros = self._nutrition_eval.aggregate(meals)
        heart = self._anomaly_detector.build_heart_summary(day_vitals, baseline_vitals)
        hr_samples = sorted(
            [v for v in day_vitals if v.metric_type == MetricType.HEART_RATE],
            key=lambda x: x.recorded_at,
        )
        today_heart_samples = [
            {
                "time": (v.recorded_at + timedelta(hours=8)).strftime("%H:%M"),
                "bpm": int(round(v.value)),
            }
            for v in hr_samples
        ]

        data = {
            "date": target.isoformat(),
            "display_name": user.display_name if user else "User",
            "rings": rings.to_dict(),
            "steps": steps,
            "macros": macros.to_dict(),
            "calorie_goal": goals.calorie_goal_kcal,
            "heart": heart.to_dict(),
            "today_heart_samples": today_heart_samples,
            "today_sleep": (
                {
                    "bedtime": today_sleep.bedtime,
                    "wake_time": today_sleep.wake_time,
                    "duration_min": today_sleep.duration_min,
                    "sleep_score": today_sleep.sleep_score,
                    "deep_min": today_sleep.deep_min,
                    "rem_min": today_sleep.rem_min,
                    "light_min": today_sleep.light_min,
                    "awake_min": today_sleep.awake_min,
                    "efficiency_pct": today_sleep.efficiency_pct(),
                }
                if today_sleep
                else None
            ),
            "workout_count": len(workouts),
            "meal_count": len(meals),
            "fitness_plans_done": sum(1 for p in fitness_plans if p.is_completed),
            "fitness_plans_total": len(fitness_plans),
            "food_plans_done": sum(1 for p in food_plans if p.is_completed),
            "food_plans_total": len(food_plans),
            "today_plans": {
                "fitness": [
                    {
                        "id": str(p.id),
                        "title": p.title,
                        "subtitle": p.subtitle,
                        "target_value": p.target_value,
                        "unit": p.unit,
                        "is_completed": p.is_completed,
                    }
                    for p in fitness_plans
                ],
                "food": [
                    {
                        "id": str(p.id),
                        "title": p.title,
                        "subtitle": p.subtitle,
                        "target_value": p.target_value,
                        "unit": p.unit,
                        "is_completed": p.is_completed,
                    }
                    for p in food_plans
                ],
                "sleep": [
                    {
                        "id": str(p.id),
                        "title": p.title,
                        "subtitle": p.subtitle,
                        "target_value": p.target_value,
                        "unit": p.unit,
                        "is_completed": p.is_completed,
                    }
                    for p in sleep_plans
                ],
            },
        }
        return ToolResult(
            tool_name=self.name,
            success=True,
            summary="Loaded live daily health context.",
            data=data,
        )


class UpdateDailyPlanTool(BaseTool):
    """Queues a Today's Plan add/replace/toggle/delete as a PendingAction (HITL)."""

    name: str = "update_daily_plan"
    description: str = "Propose adding, replacing, toggling completion, or deleting a Today's Plan item for user confirmation."
    requires_confirmation: bool = True

    def openai_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": (
                    "Propose a Today's Plan change for user confirmation: "
                    "add a new plan item, replace an existing plan item (provide plan_id or target_title), "
                    "toggle completion status, or delete an item."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "operation": {
                            "type": "string",
                            "enum": ["add", "replace", "toggle", "delete"],
                            "description": "Type of plan change (default: add)",
                        },
                        "module": {"type": "string", "enum": ["fitness", "food", "sleep"]},
                        "plan_date": {
                            "type": "string",
                            "description": "ISO date YYYY-MM-DD (defaults to today)",
                        },
                        "plan_id": {
                            "type": "string",
                            "description": "Existing plan item ID from today_plans when replacing/toggling/deleting",
                        },
                        "target_title": {
                            "type": "string",
                            "description": "Existing plan title to match if plan_id is omitted",
                        },
                        "title": {"type": "string", "description": "Plan title (for add/replace)"},
                        "subtitle": {"type": "string", "description": "Short detail (e.g. '20 min · Low impact')"},
                        "target_value": {"type": "number", "description": "Numeric target (e.g. 20 or 450)"},
                        "unit": {"type": "string", "description": "Unit (e.g. 'min', 'cal', 'kcal')"},
                    },
                    "required": ["operation", "module"],
                },
            },
        }

    def __init__(self, action_repo: BasePendingActionRepository) -> None:
        self._action_repo = action_repo

    async def execute(self, user_id: UUID, session_id: UUID, args: dict[str, Any]) -> ToolResult:
        operation = str(args.get("operation", "add")).lower()
        if operation not in {"add", "replace", "toggle", "delete"}:
            operation = "add"
        title = str(args.get("title") or args.get("target_title") or "Plan Item")
        payload = {
            "operation": operation,
            "module": str(args.get("module", ModuleType.FITNESS.value)),
            "plan_date": str(args.get("plan_date", date.today().isoformat())),
            "plan_id": args.get("plan_id"),
            "target_title": args.get("target_title"),
            "title": title,
            "subtitle": str(args.get("subtitle", "")),
            "target_value": float(args.get("target_value", 0)),
            "unit": str(args.get("unit", "")),
        }
        action = PendingAction.create(
            user_id=user_id,
            session_id=session_id,
            action_type=ActionType.UPDATE_PLAN,
            payload=payload,
        )
        await self._action_repo.create(action)
        return ToolResult(
            tool_name=self.name,
            success=True,
            summary=f"[{operation}] {title}",
            data=payload,
            pending_action_id=str(action.id),
            requires_confirmation=True,
        )


class GetDailyPlansTool(BaseTool):
    """Read-only tool allowing the Agent to query daily plans across recent or upcoming days."""

    name: str = "get_daily_plans"
    description: str = "Fetch daily fitness and food plan items over the past/upcoming N days."
    requires_confirmation: bool = False

    def __init__(self, plan_repo: BasePlanRepository) -> None:
        self._plan_repo = plan_repo

    def openai_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": "Query the user's scheduled fitness and food plans for today or across recent/upcoming days.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "days": {
                            "type": "integer",
                            "description": "Number of days to look back (1 to 14, default 7)",
                        },
                        "module": {
                            "type": "string",
                            "enum": ["all", "fitness", "food"],
                            "description": "Filter by module (default all)",
                        },
                    },
                },
            },
        }

    async def execute(self, user_id: UUID, session_id: UUID, args: dict[str, Any]) -> ToolResult:
        days = max(1, min(int(args.get("days", 7)), 14))
        mod_filter = str(args.get("module", "all")).lower()
        end = date.today() + timedelta(days=3)
        start = date.today() - timedelta(days=days - 1)
        plans = await self._plan_repo.list_by_range(user_id, start, end)
        items = [
            {
                "id": str(p.id),
                "plan_date": p.plan_date.isoformat(),
                "module": p.module.value,
                "title": p.title,
                "subtitle": p.subtitle,
                "target_value": p.target_value,
                "unit": p.unit,
                "is_completed": p.is_completed,
            }
            for p in plans
            if mod_filter == "all" or p.module.value == mod_filter
        ]
        return ToolResult(
            tool_name=self.name,
            success=True,
            summary=f"Found {len(items)} plan items.",
            data={"days": days, "module": mod_filter, "count": len(items), "plans": items},
        )


class GetRecentWorkoutsTool(BaseTool):
    """Read-only tool allowing the Agent to query detailed workout history over recent days."""

    name: str = "get_recent_workouts"
    description: str = "Fetch detailed workout logs over the past N days (1-30)."
    requires_confirmation: bool = False

    def __init__(self, workout_repo: BaseWorkoutRepository) -> None:
        self._workout_repo = workout_repo

    def openai_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": "Query the user's detailed workout history for the last N days (e.g. specific sessions, durations, calories, distances).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "days": {
                            "type": "integer",
                            "description": "Number of days to look back (1 to 30, default 7)",
                        }
                    },
                },
            },
        }

    async def execute(self, user_id: UUID, session_id: UUID, args: dict[str, Any]) -> ToolResult:
        days = max(1, min(int(args.get("days", 7)), 30))
        end = date.today()
        start = end - timedelta(days=days - 1)
        workouts = await self._workout_repo.list_by_range(user_id, start, end)
        items = [
            {
                "date": w.logged_at.date().isoformat(),
                "title": w.title,
                "category": w.category,
                "duration_min": w.duration_min,
                "calories_kcal": w.calories_kcal,
                "distance_km": w.distance_km,
                "avg_bpm": w.avg_bpm,
            }
            for w in workouts
        ]
        return ToolResult(
            tool_name=self.name,
            success=True,
            summary=f"Found {len(items)} workouts in the last {days} days.",
            data={"days": days, "count": len(items), "workouts": items},
        )


class GetRecentMealsTool(BaseTool):
    """Read-only tool allowing the Agent to query detailed meal logs and daily calorie totals."""

    name: str = "get_recent_meals"
    description: str = "Fetch detailed meal logs and daily macro totals over the past N days (1-30)."
    requires_confirmation: bool = False

    def __init__(self, meal_repo: BaseMealRepository) -> None:
        self._meal_repo = meal_repo

    def openai_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": "Query the user's detailed meal records and daily nutrition totals for the last N days.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "days": {
                            "type": "integer",
                            "description": "Number of days to look back (1 to 30, default 7)",
                        }
                    },
                },
            },
        }

    async def execute(self, user_id: UUID, session_id: UUID, args: dict[str, Any]) -> ToolResult:
        days = max(1, min(int(args.get("days", 7)), 30))
        end = date.today()
        start = end - timedelta(days=days - 1)
        meals = await self._meal_repo.list_by_range(user_id, start, end)
        daily_kcal: dict[str, float] = defaultdict(float)
        items = []
        for m in meals:
            day_key = m.logged_at.date().isoformat()
            daily_kcal[day_key] = round(daily_kcal[day_key] + m.macros.calories_kcal, 1)
            items.append(
                {
                    "date": day_key,
                    "title": m.title,
                    "meal_type": m.meal_type,
                    "calories_kcal": m.macros.calories_kcal,
                    "protein_g": m.macros.protein_g,
                    "fat_g": m.macros.fat_g,
                    "carbs_g": m.macros.carbs_g,
                    "fiber_g": m.macros.fiber_g,
                }
            )
        return ToolResult(
            tool_name=self.name,
            success=True,
            summary=f"Found {len(items)} meals in the last {days} days.",
            data={
                "days": days,
                "count": len(items),
                "daily_calories": dict(sorted(daily_kcal.items())),
                "meals": items,
            },
        )


class GetVitalsTrendTool(BaseTool):
    """Read-only tool allowing the Agent to query multi-day biometric trends."""

    name: str = "get_vitals_trend"
    description: str = "Fetch daily min/avg/max trend for a biometric metric over the past N days."
    requires_confirmation: bool = False

    def __init__(self, vital_repo: BaseVitalRepository) -> None:
        self._vital_repo = vital_repo

    def openai_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": "Query multi-day daily trend (min, avg, max) for HRV, heart rate, steps, VO2 max, sleep score, or readiness score.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "metric_type": {
                            "type": "string",
                            "enum": ["hrv", "heart_rate", "steps", "vo2_max", "sleep_score", "readiness_score"],
                        },
                        "days": {
                            "type": "integer",
                            "description": "Number of days to look back (1 to 30, default 7)",
                        },
                    },
                    "required": ["metric_type"],
                },
            },
        }

    async def execute(self, user_id: UUID, session_id: UUID, args: dict[str, Any]) -> ToolResult:
        metric_raw = str(args.get("metric_type", "hrv")).lower()
        metric = MetricType(metric_raw) if metric_raw in {m.value for m in MetricType} else MetricType.HRV
        days = max(1, min(int(args.get("days", 7)), 30))
        end = date.today()
        start = end - timedelta(days=days - 1)
        records = await self._vital_repo.list_by_range(user_id, start, end)

        grouped: dict[str, list[float]] = defaultdict(list)
        unit = ""
        for r in records:
            if r.metric_type == metric:
                grouped[r.recorded_at.date().isoformat()].append(r.value)
                unit = r.unit

        trend = [
            {
                "date": d,
                "min": round(min(vals), 1),
                "avg": round(mean(vals), 1),
                "max": round(max(vals), 1),
            }
            for d, vals in sorted(grouped.items())
        ]
        intraday_samples = (
            [
                {
                    "time": (r.recorded_at + timedelta(hours=8)).strftime("%H:%M"),
                    "value": round(r.value, 1),
                }
                for r in records
                if r.metric_type == metric
            ]
            if days == 1
            else []
        )
        return ToolResult(
            tool_name=self.name,
            success=True,
            summary=f"Loaded {len(trend)} daily points for {metric.value}.",
            data={
                "metric_type": metric.value,
                "unit": unit,
                "days": days,
                "trend": trend,
                "intraday_samples": intraday_samples,
            },
        )


class ToolRegistry:
    """Registry storing and dispatching BaseTool implementations."""

    def __init__(self, tools: list[BaseTool]) -> None:
        self._tools: dict[str, BaseTool] = {tool.name: tool for tool in tools}

    def get(self, name: str) -> BaseTool:
        tool = self._tools.get(name)
        if not tool:
            raise ValueError(f"Unknown agent tool: {name}")
        return tool

    def list_names(self) -> list[str]:
        return list(self._tools.keys())

    def openai_schemas(self) -> list[dict[str, Any]]:
        schemas: list[dict[str, Any]] = []
        for tool in self._tools.values():
            schema = tool.openai_schema()
            if schema:
                schemas.append(schema)
        return schemas
