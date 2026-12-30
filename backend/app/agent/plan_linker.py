from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from app.domain.entities import DailyPlanItem, MealLog, WorkoutLog
from app.domain.enums import ModuleType
from app.domain.repositories import (
    BaseLLMProvider,
    BaseMealRepository,
    BasePlanRepository,
    BaseUserRepository,
    BaseWorkoutRepository,
)
from app.domain.services import CalorieEstimator
from app.domain.value_objects import MacroNutrients


class PlanLogLinker:
    """Pure OOP Agent-driven service linking Today's Plan items with Workout/Meal logs bidirectionally."""

    def __init__(
        self,
        llm: BaseLLMProvider,
        plan_repo: BasePlanRepository,
        workout_repo: BaseWorkoutRepository,
        meal_repo: BaseMealRepository,
        user_repo: BaseUserRepository,
        calorie_estimator: CalorieEstimator,
    ) -> None:
        self._llm = llm
        self._plan_repo = plan_repo
        self._workout_repo = workout_repo
        self._meal_repo = meal_repo
        self._user_repo = user_repo
        self._estimator = calorie_estimator

    async def match_and_link_workout(
        self, user_id: UUID, workout: WorkoutLog
    ) -> dict[str, Any] | None:
        plan_date = workout.logged_at.date()
        plans = await self._plan_repo.list_by_date_and_module(user_id, plan_date, ModuleType.FITNESS)
        open_plans = [p for p in plans if not p.is_completed]
        if not open_plans:
            return None

        log_desc = {
            "type": "workout",
            "title": workout.title,
            "category": workout.category,
            "duration_min": workout.duration_min,
            "calories_kcal": workout.calories_kcal,
        }
        matched, reason = await self._semantic_match(log_desc, open_plans)
        if not matched:
            return None

        matched.is_completed = True
        matched.linked_log_id = workout.id
        matched.linked_log_type = "workout"
        await self._plan_repo.update(matched)
        return {"plan_id": str(matched.id), "plan_title": matched.title, "reason": reason}

    async def match_and_link_meal(
        self, user_id: UUID, meal: MealLog
    ) -> dict[str, Any] | None:
        plan_date = meal.logged_at.date()
        plans = await self._plan_repo.list_by_date_and_module(user_id, plan_date, ModuleType.FOOD)
        open_plans = [p for p in plans if not p.is_completed]
        if not open_plans:
            return None

        log_desc = {
            "type": "meal",
            "title": meal.title,
            "meal_type": meal.meal_type,
            "calories_kcal": meal.macros.calories_kcal,
            "protein_g": meal.macros.protein_g,
            "fat_g": meal.macros.fat_g,
            "carbs_g": meal.macros.carbs_g,
            "fiber_g": meal.macros.fiber_g,
        }
        matched, reason = await self._semantic_match(log_desc, open_plans)
        if not matched:
            return None

        matched.is_completed = True
        matched.linked_log_id = meal.id
        matched.linked_log_type = "meal"
        await self._plan_repo.update(matched)
        return {"plan_id": str(matched.id), "plan_title": matched.title, "reason": reason}

    async def toggle_plan_with_sync(self, user_id: UUID, plan_id: UUID) -> DailyPlanItem | None:
        """Toggles plan completion and syncs a corresponding WorkoutLog/MealLog cleanly."""
        item = await self._plan_repo.get_by_id(user_id, plan_id)
        if not item:
            return None

        if not item.is_completed:
            # Checking OFF a plan -> create real log if not already linked
            item.is_completed = True
            if item.linked_log_id is None:
                if item.module == ModuleType.FITNESS:
                    log = await self._create_workout_from_plan(user_id, item)
                    item.linked_log_id = log.id
                    item.linked_log_type = "workout"
                elif item.module == ModuleType.FOOD:
                    log = await self._create_meal_from_plan(user_id, item)
                    item.linked_log_id = log.id
                    item.linked_log_type = "meal"
            return await self._plan_repo.update(item)

        # Unchecking a completed plan -> revert ONLY auto-generated plan_completed logs
        item.is_completed = False
        if item.linked_log_id is not None:
            if item.linked_log_type == "workout":
                existing_w = await self._workout_repo.get_by_id(user_id, item.linked_log_id)
                if existing_w and existing_w.source == "plan_completed":
                    await self._workout_repo.delete(user_id, existing_w.id)
            elif item.linked_log_type == "meal":
                existing_m = await self._meal_repo.get_by_id(user_id, item.linked_log_id)
                if existing_m and any(
                    it.get("source") == "plan_completed" for it in (existing_m.items or [])
                ):
                    await self._meal_repo.delete(user_id, existing_m.id)
            item.linked_log_id = None
            item.linked_log_type = None
        return await self._plan_repo.update(item)

    async def on_log_deleted(self, user_id: UUID, log_id: UUID) -> None:
        await self._plan_repo.unlink_by_log_id(user_id, log_id)

    async def _create_workout_from_plan(self, user_id: UUID, item: DailyPlanItem) -> WorkoutLog:
        user = await self._user_repo.get_by_id(user_id)
        weight_kg = user.profile.weight_kg if (user and user.profile) else 68.0
        category = self._infer_workout_category(f"{item.title} {item.subtitle}")
        unit = item.unit.lower().strip()
        if unit in {"min", "mins", "minute", "minutes", "分钟"}:
            duration_min = max(int(round(item.target_value)), 5)
            kcal = self._estimator.estimate_workout_calories(category, duration_min, weight_kg)
        else:
            kcal = max(float(item.target_value or 90.0), 10.0)
            dur_match = re.search(r"(\d+)\s*(min|分钟)", f"{item.title} {item.subtitle}", flags=re.IGNORECASE)
            duration_min = int(dur_match.group(1)) if dur_match else max(int(round(kcal / 5.0)), 10)

        workout = WorkoutLog.create(
            user_id=user_id,
            title=item.title,
            category=category,
            duration_min=duration_min,
            calories_kcal=kcal,
            source="plan_completed",
            logged_at=datetime.now(timezone.utc),
        )
        return await self._workout_repo.create(workout)

    async def _create_meal_from_plan(self, user_id: UUID, item: DailyPlanItem) -> MealLog:
        kcal = max(float(item.target_value or 450.0), 50.0)
        # Balanced default split: 25% protein, 30% fat, 45% carbs
        protein_g = round((kcal * 0.25) / 4.0, 1)
        fat_g = round((kcal * 0.30) / 9.0, 1)
        carbs_g = round((kcal * 0.45) / 4.0, 1)
        fiber_g = round(max(kcal / 70.0, 4.0), 1)
        meal_type = self._infer_meal_type(f"{item.title} {item.subtitle}")

        meal = MealLog.create(
            user_id=user_id,
            title=item.title,
            meal_type=meal_type,
            macros=MacroNutrients(
                calories_kcal=kcal,
                protein_g=protein_g,
                fat_g=fat_g,
                carbs_g=carbs_g,
                fiber_g=fiber_g,
            ),
            items=[{"name": item.title, "source": "plan_completed", "kcal": kcal}],
            logged_at=datetime.now(timezone.utc),
        )
        return await self._meal_repo.create(meal)

    async def _semantic_match(
        self, log_desc: dict[str, Any], open_plans: list[DailyPlanItem]
    ) -> tuple[DailyPlanItem | None, str]:
        candidates = [
            {
                "id": str(p.id),
                "title": p.title,
                "subtitle": p.subtitle,
                "target": f"{p.target_value} {p.unit}".strip(),
            }
            for p in open_plans
        ]

        if self._llm.is_live:
            try:
                system_prompt = (
                    "You are a semantic health plan matcher. Decide whether the newly logged workout or meal "
                    "fulfills ONE of the user's open Today's Plan items. "
                    "Be smart about semantic equivalence (e.g., steamed fish + broccoli fulfills 'Light Fiber Dinner'; "
                    "foam rolling or yoga fulfills 'Evening Mobility'), but return null if it clearly does NOT fulfill "
                    "any open plan (e.g., bubble tea or snacks do NOT fulfill a healthy dinner plan). "
                    'Return STRICT JSON: {"matched_plan_id": "<exact id or null>", "reason": "<short reason>"}'
                )
                user_prompt = (
                    f"Logged Record: {json.dumps(log_desc, ensure_ascii=False)}\n"
                    f"Open Plans: {json.dumps(candidates, ensure_ascii=False)}"
                )
                res = await self._llm.complete_json(system_prompt, user_prompt)
                matched_id = res.get("matched_plan_id")
                reason = str(res.get("reason") or "")
                if matched_id:
                    for p in open_plans:
                        if str(p.id) == str(matched_id):
                            return p, reason
                return None, ""
            except Exception:
                pass

        # Deterministic fallback for offline/mock mode
        log_text = f"{log_desc.get('title', '')} {log_desc.get('category', '')} {log_desc.get('meal_type', '')}".lower()
        for p in open_plans:
            plan_text = f"{p.title} {p.subtitle}".lower()
            for kw in ("walk", "run", "stretch", "mobility", "yoga", "breakfast", "lunch", "dinner", "散步", "快走", "拉伸", "瑜伽", "早餐", "午餐", "晚餐"):
                if kw in log_text and kw in plan_text:
                    return p, f"Matched '{p.title}'"
        return None, ""

    @staticmethod
    def _infer_workout_category(text: str) -> str:
        t = text.lower()
        if any(k in t for k in ("run", "jog", "跑")):
            return "run"
        if any(k in t for k in ("stretch", "mobility", "yoga", "拉伸", "瑜伽", "恢复")):
            return "stretch"
        if any(k in t for k in ("cycle", "bike", "骑")):
            return "cycling"
        return "walk"

    @staticmethod
    def _infer_meal_type(text: str) -> str:
        t = text.lower()
        if any(k in t for k in ("breakfast", "早")):
            return "breakfast"
        if any(k in t for k in ("lunch", "午")):
            return "lunch"
        if any(k in t for k in ("dinner", "晚")):
            return "dinner"
        return "meal"
