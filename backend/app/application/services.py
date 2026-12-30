from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from statistics import mean
from typing import Any
from uuid import UUID, uuid4

from app.agent.plan_linker import PlanLogLinker
from app.core.security import JwtTokenService, PasswordHasher
from app.domain.entities import (
    DailyPlanItem,
    HealthInsight,
    HealthProfile,
    MealLog,
    MemoryEntry,
    SleepLog,
    User,
    WorkoutLog,
)
from app.domain.enums import InsightSeverity, MemoryCategory, MetricType, ModuleType
from app.domain.repositories import (
    BaseInsightRepository,
    BaseLLMProvider,
    BaseMealRepository,
    BaseMemoryRepository,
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
from app.domain.value_objects import DailyGoals, MacroNutrients
from app.infrastructure.wearable_adapters import WearableAdapterRegistry


class DemoSeedService:
    """Seeds realistic 7-day data mirroring the Pulse Health prototype."""

    def __init__(
        self,
        vital_repo: BaseVitalRepository,
        workout_repo: BaseWorkoutRepository,
        meal_repo: BaseMealRepository,
        plan_repo: BasePlanRepository,
        memory_repo: BaseMemoryRepository,
        adapter_registry: WearableAdapterRegistry,
        llm: BaseLLMProvider,
        sleep_repo: BaseSleepRepository | None = None,
    ) -> None:
        self._vital_repo = vital_repo
        self._workout_repo = workout_repo
        self._meal_repo = meal_repo
        self._plan_repo = plan_repo
        self._memory_repo = memory_repo
        self._adapters = adapter_registry
        self._llm = llm
        self._sleep_repo = sleep_repo

    async def seed_user_data(
        self, user_id: UUID, scenario: str = "hrv_watch", clear_existing: bool = True
    ) -> dict[str, int]:
        if clear_existing:
            await self._vital_repo.delete_by_user(user_id)
            await self._workout_repo.delete_by_user(user_id)
            await self._meal_repo.delete_by_user(user_id)
            await self._plan_repo.delete_by_user(user_id)
            if self._sleep_repo:
                await self._sleep_repo.delete_by_user(user_id)

        sim_adapter = self._adapters.get("simulator")
        vitals = sim_adapter.parse_records(user_id, {"scenario": scenario, "days": 7})
        await self._vital_repo.add_many(vitals)

        now = datetime.now(timezone.utc)
        today = now.date()

        # Prototype-aligned workouts for today
        workouts = [
            WorkoutLog.create(
                user_id=user_id,
                title="Morning Walk",
                category="walk",
                duration_min=18,
                calories_kcal=112.0,
                distance_km=1.8,
                avg_bpm=104,
                source="simulator",
                logged_at=now - timedelta(hours=5),
            ),
            WorkoutLog.create(
                user_id=user_id,
                title="Mobility Stretch",
                category="recovery",
                duration_min=15,
                calories_kcal=48.0,
                source="simulator",
                logged_at=now - timedelta(hours=2),
            ),
        ]
        if scenario == "high_intensity":
            workouts.append(
                WorkoutLog.create(
                    user_id=user_id,
                    title="Tempo Run",
                    category="run",
                    duration_min=32,
                    calories_kcal=310.0,
                    distance_km=5.4,
                    avg_bpm=156,
                    source="simulator",
                    logged_at=now - timedelta(hours=1),
                )
            )
        for w in workouts:
            await self._workout_repo.create(w)

        # Prototype-aligned meals for today
        meals = [
            MealLog.create(
                user_id=user_id,
                title="Avocado Toast & Eggs",
                meal_type="breakfast",
                macros=MacroNutrients(calories_kcal=440.0, protein_g=22.0, fat_g=21.0, carbs_g=38.0, fiber_g=7.0),
                logged_at=now - timedelta(hours=8),
            ),
            MealLog.create(
                user_id=user_id,
                title="Greek Yogurt & Berries",
                meal_type="snack",
                macros=MacroNutrients(calories_kcal=310.0, protein_g=24.0, fat_g=6.0, carbs_g=32.0, fiber_g=5.0),
                logged_at=now - timedelta(hours=5),
            ),
            MealLog.create(
                user_id=user_id,
                title="Grilled Salmon Bowl",
                meal_type="lunch",
                macros=MacroNutrients(calories_kcal=620.0, protein_g=42.0, fat_g=22.0, carbs_g=54.0, fiber_g=9.0),
                logged_at=now - timedelta(hours=2),
            ),
            MealLog.create(
                user_id=user_id,
                title="Matcha Protein Oat Latte",
                meal_type="snack",
                macros=MacroNutrients(calories_kcal=470.0, protein_g=30.0, fat_g=9.0, carbs_g=88.0, fiber_g=5.0),
                logged_at=now - timedelta(hours=1),
            ),
        ]
        for m in meals:
            await self._meal_repo.create(m)

        # Today's Plan for Fitness & Food
        fitness_plans = [
            DailyPlanItem.create(user_id, today, ModuleType.FITNESS, "Morning Walk", "1.8 km · Light cardio", 112, "cal", True, 0),
            DailyPlanItem.create(user_id, today, ModuleType.FITNESS, "Brisk Walk", "20 min · Close exercise ring", 95, "cal", False, 1),
            DailyPlanItem.create(user_id, today, ModuleType.FITNESS, "Evening Mobility", "10 min · HRV recovery", 35, "cal", False, 2),
        ]
        food_plans = [
            DailyPlanItem.create(user_id, today, ModuleType.FOOD, "High-Protein Breakfast", "22g+ protein start", 440, "kcal", True, 0),
            DailyPlanItem.create(user_id, today, ModuleType.FOOD, "Balanced Lunch Bowl", "Lean fish & complex carbs", 620, "kcal", True, 1),
            DailyPlanItem.create(user_id, today, ModuleType.FOOD, "Light Fiber Dinner", "Veggies + lean protein", 450, "kcal", False, 2),
        ]
        sleep_plans = [
            DailyPlanItem.create(user_id, today, ModuleType.SLEEP, "Screen-Free Wind Down", "Avoid blue light 30 min before bed", 30, "min", False, 0),
            DailyPlanItem.create(user_id, today, ModuleType.SLEEP, "Target Bedtime 23:00", "Consistent circadian rhythm", 480, "min", False, 1),
            DailyPlanItem.create(user_id, today, ModuleType.SLEEP, "5-Min Box Breathing", "Lower resting HR before sleep", 5, "min", False, 2),
        ]
        await self._plan_repo.replace_for_date_and_module(user_id, today, ModuleType.FITNESS, fitness_plans)
        await self._plan_repo.replace_for_date_and_module(user_id, today, ModuleType.FOOD, food_plans)
        await self._plan_repo.replace_for_date_and_module(user_id, today, ModuleType.SLEEP, sleep_plans)

        if self._sleep_repo:
            for offset in range(6, -1, -1):
                s_date = today - timedelta(days=offset)
                if offset == 0:
                    if scenario == "hrv_watch":
                        dur, deep, rem, awake, score, bed, wake, hr, hrv = 385, 62, 82, 34, 74, "23:40", "06:05", 61, 31
                    elif scenario == "high_intensity":
                        dur, deep, rem, awake, score, bed, wake, hr, hrv = 465, 98, 106, 22, 85, "23:05", "06:50", 56, 48
                    else:
                        dur, deep, rem, awake, score, bed, wake, hr, hrv = 490, 108, 114, 18, 88, "22:50", "07:00", 54, 51
                else:
                    dur = 435 + (offset % 3) * 20
                    deep = int(round(dur * 0.21))
                    rem = int(round(dur * 0.23))
                    awake = 22 + (offset % 2) * 6
                    score = 78 + (offset % 3) * 4
                    bed, wake, hr, hrv = "23:15", "06:45", 58, 44 + (offset % 3) * 2
                await self._sleep_repo.create(
                    SleepLog.create(
                        user_id=user_id,
                        sleep_date=s_date,
                        bedtime=bed,
                        wake_time=wake,
                        duration_min=dur,
                        deep_min=deep,
                        rem_min=rem,
                        awake_min=awake,
                        sleep_score=score,
                        avg_hr_bpm=hr,
                        avg_hrv_ms=hrv,
                        source="simulator",
                    )
                )

        existing_memories = await self._memory_repo.list_all(user_id)
        if not existing_memories:
            samples = [
                (MemoryCategory.GOAL, "Primary goal: maintain steady cardio fitness and hit 120g+ daily protein."),
                (MemoryCategory.PREFERENCE, "Prefers Mediterranean & Asian bowls; avoids overly sugary drinks."),
                (MemoryCategory.ROUTINE, "Usually walks in the morning and stretches after work."),
            ]
            for cat, content in samples:
                emb = await self._llm.embed_text(content)
                await self._memory_repo.create(MemoryEntry.create(user_id, cat, content, emb))

        return {"vitals": len(vitals), "workouts": len(workouts), "meals": len(meals)}


class AuthService:
    """Handles user registration, authentication, and one-click Demo accounts."""

    def __init__(
        self,
        user_repo: BaseUserRepository,
        hasher: PasswordHasher,
        jwt_service: JwtTokenService,
        demo_seeder: DemoSeedService,
    ) -> None:
        self._user_repo = user_repo
        self._hasher = hasher
        self._jwt = jwt_service
        self._seeder = demo_seeder

    async def register(
        self, email: str, password: str, display_name: str, locale: str = "zh-CN"
    ) -> tuple[User, str]:
        existing = await self._user_repo.get_by_email(email)
        if existing:
            raise ValueError("Email is already registered")
        user = User.create(
            email=email,
            password_hash=self._hasher.hash_password(password),
            display_name=display_name,
            is_demo=False,
            locale=locale,
        )
        await self._user_repo.create(user)
        token = self._jwt.create_access_token(user.id, user.email, is_demo=False)
        return user, token

    async def login(self, email: str, password: str) -> tuple[User, str]:
        user = await self._user_repo.get_by_email(email)
        if not user or not self._hasher.verify_password(password, user.password_hash):
            raise ValueError("Invalid email or password")
        token = self._jwt.create_access_token(user.id, user.email, is_demo=user.is_demo)
        return user, token

    async def create_demo_session(self, locale: str = "zh-CN") -> tuple[User, str]:
        suffix = uuid4().hex[:8]
        email = f"demo-{suffix}@pulsehealth.local"
        user = User.create(
            email=email,
            password_hash=self._hasher.hash_password(uuid4().hex),
            display_name="Trevor",
            is_demo=True,
            locale=locale,
        )
        await self._user_repo.create(user)
        await self._seeder.seed_user_data(user.id, scenario="hrv_watch", clear_existing=False)
        token = self._jwt.create_access_token(user.id, user.email, is_demo=True)
        return user, token


class ProfileService:
    """Manages user profile, daily goals, and preferences."""

    def __init__(self, user_repo: BaseUserRepository) -> None:
        self._user_repo = user_repo

    async def get_user(self, user_id: UUID) -> User:
        user = await self._user_repo.get_by_id(user_id)
        if not user:
            raise ValueError("User not found")
        return user

    async def update_profile(self, user_id: UUID, updates: dict[str, Any]) -> User:
        user = await self.get_user(user_id)
        profile = user.profile or HealthProfile(user_id=user.id)

        if "display_name" in updates and updates["display_name"]:
            user.display_name = str(updates["display_name"]).strip()
        if "locale" in updates and updates["locale"]:
            user.locale = str(updates["locale"])
        if "theme" in updates and updates["theme"]:
            user.theme = str(updates["theme"])

        for attr in ("gender", "birth_year", "height_cm", "weight_kg"):
            if attr in updates and updates[attr] is not None:
                setattr(profile, attr, updates[attr])

        goals = profile.goals
        new_goals = DailyGoals(
            move_goal_kcal=float(updates.get("move_goal_kcal", goals.move_goal_kcal)),
            exercise_goal_min=int(updates.get("exercise_goal_min", goals.exercise_goal_min)),
            stand_goal_hrs=int(updates.get("stand_goal_hrs", goals.stand_goal_hrs)),
            steps_goal=int(updates.get("steps_goal", goals.steps_goal)),
            calorie_goal_kcal=float(updates.get("calorie_goal_kcal", goals.calorie_goal_kcal)),
            fat_goal_g=float(updates.get("fat_goal_g", goals.fat_goal_g)),
            protein_goal_g=float(updates.get("protein_goal_g", goals.protein_goal_g)),
            carbs_goal_g=float(updates.get("carbs_goal_g", goals.carbs_goal_g)),
            fiber_goal_g=float(updates.get("fiber_goal_g", goals.fiber_goal_g)),
        )
        profile.update_goals(new_goals)
        return await self._user_repo.update_user_and_profile(user, profile)


class AIInsightGenerator:
    """Pure OOP service generating cached AI insights for Overview, Fitness, and Food."""

    def __init__(
        self,
        llm: BaseLLMProvider,
        insight_repo: BaseInsightRepository,
        memory_repo: BaseMemoryRepository,
    ) -> None:
        self._llm = llm
        self._insight_repo = insight_repo
        self._memory_repo = memory_repo

    @staticmethod
    def _compute_hash(module: ModuleType, locale: str, facts: dict[str, Any]) -> str:
        hash_input = json.dumps(
            {"module": module.value, "locale": locale, "facts": facts},
            sort_keys=True,
            ensure_ascii=False,
        )
        return hashlib.sha256(hash_input.encode("utf-8")).hexdigest()[:32]

    async def get_instant_or_fallback(
        self,
        user_id: UUID,
        target_date: date,
        module: ModuleType,
        locale: str,
        facts: dict[str, Any],
        fallback_severity: InsightSeverity,
        fallback_headline: str,
        fallback_body: str,
    ) -> tuple[InsightSeverity, str, str, bool]:
        """Never blocks on LLM: returns cached AI insight or instant placeholder + refresh flag."""
        if not self._llm.is_live:
            return fallback_severity, fallback_headline, fallback_body, False
        data_hash = self._compute_hash(module, locale, facts)
        cached = await self._insight_repo.get_cached(user_id, target_date, module)
        if cached and cached.data_hash == data_hash:
            return cached.severity, cached.headline, cached.body, False
        return fallback_severity, fallback_headline, fallback_body, True

    async def generate_or_get(
        self,
        user_id: UUID,
        target_date: date,
        module: ModuleType,
        locale: str,
        facts: dict[str, Any],
        fallback_severity: InsightSeverity,
        fallback_headline: str,
        fallback_body: str,
    ) -> tuple[InsightSeverity, str, str]:
        if not self._llm.is_live:
            return fallback_severity, fallback_headline, fallback_body

        data_hash = self._compute_hash(module, locale, facts)

        cached = await self._insight_repo.get_cached(user_id, target_date, module)
        if cached and cached.data_hash == data_hash:
            return cached.severity, cached.headline, cached.body

        memories = await self._memory_repo.list_all(user_id)
        mem_summary = "; ".join(m.content for m in memories[:5]) or "None"
        lang_instruction = "English" if locale.startswith("en") else "Simplified Chinese (简体中文)"

        system_prompt = (
            f"You are Pulse Health AI generating a short dashboard insight for the '{module.value}' screen in {lang_instruction}. "
            "Never give medical diagnoses. Be warm, concrete, and reference actual numbers from the facts. "
            'Return strict JSON with keys: severity ("watch"|"info"|"positive"), '
            "headline (2-5 words short title), body (1-2 concise sentences, max 110 chars in Chinese or 180 chars in English)."
        )
        user_prompt = (
            f"Health Facts: {json.dumps(facts, ensure_ascii=False)}\n"
            f"User Long-Term Memory: {mem_summary}"
        )

        try:
            result = await self._llm.complete_json(system_prompt, user_prompt)
            sev_raw = str(result.get("severity", fallback_severity.value)).lower()
            severity = (
                InsightSeverity(sev_raw)
                if sev_raw in {s.value for s in InsightSeverity}
                else fallback_severity
            )
            headline = str(result.get("headline") or fallback_headline).strip()[:80]
            body = str(result.get("body") or fallback_body).strip()[:320]
            await self._insight_repo.save(
                HealthInsight(
                    id=uuid4(),
                    user_id=user_id,
                    insight_date=target_date,
                    module=module,
                    severity=severity,
                    headline=headline,
                    body=body,
                    data_hash=data_hash,
                )
            )
            return severity, headline, body
        except Exception:
            return fallback_severity, fallback_headline, fallback_body


class HealthDashboardService:
    """Aggregates Insights, Fitness, Food Intake, and handles manual CRUD & plans."""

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
        calorie_estimator: CalorieEstimator,
        ai_insights: AIInsightGenerator | None = None,
        plan_linker: PlanLogLinker | None = None,
        sleep_repo: BaseSleepRepository | None = None,
    ) -> None:
        self._user_repo = user_repo
        self._vital_repo = vital_repo
        self._workout_repo = workout_repo
        self._meal_repo = meal_repo
        self._plan_repo = plan_repo
        self._ring_calc = ring_calc
        self._nutrition_eval = nutrition_eval
        self._anomaly = anomaly_detector
        self._estimator = calorie_estimator
        self._ai_insights = ai_insights
        self._plan_linker = plan_linker
        self._sleep_repo = sleep_repo

    async def get_overview(self, user_id: UUID, target_date: date, locale: str) -> dict[str, Any]:
        user = await self._user_repo.get_by_id(user_id)
        goals = user.profile.goals if (user and user.profile) else DailyGoals()
        day_vitals = await self._vital_repo.list_by_date(user_id, target_date)
        baseline_vitals = await self._vital_repo.list_by_range(
            user_id, target_date - timedelta(days=7), target_date - timedelta(days=1)
        )
        workouts = await self._workout_repo.list_by_date(user_id, target_date)
        meals = await self._meal_repo.list_by_date(user_id, target_date)

        rings, steps = self._ring_calc.calculate(workouts, day_vitals, goals)
        macros = self._nutrition_eval.aggregate(meals)
        heart = self._anomaly.build_heart_summary(day_vitals, baseline_vitals)
        severity, headline, body = self._anomaly.build_overview_insight(heart, rings, locale=locale)
        needs_ai_refresh = False
        if self._ai_insights:
            severity, headline, body, needs_ai_refresh = await self._ai_insights.get_instant_or_fallback(
                user_id=user_id,
                target_date=target_date,
                module=ModuleType.OVERVIEW,
                locale=locale,
                facts={
                    "heart": heart.to_dict(),
                    "rings": rings.to_dict(),
                    "steps": steps,
                    "calories_in": macros.calories_kcal,
                    "calorie_goal": goals.calorie_goal_kcal,
                },
                fallback_severity=severity,
                fallback_headline=headline,
                fallback_body=body,
            )

        baseline_steps = [v.value for v in baseline_vitals if v.metric_type == MetricType.STEPS]
        avg_steps = int(round(mean(baseline_steps))) if baseline_steps else 4820

        sleep_log = await self._sleep_repo.get_by_date(user_id, target_date) if self._sleep_repo else None
        sleep_scores = [v.value for v in day_vitals if v.metric_type == MetricType.SLEEP_SCORE]
        readiness_scores = [v.value for v in day_vitals if v.metric_type == MetricType.READINESS_SCORE]
        sleep_val = sleep_log.sleep_score if sleep_log else (int(round(sleep_scores[-1])) if sleep_scores else 74)
        readiness_val = int(round(readiness_scores[-1])) if readiness_scores else 7

        return {
            "date": target_date.isoformat(),
            "insight": {
                "severity": severity.value,
                "headline": headline,
                "body": body,
                "needs_ai_refresh": needs_ai_refresh,
            },
            "heart": heart.to_dict(),
            "fitness": {
                "rings": rings.to_dict(),
                "steps": steps,
                "steps_avg_7d": avg_steps,
                "vo2_max": heart.vo2_max,
                "vo2_level": heart.vo2_level,
            },
            "food": {
                "calories_kcal": macros.calories_kcal,
                "calorie_goal": goals.calorie_goal_kcal,
            },
            "dock_preview": {
                "sleep": {
                    "score": sleep_val,
                    "label": "Good" if sleep_val >= 80 else ("OK" if sleep_val >= 70 else "Fair"),
                    "duration_min": sleep_log.duration_min if sleep_log else 420,
                    "readonly": False,
                },
                "readiness": {"score": readiness_val, "label": "Ready" if readiness_val >= 7 else "Recover", "readonly": True},
            },
        }

    async def get_fitness_daily(self, user_id: UUID, target_date: date, locale: str) -> dict[str, Any]:
        user = await self._user_repo.get_by_id(user_id)
        goals = user.profile.goals if (user and user.profile) else DailyGoals()
        day_vitals = await self._vital_repo.list_by_date(user_id, target_date)
        baseline_vitals = await self._vital_repo.list_by_range(
            user_id, target_date - timedelta(days=7), target_date - timedelta(days=1)
        )
        workouts = await self._workout_repo.list_by_date(user_id, target_date)
        plans = await self._plan_repo.list_by_date_and_module(user_id, target_date, ModuleType.FITNESS)

        rings, steps = self._ring_calc.calculate(workouts, day_vitals, goals)
        heart = self._anomaly.build_heart_summary(day_vitals, baseline_vitals)

        rem_ex = max(goals.exercise_goal_min - rings.exercise_min, 0)
        if locale.startswith("en"):
            summary_title = "Rings Closed!" if (rings.move_ratio() >= 1 and rings.exercise_ratio() >= 1) else "Steady Progress"
            summary_body = (
                f"You've burned {int(rings.move_kcal)} active calories and closed {rings.stand_hrs} stand hours so far today. "
                + (
                    "All core activity goals are on target!"
                    if rem_ex == 0
                    else f"A brisk {rem_ex}-minute walk will close your exercise ring."
                )
            )
        else:
            summary_title = "三环达成！" if (rings.move_ratio() >= 1 and rings.exercise_ratio() >= 1) else "稳步推进"
            summary_body = (
                f"今日已消耗 {int(rings.move_kcal)} 活动大卡，完成 {rings.stand_hrs} 个站立小时。"
                + ("核心锻炼目标已达成！" if rem_ex == 0 else f"再来一次 {rem_ex} 分钟快走即可闭合锻炼环。")
            )

        needs_ai_refresh = False
        if self._ai_insights:
            _, summary_title, summary_body, needs_ai_refresh = await self._ai_insights.get_instant_or_fallback(
                user_id=user_id,
                target_date=target_date,
                module=ModuleType.FITNESS,
                locale=locale,
                facts={
                    "rings": rings.to_dict(),
                    "steps": steps,
                    "steps_goal": goals.steps_goal,
                    "hrv_ms": heart.latest_hrv_ms,
                    "hrv_delta_ms": heart.hrv_delta_ms,
                    "workouts": [w.title for w in workouts],
                },
                fallback_severity=InsightSeverity.INFO,
                fallback_headline=summary_title,
                fallback_body=summary_body,
            )

        return {
            "date": target_date.isoformat(),
            "rings": rings.to_dict(),
            "steps": steps,
            "steps_goal": goals.steps_goal,
            "vo2_max": heart.vo2_max,
            "vo2_level": heart.vo2_level,
            "summary": {
                "title": summary_title,
                "body": summary_body,
                "needs_ai_refresh": needs_ai_refresh,
            },
            "plans": [self._plan_to_dict(p) for p in plans],
            "workouts": [self._workout_to_dict(w) for w in workouts],
        }

    async def get_food_daily(self, user_id: UUID, target_date: date, locale: str) -> dict[str, Any]:
        user = await self._user_repo.get_by_id(user_id)
        goals = user.profile.goals if (user and user.profile) else DailyGoals()
        meals = await self._meal_repo.list_by_date(user_id, target_date)
        plans = await self._plan_repo.list_by_date_and_module(user_id, target_date, ModuleType.FOOD)

        totals = self._nutrition_eval.aggregate(meals)
        title, body = self._nutrition_eval.summarize(
            totals, goals, user.display_name if user else "User", locale=locale
        )
        needs_ai_refresh = False
        if self._ai_insights:
            _, title, body, needs_ai_refresh = await self._ai_insights.get_instant_or_fallback(
                user_id=user_id,
                target_date=target_date,
                module=ModuleType.FOOD,
                locale=locale,
                facts={
                    "display_name": user.display_name if user else "User",
                    "totals": totals.to_dict(),
                    "calorie_goal": goals.calorie_goal_kcal,
                    "protein_goal_g": goals.protein_goal_g,
                    "meals": [m.title for m in meals],
                },
                fallback_severity=InsightSeverity.INFO,
                fallback_headline=title,
                fallback_body=body,
            )

        return {
            "date": target_date.isoformat(),
            "totals": totals.to_dict(),
            "goals": {
                "calorie_goal_kcal": goals.calorie_goal_kcal,
                "fat_goal_g": goals.fat_goal_g,
                "protein_goal_g": goals.protein_goal_g,
                "carbs_goal_g": goals.carbs_goal_g,
                "fiber_goal_g": goals.fiber_goal_g,
            },
            "summary": {"title": title, "body": body, "needs_ai_refresh": needs_ai_refresh},
            "plans": [self._plan_to_dict(p) for p in plans],
            "meals": [self._meal_to_dict(m) for m in meals],
        }

    async def generate_module_insight(
        self, user_id: UUID, target_date: date, module: ModuleType, locale: str
    ) -> dict[str, Any]:
        """Dedicated async endpoint generating and caching fresh AI insight for a single module."""
        user = await self._user_repo.get_by_id(user_id)
        goals = user.profile.goals if (user and user.profile) else DailyGoals()
        day_vitals = await self._vital_repo.list_by_date(user_id, target_date)
        baseline_vitals = await self._vital_repo.list_by_range(
            user_id, target_date - timedelta(days=7), target_date - timedelta(days=1)
        )
        workouts = await self._workout_repo.list_by_date(user_id, target_date)
        meals = await self._meal_repo.list_by_date(user_id, target_date)
        rings, steps = self._ring_calc.calculate(workouts, day_vitals, goals)
        macros = self._nutrition_eval.aggregate(meals)
        heart = self._anomaly.build_heart_summary(day_vitals, baseline_vitals)

        if module == ModuleType.FITNESS:
            rem_ex = max(goals.exercise_goal_min - rings.exercise_min, 0)
            fb_title = "Steady Progress" if locale.startswith("en") else "稳步推进"
            fb_body = f"{int(rings.move_kcal)} cal burned, {rem_ex} min left."
            facts: dict[str, Any] = {
                "rings": rings.to_dict(),
                "steps": steps,
                "steps_goal": goals.steps_goal,
                "hrv_ms": heart.latest_hrv_ms,
                "hrv_delta_ms": heart.hrv_delta_ms,
                "workouts": [w.title for w in workouts],
            }
            fb_sev = InsightSeverity.INFO
        elif module == ModuleType.FOOD:
            fb_title, fb_body = self._nutrition_eval.summarize(
                macros, goals, user.display_name if user else "User", locale=locale
            )
            facts = {
                "display_name": user.display_name if user else "User",
                "totals": macros.to_dict(),
                "calorie_goal": goals.calorie_goal_kcal,
                "protein_goal_g": goals.protein_goal_g,
                "meals": [m.title for m in meals],
            }
            fb_sev = InsightSeverity.INFO
        elif module == ModuleType.SLEEP:
            sleep_log = await self._sleep_repo.get_by_date(user_id, target_date) if self._sleep_repo else None
            fb_title, fb_body = self._sleep_fallback_summary(sleep_log, locale)
            facts = {
                "sleep": self._sleep_to_dict(sleep_log) if sleep_log else None,
                "hrv_ms": heart.latest_hrv_ms,
                "hrv_delta_ms": heart.hrv_delta_ms,
            }
            fb_sev = InsightSeverity.WATCH if (sleep_log and sleep_log.sleep_score < 75) else InsightSeverity.INFO
        else:
            module = ModuleType.OVERVIEW
            fb_sev, fb_title, fb_body = self._anomaly.build_overview_insight(heart, rings, locale=locale)
            facts = {
                "heart": heart.to_dict(),
                "rings": rings.to_dict(),
                "steps": steps,
                "calories_in": macros.calories_kcal,
                "calorie_goal": goals.calorie_goal_kcal,
            }

        if self._ai_insights:
            sev, headline, body = await self._ai_insights.generate_or_get(
                user_id=user_id,
                target_date=target_date,
                module=module,
                locale=locale,
                facts=facts,
                fallback_severity=fb_sev,
                fallback_headline=fb_title,
                fallback_body=fb_body,
            )
        else:
            sev, headline, body = fb_sev, fb_title, fb_body

        return {
            "module": module.value,
            "date": target_date.isoformat(),
            "severity": sev.value,
            "headline": headline,
            "body": body,
            "needs_ai_refresh": False,
        }

    async def get_sleep_daily(self, user_id: UUID, target_date: date, locale: str) -> dict[str, Any]:
        sleep_log = await self._sleep_repo.get_by_date(user_id, target_date) if self._sleep_repo else None
        trend_logs = (
            await self._sleep_repo.list_by_range(user_id, target_date - timedelta(days=6), target_date)
            if self._sleep_repo
            else []
        )
        plans = await self._plan_repo.list_by_date_and_module(user_id, target_date, ModuleType.SLEEP)
        title, body = self._sleep_fallback_summary(sleep_log, locale)
        needs_ai_refresh = False
        if self._ai_insights and sleep_log:
            _, title, body, needs_ai_refresh = await self._ai_insights.get_instant_or_fallback(
                user_id=user_id,
                target_date=target_date,
                module=ModuleType.SLEEP,
                locale=locale,
                facts={"sleep": self._sleep_to_dict(sleep_log)},
                fallback_severity=InsightSeverity.INFO,
                fallback_headline=title,
                fallback_body=body,
            )
        return {
            "date": target_date.isoformat(),
            "sleep": self._sleep_to_dict(sleep_log) if sleep_log else None,
            "summary": {"title": title, "body": body, "needs_ai_refresh": needs_ai_refresh},
            "trend_7d": [
                {
                    "date": s.sleep_date.isoformat(),
                    "duration_min": s.duration_min,
                    "sleep_score": s.sleep_score,
                }
                for s in trend_logs
            ],
            "plans": [self._plan_to_dict(p) for p in plans],
        }

    async def create_sleep_log(self, user_id: UUID, payload: dict[str, Any]) -> dict[str, Any]:
        if not self._sleep_repo:
            raise ValueError("Sleep repository unavailable")
        sdate = date.fromisoformat(str(payload.get("sleep_date") or date.today().isoformat()))
        log = SleepLog.create(
            user_id=user_id,
            sleep_date=sdate,
            bedtime=str(payload.get("bedtime") or "23:15"),
            wake_time=str(payload.get("wake_time") or "07:00"),
            duration_min=int(payload["duration_min"]),
            deep_min=payload.get("deep_min"),
            rem_min=payload.get("rem_min"),
            light_min=payload.get("light_min"),
            awake_min=payload.get("awake_min"),
            sleep_score=payload.get("sleep_score"),
            avg_hr_bpm=payload.get("avg_hr_bpm"),
            avg_hrv_ms=payload.get("avg_hrv_ms"),
            notes=str(payload.get("notes") or ""),
            source="manual",
        )
        await self._sleep_repo.create(log)
        return self._sleep_to_dict(log)

    async def update_sleep_log(
        self, user_id: UUID, sleep_id: UUID, payload: dict[str, Any]
    ) -> dict[str, Any] | None:
        if not self._sleep_repo:
            return None
        existing = await self._sleep_repo.get_by_id(user_id, sleep_id)
        if not existing:
            return None
        updated = SleepLog.create(
            user_id=user_id,
            sleep_date=existing.sleep_date,
            bedtime=str(payload.get("bedtime", existing.bedtime)),
            wake_time=str(payload.get("wake_time", existing.wake_time)),
            duration_min=int(payload.get("duration_min", existing.duration_min)),
            deep_min=payload.get("deep_min", existing.deep_min),
            rem_min=payload.get("rem_min", existing.rem_min),
            awake_min=payload.get("awake_min", existing.awake_min),
            sleep_score=payload.get("sleep_score"),
            avg_hr_bpm=payload.get("avg_hr_bpm", existing.avg_hr_bpm),
            avg_hrv_ms=payload.get("avg_hrv_ms", existing.avg_hrv_ms),
            notes=str(payload.get("notes", existing.notes)),
            source=existing.source,
        )
        updated.id = existing.id
        await self._sleep_repo.update(updated)
        return self._sleep_to_dict(updated)

    async def delete_sleep_log(self, user_id: UUID, sleep_id: UUID) -> bool:
        if not self._sleep_repo:
            return False
        return await self._sleep_repo.delete(user_id, sleep_id)

    @staticmethod
    def _sleep_fallback_summary(sleep_log: SleepLog | None, locale: str) -> tuple[str, str]:
        en = locale.startswith("en")
        if not sleep_log:
            return (
                ("No Sleep Logged", "Log last night's sleep or tell the AI when you slept to track recovery.")
                if en
                else ("尚未记录睡眠", "手动记录昨晚睡眠，或在聊天里直接告诉我几点睡、几点起即可自动分析睡眠分期。")
            )
        hrs = sleep_log.duration_min // 60
        mins = sleep_log.duration_min % 60
        if sleep_log.sleep_score >= 82:
            return (
                ("Restorative Sleep", f"You slept {hrs}h {mins}m with {sleep_log.deep_min} min of deep sleep ({sleep_log.efficiency_pct()}% efficiency). Great recovery!")
                if en
                else ("恢复充分", f"昨晚睡眠 {hrs} 小时 {mins} 分，深睡 {sleep_log.deep_min} 分钟，睡眠效率 {sleep_log.efficiency_pct()}%，身体恢复很扎实。")
            )
        return (
            ("Room to Recover", f"You logged {hrs}h {mins}m (score {sleep_log.sleep_score}) with {sleep_log.deep_min} min deep sleep. Aim for an earlier wind-down tonight.")
            if en
            else ("睡眠略有欠账", f"昨晚共睡 {hrs} 小时 {mins} 分（评分 {sleep_log.sleep_score}），深睡 {sleep_log.deep_min} 分钟。今晚建议提前 30 分钟放下屏幕放松入睡。")
        )

    @staticmethod
    def _sleep_to_dict(s: SleepLog) -> dict[str, Any]:
        return {
            "id": str(s.id),
            "sleep_date": s.sleep_date.isoformat(),
            "bedtime": s.bedtime,
            "wake_time": s.wake_time,
            "duration_min": s.duration_min,
            "deep_min": s.deep_min,
            "rem_min": s.rem_min,
            "light_min": s.light_min,
            "awake_min": s.awake_min,
            "sleep_score": s.sleep_score,
            "efficiency_pct": s.efficiency_pct(),
            "avg_hr_bpm": s.avg_hr_bpm,
            "avg_hrv_ms": s.avg_hrv_ms,
            "notes": s.notes,
            "source": s.source,
        }

    async def create_workout(self, user_id: UUID, payload: dict[str, Any]) -> dict[str, Any]:
        user = await self._user_repo.get_by_id(user_id)
        weight_kg = user.profile.weight_kg if (user and user.profile) else 68.0
        duration = int(payload["duration_min"])
        category = str(payload.get("category", "walk"))
        kcal = (
            float(payload["calories_kcal"])
            if payload.get("calories_kcal") is not None
            else self._estimator.estimate_workout_calories(category, duration, weight_kg)
        )
        workout = WorkoutLog.create(
            user_id=user_id,
            title=str(payload["title"]),
            category=category,
            duration_min=duration,
            calories_kcal=kcal,
            distance_km=payload.get("distance_km"),
            avg_bpm=payload.get("avg_bpm"),
            source="manual",
        )
        await self._workout_repo.create(workout)
        linked_plan = (
            await self._plan_linker.match_and_link_workout(user_id, workout)
            if self._plan_linker
            else None
        )
        res = self._workout_to_dict(workout)
        res["linked_plan"] = linked_plan
        return res

    async def update_workout(
        self, user_id: UUID, workout_id: UUID, payload: dict[str, Any]
    ) -> dict[str, Any] | None:
        workout = await self._workout_repo.get_by_id(user_id, workout_id)
        if not workout:
            return None
        if "title" in payload and payload["title"] is not None:
            workout.title = str(payload["title"]).strip()
        if "category" in payload and payload["category"] is not None:
            workout.category = str(payload["category"])
        if "duration_min" in payload and payload["duration_min"] is not None:
            workout.duration_min = max(int(payload["duration_min"]), 1)
        if "calories_kcal" in payload and payload["calories_kcal"] is not None:
            workout.calories_kcal = round(max(float(payload["calories_kcal"]), 0.0), 1)
        elif "duration_min" in payload or "category" in payload:
            user = await self._user_repo.get_by_id(user_id)
            weight_kg = user.profile.weight_kg if (user and user.profile) else 68.0
            workout.calories_kcal = self._estimator.estimate_workout_calories(
                workout.category, workout.duration_min, weight_kg
            )
        if "distance_km" in payload:
            workout.distance_km = float(payload["distance_km"]) if payload["distance_km"] is not None else None
        if "avg_bpm" in payload:
            workout.avg_bpm = int(payload["avg_bpm"]) if payload["avg_bpm"] is not None else None
        await self._workout_repo.update(workout)
        return self._workout_to_dict(workout)

    async def delete_workout(self, user_id: UUID, workout_id: UUID) -> bool:
        ok = await self._workout_repo.delete(user_id, workout_id)
        if ok and self._plan_linker:
            await self._plan_linker.on_log_deleted(user_id, workout_id)
        return ok

    async def create_meal(self, user_id: UUID, payload: dict[str, Any]) -> dict[str, Any]:
        meal = MealLog.create(
            user_id=user_id,
            title=str(payload["title"]),
            meal_type=str(payload.get("meal_type", "meal")),
            macros=MacroNutrients(
                calories_kcal=float(payload["calories_kcal"]),
                fat_g=float(payload.get("fat_g", 0.0)),
                protein_g=float(payload.get("protein_g", 0.0)),
                carbs_g=float(payload.get("carbs_g", 0.0)),
                fiber_g=float(payload.get("fiber_g", 0.0)),
            ),
            image_url=payload.get("image_url"),
            items=list(payload.get("items", [])),
        )
        await self._meal_repo.create(meal)
        linked_plan = (
            await self._plan_linker.match_and_link_meal(user_id, meal)
            if self._plan_linker
            else None
        )
        res = self._meal_to_dict(meal)
        res["linked_plan"] = linked_plan
        return res

    async def update_meal(
        self, user_id: UUID, meal_id: UUID, payload: dict[str, Any]
    ) -> dict[str, Any] | None:
        meal = await self._meal_repo.get_by_id(user_id, meal_id)
        if not meal:
            return None
        if "title" in payload and payload["title"] is not None:
            meal.title = str(payload["title"]).strip()
        if "meal_type" in payload and payload["meal_type"] is not None:
            meal.meal_type = str(payload["meal_type"])
        m = meal.macros
        meal.macros = MacroNutrients(
            calories_kcal=float(payload.get("calories_kcal", m.calories_kcal)),
            fat_g=float(payload.get("fat_g", m.fat_g)),
            protein_g=float(payload.get("protein_g", m.protein_g)),
            carbs_g=float(payload.get("carbs_g", m.carbs_g)),
            fiber_g=float(payload.get("fiber_g", m.fiber_g)),
        )
        await self._meal_repo.update(meal)
        return self._meal_to_dict(meal)

    async def delete_meal(self, user_id: UUID, meal_id: UUID) -> bool:
        ok = await self._meal_repo.delete(user_id, meal_id)
        if ok and self._plan_linker:
            await self._plan_linker.on_log_deleted(user_id, meal_id)
        return ok

    async def create_plan(self, user_id: UUID, payload: dict[str, Any]) -> dict[str, Any]:
        mod = ModuleType(str(payload.get("module", ModuleType.FITNESS.value)))
        pdate = date.fromisoformat(str(payload.get("plan_date", date.today().isoformat())))
        existing = await self._plan_repo.list_by_date_and_module(user_id, pdate, mod)
        item = DailyPlanItem.create(
            user_id=user_id,
            plan_date=pdate,
            module=mod,
            title=str(payload["title"]).strip(),
            subtitle=str(payload.get("subtitle", "")).strip(),
            target_value=float(payload.get("target_value", 0)),
            unit=str(payload.get("unit", "")).strip(),
            is_completed=False,
            sort_order=len(existing),
        )
        await self._plan_repo.create(item)
        return self._plan_to_dict(item)

    async def update_plan(
        self, user_id: UUID, plan_id: UUID, payload: dict[str, Any]
    ) -> dict[str, Any] | None:
        item = await self._plan_repo.get_by_id(user_id, plan_id)
        if not item:
            return None
        if "title" in payload and payload["title"] is not None:
            item.title = str(payload["title"]).strip()
        if "subtitle" in payload and payload["subtitle"] is not None:
            item.subtitle = str(payload["subtitle"]).strip()
        if "target_value" in payload and payload["target_value"] is not None:
            item.target_value = float(payload["target_value"])
        if "unit" in payload and payload["unit"] is not None:
            item.unit = str(payload["unit"]).strip()
        await self._plan_repo.update(item)
        return self._plan_to_dict(item)

    async def delete_plan(self, user_id: UUID, plan_id: UUID) -> bool:
        return await self._plan_repo.delete(user_id, plan_id)

    async def toggle_plan(self, user_id: UUID, plan_id: UUID) -> dict[str, Any] | None:
        item = (
            await self._plan_linker.toggle_plan_with_sync(user_id, plan_id)
            if self._plan_linker
            else await self._plan_repo.toggle(user_id, plan_id)
        )
        return self._plan_to_dict(item) if item else None

    @staticmethod
    def _plan_to_dict(item: DailyPlanItem) -> dict[str, Any]:
        return {
            "id": str(item.id),
            "plan_date": item.plan_date.isoformat(),
            "module": item.module.value,
            "title": item.title,
            "subtitle": item.subtitle,
            "target_value": item.target_value,
            "unit": item.unit,
            "is_completed": item.is_completed,
            "linked_log_id": str(item.linked_log_id) if item.linked_log_id else None,
            "linked_log_type": item.linked_log_type,
        }

    @staticmethod
    def _workout_to_dict(w: WorkoutLog) -> dict[str, Any]:
        return {
            "id": str(w.id),
            "title": w.title,
            "category": w.category,
            "duration_min": w.duration_min,
            "calories_kcal": w.calories_kcal,
            "distance_km": w.distance_km,
            "avg_bpm": w.avg_bpm,
            "source": w.source,
            "logged_at": w.logged_at.isoformat(),
        }

    @staticmethod
    def _meal_to_dict(m: MealLog) -> dict[str, Any]:
        return {
            "id": str(m.id),
            "title": m.title,
            "meal_type": m.meal_type,
            "macros": m.macros.to_dict(),
            "image_url": m.image_url,
            "items": m.items,
            "logged_at": m.logged_at.isoformat(),
        }


