from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from app.domain.entities import DailyPlanItem
from app.domain.enums import MetricType, ModuleType
from app.domain.repositories import (
    BaseLLMProvider,
    BaseMealRepository,
    BaseMemoryRepository,
    BasePlanRepository,
    BaseUserRepository,
    BaseVitalRepository,
    BaseWorkoutRepository,
)
from app.domain.services import (
    AnomalyDetector,
    NutritionBalanceEvaluator,
    RingProgressCalculator,
)
from app.domain.value_objects import DailyGoals


class ProactivePlanAdvisor:
    """Pure OOP Agent-driven advisor that perceives live state, time, and plans to propose adjustments."""

    def __init__(
        self,
        llm: BaseLLMProvider,
        user_repo: BaseUserRepository,
        vital_repo: BaseVitalRepository,
        workout_repo: BaseWorkoutRepository,
        meal_repo: BaseMealRepository,
        plan_repo: BasePlanRepository,
        memory_repo: BaseMemoryRepository,
        ring_calc: RingProgressCalculator,
        nutrition_eval: NutritionBalanceEvaluator,
        anomaly_detector: AnomalyDetector,
    ) -> None:
        self._llm = llm
        self._user_repo = user_repo
        self._vital_repo = vital_repo
        self._workout_repo = workout_repo
        self._meal_repo = meal_repo
        self._plan_repo = plan_repo
        self._memory_repo = memory_repo
        self._ring_calc = ring_calc
        self._nutrition_eval = nutrition_eval
        self._anomaly = anomaly_detector
        # In-memory cache keyed by (user_id, date, module, data_hash)
        self._cache: dict[str, dict[str, Any]] = {}

    async def evaluate(
        self,
        user_id: UUID,
        target_date: date,
        active_module: str,
        local_time_str: str,
        locale: str = "zh-CN",
        force_refresh: bool = False,
    ) -> dict[str, Any]:
        user = await self._user_repo.get_by_id(user_id)
        goals = user.profile.goals if (user and user.profile) else DailyGoals()
        day_vitals = await self._vital_repo.list_by_date(user_id, target_date)
        baseline_vitals = await self._vital_repo.list_by_range(
            user_id, target_date - timedelta(days=7), target_date - timedelta(days=1)
        )
        workouts = await self._workout_repo.list_by_date(user_id, target_date)
        meals = await self._meal_repo.list_by_date(user_id, target_date)
        fitness_plans = await self._plan_repo.list_by_date_and_module(user_id, target_date, ModuleType.FITNESS)
        food_plans = await self._plan_repo.list_by_date_and_module(user_id, target_date, ModuleType.FOOD)
        memories = await self._memory_repo.list_all(user_id)

        rings, steps = self._ring_calc.calculate(workouts, day_vitals, goals)
        macros = self._nutrition_eval.aggregate(meals)
        heart = self._anomaly.build_heart_summary(day_vitals, baseline_vitals)

        sleep_vals = [v.value for v in day_vitals if v.metric_type == MetricType.SLEEP_SCORE]
        readiness_vals = [v.value for v in day_vitals if v.metric_type == MetricType.READINESS_SCORE]
        sleep_score = int(round(sleep_vals[-1])) if sleep_vals else 74
        readiness_score = int(round(readiness_vals[-1])) if readiness_vals else 7

        snapshot = {
            "date": target_date.isoformat(),
            "local_time": local_time_str,
            "active_screen": active_module,
            "sleep_score": sleep_score,
            "readiness_score": readiness_score,
            "heart": heart.to_dict(),
            "rings": rings.to_dict(),
            "steps": steps,
            "steps_goal": goals.steps_goal,
            "macros": macros.to_dict(),
            "calorie_goal": goals.calorie_goal_kcal,
            "protein_goal_g": goals.protein_goal_g,
            "fitness_plans": [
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
            "food_plans": [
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
            "memories": [f"[{m.category.value}] {m.content}" for m in memories[:8]],
        }

        # Hour bucket (2-hour window) + data fingerprint so same state isn't re-queried on every tab switch
        hour_bucket = local_time_str[:2] if len(local_time_str) >= 2 else "12"
        fp_src = json.dumps(
            {
                "date": target_date.isoformat(),
                "hour_bucket": hour_bucket,
                "locale": locale,
                "sleep": sleep_score,
                "hrv": heart.latest_hrv_ms,
                "move": round(rings.move_kcal),
                "ex": rings.exercise_min,
                "kcal_in": round(macros.calories_kcal),
                "f_plans": [(p.title, p.is_completed) for p in fitness_plans],
                "d_plans": [(p.title, p.is_completed) for p in food_plans],
            },
            sort_keys=True,
            ensure_ascii=False,
        )
        suggestion_id = hashlib.sha256(fp_src.encode("utf-8")).hexdigest()[:16]
        cache_key = f"{user_id}:{suggestion_id}"

        if not force_refresh and cache_key in self._cache:
            return self._cache[cache_key]

        if not self._llm.is_live:
            fallback = self._mock_fallback(suggestion_id, snapshot, locale)
            self._cache[cache_key] = fallback
            return fallback

        lang = "English" if locale.startswith("en") else "Simplified Chinese (简体中文)"
        system_prompt = (
            f"You are Pulse Health's proactive AI coach. Respond in {lang}. "
            "Observe the user's current local time, sleep/readiness/HRV vitals, activity rings, nutrition progress, "
            "long-term memories, and Today's Plan lists. "
            "AUTONOMOUSLY decide whether you should pop up a gentle, high-value proactive plan suggestion card right now.\n"
            "Examples of great proactive moments (use your judgment, do not force if nothing is useful):\n"
            "- Poor sleep / low HRV / low readiness: suggest lowering the intensity of an uncompleted workout plan (operation='replace') or adding a gentle recovery stretch.\n"
            "- Morning with sparse or missing plans: suggest a fresh Today's Plan item (operation='add').\n"
            "- Afternoon / evening with uncompleted plans or nutrition/exercise gaps: gently remind what's still open, or suggest a lighter alternative (operation='replace' or 'add' or 'none').\n"
            "- If the user already completed everything and vitals are great, set should_propose=false.\n"
            "Return STRICT JSON with exact keys:\n"
            '{"should_propose": true|false, "badge": "2-4 word tag", "title": "short headline (max 18 chars in zh)", '
            '"reason": "1-2 concise warm sentences referencing real numbers", "cta_label": "short action button label", '
            '"proposed_action": {"operation": "add|replace|toggle|delete|none", "module": "fitness|food", '
            '"plan_id": "exact existing plan id if replace/toggle/delete else null", '
            '"target_title": "existing title if replacing else null", '
            '"title": "new plan title", "subtitle": "short detail", "target_value": 15, "unit": "min|cal|kcal"}}'
        )
        user_prompt = f"Live User Context:\n{json.dumps(snapshot, ensure_ascii=False)}"

        try:
            res = await self._llm.complete_json(system_prompt, user_prompt)
            should_propose = bool(res.get("should_propose", False))
            out = {
                "suggestion_id": suggestion_id,
                "should_propose": should_propose,
                "badge": str(res.get("badge") or ("AI 计划建议" if not locale.startswith("en") else "Plan Suggestion"))[:24],
                "title": str(res.get("title") or "").strip()[:60],
                "reason": str(res.get("reason") or "").strip()[:240],
                "cta_label": str(res.get("cta_label") or ("采纳建议" if not locale.startswith("en") else "Apply Plan"))[:24],
                "proposed_action": res.get("proposed_action") or {"operation": "none"},
            }
            if not out["title"] or not out["reason"]:
                out["should_propose"] = False
            self._cache[cache_key] = out
            return out
        except Exception:
            fallback = self._mock_fallback(suggestion_id, snapshot, locale)
            return fallback

    async def apply_proposed_action(
        self, user_id: UUID, target_date: date, action_payload: dict[str, Any]
    ) -> dict[str, Any]:
        """Executes a user-accepted proactive plan suggestion cleanly."""
        op = str(action_payload.get("operation", "none")).lower()
        if op == "none":
            return {"applied": False, "operation": "none"}

        mod_raw = str(action_payload.get("module", "fitness")).lower()
        mod = ModuleType.FOOD if mod_raw == "food" else ModuleType.FITNESS
        existing = await self._plan_repo.list_by_date_and_module(user_id, target_date, mod)
        target_id = str(action_payload.get("plan_id") or "").strip()
        target_title = str(action_payload.get("target_title") or "").strip().lower()

        def _matches(item: DailyPlanItem) -> bool:
            if target_id and str(item.id) == target_id:
                return True
            if target_title and target_title in item.title.lower():
                return True
            return False

        if op == "replace":
            replaced = False
            updated_list: list[DailyPlanItem] = []
            for item in existing:
                if not replaced and _matches(item):
                    item.title = str(action_payload.get("title") or item.title)
                    item.subtitle = str(action_payload.get("subtitle") or item.subtitle)
                    item.target_value = float(action_payload.get("target_value") or item.target_value)
                    item.unit = str(action_payload.get("unit") or item.unit)
                    replaced = True
                updated_list.append(item)
            if not replaced:
                updated_list.append(
                    DailyPlanItem.create(
                        user_id=user_id,
                        plan_date=target_date,
                        module=mod,
                        title=str(action_payload.get("title") or "Recovery Stretch"),
                        subtitle=str(action_payload.get("subtitle") or ""),
                        target_value=float(action_payload.get("target_value") or 15),
                        unit=str(action_payload.get("unit") or ("kcal" if mod == ModuleType.FOOD else "min")),
                        sort_order=len(updated_list),
                    )
                )
            await self._plan_repo.replace_for_date_and_module(user_id, target_date, mod, updated_list)
        elif op == "delete":
            remaining = [item for item in existing if not _matches(item)]
            await self._plan_repo.replace_for_date_and_module(user_id, target_date, mod, remaining)
        elif op == "toggle":
            matched = next((item for item in existing if _matches(item)), None)
            if matched:
                await self._plan_repo.toggle(user_id, matched.id)
        else:
            new_item = DailyPlanItem.create(
                user_id=user_id,
                plan_date=target_date,
                module=mod,
                title=str(action_payload.get("title") or "Light Recovery Walk"),
                subtitle=str(action_payload.get("subtitle") or ""),
                target_value=float(action_payload.get("target_value") or 15),
                unit=str(action_payload.get("unit") or ("kcal" if mod == ModuleType.FOOD else "min")),
                sort_order=len(existing),
            )
            await self._plan_repo.create(new_item)

        # Invalidate cached suggestions for this user since plans changed
        prefix = f"{user_id}:"
        for k in [key for key in self._cache if key.startswith(prefix)]:
            self._cache.pop(k, None)

        return {
            "applied": True,
            "operation": op,
            "title": str(action_payload.get("title") or ""),
        }

    @staticmethod
    def _mock_fallback(
        suggestion_id: str, snapshot: dict[str, Any], locale: str
    ) -> dict[str, Any]:
        en = locale.startswith("en")
        open_fit = [p for p in snapshot["fitness_plans"] if not p["is_completed"]]
        if open_fit:
            first = open_fit[0]
            return {
                "suggestion_id": suggestion_id,
                "should_propose": True,
                "badge": "Gentle Reminder" if en else "贴心提醒",
                "title": f"Still open: {first['title']}" if en else f"今日还有安排待完成",
                "reason": (
                    f"You still have '{first['title']}' on today's list. A lighter 15-min version works great too."
                    if en
                    else f"你今天的计划里「{first['title']}」还没完成，如果觉得累也可以调整成 15 分钟轻松版。"
                ),
                "cta_label": "Lighten Plan" if en else "调轻难度",
                "proposed_action": {
                    "operation": "replace",
                    "module": "fitness",
                    "plan_id": first["id"],
                    "target_title": first["title"],
                    "title": f"{first['title']} (Light)" if en else f"{first['title']}（轻松版）",
                    "subtitle": "15 min · Gentle pace" if en else "15 分钟 · 轻松恢复",
                    "target_value": 15,
                    "unit": "min",
                },
            }
        return {"suggestion_id": suggestion_id, "should_propose": False}
