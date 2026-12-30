from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from statistics import mean
from typing import Any
from uuid import UUID, uuid4

from app.core.security import JwtTokenService, PasswordHasher
from app.domain.entities import (
    DailyPlanItem,
    HealthProfile,
    MealLog,
    MemoryEntry,
    User,
    WorkoutLog,
)
from app.domain.enums import MemoryCategory, MetricType, ModuleType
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
    ) -> None:
        self._vital_repo = vital_repo
        self._workout_repo = workout_repo
        self._meal_repo = meal_repo
        self._plan_repo = plan_repo
        self._memory_repo = memory_repo
        self._adapters = adapter_registry
        self._llm = llm

    async def seed_user_data(
        self, user_id: UUID, scenario: str = "hrv_watch", clear_existing: bool = True
    ) -> dict[str, int]:
        if clear_existing:
            await self._vital_repo.delete_by_user(user_id)
            await self._workout_repo.delete_by_user(user_id)
            await self._meal_repo.delete_by_user(user_id)
            await self._plan_repo.delete_by_user(user_id)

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
        await self._plan_repo.replace_for_date_and_module(user_id, today, ModuleType.FITNESS, fitness_plans)
        await self._plan_repo.replace_for_date_and_module(user_id, today, ModuleType.FOOD, food_plans)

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

        baseline_steps = [v.value for v in baseline_vitals if v.metric_type == MetricType.STEPS]
        avg_steps = int(round(mean(baseline_steps))) if baseline_steps else 4820

        sleep_scores = [v.value for v in day_vitals if v.metric_type == MetricType.SLEEP_SCORE]
        readiness_scores = [v.value for v in day_vitals if v.metric_type == MetricType.READINESS_SCORE]
        sleep_val = int(round(sleep_scores[-1])) if sleep_scores else 74
        readiness_val = int(round(readiness_scores[-1])) if readiness_scores else 7

        return {
            "date": target_date.isoformat(),
            "insight": {
                "severity": severity.value,
                "headline": headline,
                "body": body,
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
                "sleep": {"score": sleep_val, "label": "OK" if sleep_val >= 70 else "Fair", "readonly": True},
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

        return {
            "date": target_date.isoformat(),
            "rings": rings.to_dict(),
            "steps": steps,
            "steps_goal": goals.steps_goal,
            "vo2_max": heart.vo2_max,
            "vo2_level": heart.vo2_level,
            "summary": {"title": summary_title, "body": summary_body},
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
            "summary": {"title": title, "body": body},
            "plans": [self._plan_to_dict(p) for p in plans],
            "meals": [self._meal_to_dict(m) for m in meals],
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
        return self._workout_to_dict(workout)

    async def delete_workout(self, user_id: UUID, workout_id: UUID) -> bool:
        return await self._workout_repo.delete(user_id, workout_id)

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
        return self._meal_to_dict(meal)

    async def delete_meal(self, user_id: UUID, meal_id: UUID) -> bool:
        return await self._meal_repo.delete(user_id, meal_id)

    async def toggle_plan(self, user_id: UUID, plan_id: UUID) -> dict[str, Any] | None:
        item = await self._plan_repo.toggle(user_id, plan_id)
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
    ) -> None:
        self._vital_repo = vital_repo
        self._adapters = adapter_registry
        self._seeder = demo_seeder

    async def simulate(self, user_id: UUID, scenario: str = "hrv_watch") -> dict[str, int]:
        return await self._seeder.seed_user_data(user_id, scenario=scenario, clear_existing=True)

    async def ingest(self, user_id: UUID, source_name: str, raw_payload: dict[str, Any]) -> int:
        adapter = self._adapters.get(source_name)
        records = adapter.parse_records(user_id, raw_payload)
        if records:
            await self._vital_repo.add_many(records)
        return len(records)