class DataIngestionService:
    """Orchestrates simulated wearable data, CSV/JSON file import, and webhooks."""

    def __init__(
        self,
        vital_repo: BaseVitalRepository,
        adapter_registry: WearableAdapterRegistry,
        demo_seeder: DemoSeedService,
        workout_repo: BaseWorkoutRepository | None = None,
    ) -> None:
        self._vital_repo = vital_repo
        self._adapters = adapter_registry
        self._seeder = demo_seeder
        self._workout_repo = workout_repo

    async def simulate(self, user_id: UUID, scenario: str = "hrv_watch") -> dict[str, int]:
        return await self._seeder.seed_user_data(user_id, scenario=scenario, clear_existing=True)

    async def ingest(self, user_id: UUID, source_name: str, raw_payload: dict[str, Any]) -> int:
        result = await self.ingest_wearable(user_id, source_name, raw_payload)
        return result["ingested_records"]

    async def ingest_wearable(
        self, user_id: UUID, source_name: str, raw_payload: dict[str, Any]
    ) -> dict[str, int]:
        adapter = self._adapters.get(source_name)
        records = adapter.parse_records(user_id, raw_payload)
        workouts = adapter.parse_workouts(user_id, raw_payload)

        skipped_duplicates = 0
        new_records = records
        if records:
            dates = [self._to_utc(r.recorded_at).date() for r in records]
            existing = await self._vital_repo.list_by_range(user_id, min(dates), max(dates))
            existing_keys = {self._vital_dedup_key(r) for r in existing}
            deduped: list[VitalRecord] = []
            for rec in records:
                key = self._vital_dedup_key(rec)
                if key in existing_keys:
                    skipped_duplicates += 1
                    continue
                existing_keys.add(key)
                deduped.append(rec)
            new_records = deduped
            if new_records:
                await self._vital_repo.add_many(new_records)

        ingested_workouts = 0
        if workouts and self._workout_repo is not None:
            w_dates = [self._to_utc(w.logged_at).date() for w in workouts]
            existing_w = await self._workout_repo.list_by_range(user_id, min(w_dates), max(w_dates))
            existing_w_keys = {self._workout_dedup_key(w) for w in existing_w}
            for workout in workouts:
                w_key = self._workout_dedup_key(workout)
                if w_key in existing_w_keys:
                    skipped_duplicates += 1
                    continue
                existing_w_keys.add(w_key)
                await self._workout_repo.create(workout)
                ingested_workouts += 1

        return {
            "ingested_records": len(new_records),
            "ingested_workouts": ingested_workouts,
            "skipped_duplicates": skipped_duplicates,
        }

    @staticmethod
    def _to_utc(dt: datetime) -> datetime:
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)

    @classmethod
    def _vital_dedup_key(cls, rec: VitalRecord) -> tuple[str, str, int, float]:
        ts = int(cls._to_utc(rec.recorded_at).timestamp())
        return (rec.metric_type.value, rec.source, ts, round(rec.value, 3))

    @classmethod
    def _workout_dedup_key(cls, w: WorkoutLog) -> tuple[str, str, int, int]:
        ts = int(cls._to_utc(w.logged_at).timestamp())
        return (w.source, w.title.strip().lower(), ts, w.duration_min)
