from __future__ import annotations

import math
from datetime import date, datetime, time, timezone
from uuid import UUID

from sqlalchemy import and_, delete, desc, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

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
from app.domain.enums import (
    ActionStatus,
    ActionType,
    ChatRole,
    InsightSeverity,
    MemoryCategory,
    MetricType,
    ModuleType,
)
from app.domain.repositories import (
    BaseChatRepository,
    BaseInsightRepository,
    BaseMealRepository,
    BaseMemoryRepository,
    BasePendingActionRepository,
    BasePlanRepository,
    BaseSleepRepository,
    BaseUserRepository,
    BaseVitalRepository,
    BaseWorkoutRepository,
)
from app.domain.value_objects import DailyGoals, MacroNutrients
from app.infrastructure.database import (
    ChatMessageModel,
    ChatSessionModel,
    DailyPlanModel,
    HealthInsightModel,
    HealthProfileModel,
    MealLogModel,
    MemoryEntryModel,
    PendingActionModel,
    SleepLogModel,
    UserModel,
    VitalRecordModel,
    WorkoutLogModel,
)


class SqlAlchemyRepositoryBase:
    """Base helper providing session factory and date window utilities."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    @staticmethod
    def day_bounds(target_date: date) -> tuple[datetime, datetime]:
        start = datetime.combine(target_date, time.min, tzinfo=timezone.utc)
        end = datetime.combine(target_date, time.max, tzinfo=timezone.utc)
        return start, end


class SqlAlchemyUserRepository(SqlAlchemyRepositoryBase, BaseUserRepository):
    async def get_by_id(self, user_id: UUID) -> User | None:
        async with self._session_factory() as session:
            user_row = await session.get(UserModel, str(user_id))
            if not user_row:
                return None
            profile_row = await session.get(HealthProfileModel, str(user_id))
            return self._to_entity(user_row, profile_row)

    async def get_by_email(self, email: str) -> User | None:
        async with self._session_factory() as session:
            stmt = select(UserModel).where(UserModel.email == email.strip().lower())
            result = await session.execute(stmt)
            user_row = result.scalar_one_or_none()
            if not user_row:
                return None
            profile_row = await session.get(HealthProfileModel, user_row.id)
            return self._to_entity(user_row, profile_row)

    async def create(self, user: User) -> User:
        async with self._session_factory() as session:
            user_row = UserModel(
                id=str(user.id),
                email=user.email,
                password_hash=user.password_hash,
                display_name=user.display_name,
                is_demo=user.is_demo,
                locale=user.locale,
                theme=user.theme,
                created_at=user.created_at,
            )
            profile = user.profile or HealthProfile(user_id=user.id)
            profile_row = self._profile_to_model(profile)
            session.add(user_row)
            await session.flush()
            session.add(profile_row)
            await session.commit()
            return user

    async def update_user_and_profile(self, user: User, profile: HealthProfile) -> User:
        async with self._session_factory() as session:
            user_row = await session.get(UserModel, str(user.id))
            if user_row:
                user_row.display_name = user.display_name
                user_row.locale = user.locale
                user_row.theme = user.theme
            profile_row = await session.get(HealthProfileModel, str(user.id))
            if profile_row:
                profile_row.gender = profile.gender
                profile_row.birth_year = profile.birth_year
                profile_row.height_cm = profile.height_cm
                profile_row.weight_kg = profile.weight_kg
                profile_row.move_goal_kcal = profile.goals.move_goal_kcal
                profile_row.exercise_goal_min = profile.goals.exercise_goal_min
                profile_row.stand_goal_hrs = profile.goals.stand_goal_hrs
                profile_row.steps_goal = profile.goals.steps_goal
                profile_row.calorie_goal_kcal = profile.goals.calorie_goal_kcal
                profile_row.fat_goal_g = profile.goals.fat_goal_g
                profile_row.protein_goal_g = profile.goals.protein_goal_g
                profile_row.carbs_goal_g = profile.goals.carbs_goal_g
                profile_row.fiber_goal_g = profile.goals.fiber_goal_g
            else:
                session.add(self._profile_to_model(profile))
            await session.commit()
            user.profile = profile
            return user

    @staticmethod
    def _profile_to_model(profile: HealthProfile) -> HealthProfileModel:
        return HealthProfileModel(
            user_id=str(profile.user_id),
            gender=profile.gender,
            birth_year=profile.birth_year,
            height_cm=profile.height_cm,
            weight_kg=profile.weight_kg,
            move_goal_kcal=profile.goals.move_goal_kcal,
            exercise_goal_min=profile.goals.exercise_goal_min,
            stand_goal_hrs=profile.goals.stand_goal_hrs,
            steps_goal=profile.goals.steps_goal,
            calorie_goal_kcal=profile.goals.calorie_goal_kcal,
            fat_goal_g=profile.goals.fat_goal_g,
            protein_goal_g=profile.goals.protein_goal_g,
            carbs_goal_g=profile.goals.carbs_goal_g,
            fiber_goal_g=profile.goals.fiber_goal_g,
        )

    @staticmethod
    def _to_entity(user_row: UserModel, profile_row: HealthProfileModel | None) -> User:
        uid = UUID(user_row.id)
        profile = HealthProfile(user_id=uid)
        if profile_row:
            profile = HealthProfile(
                user_id=uid,
                gender=profile_row.gender,
                birth_year=profile_row.birth_year,
                height_cm=profile_row.height_cm,
                weight_kg=profile_row.weight_kg,
                goals=DailyGoals(
                    move_goal_kcal=profile_row.move_goal_kcal,
                    exercise_goal_min=profile_row.exercise_goal_min,
                    stand_goal_hrs=profile_row.stand_goal_hrs,
                    steps_goal=profile_row.steps_goal,
                    calorie_goal_kcal=profile_row.calorie_goal_kcal,
                    fat_goal_g=profile_row.fat_goal_g,
                    protein_goal_g=profile_row.protein_goal_g,
                    carbs_goal_g=profile_row.carbs_goal_g,
                    fiber_goal_g=profile_row.fiber_goal_g,
                ),
            )
        return User(
            id=uid,
            email=user_row.email,
            password_hash=user_row.password_hash,
            display_name=user_row.display_name,
            is_demo=user_row.is_demo,
            locale=user_row.locale,
            theme=user_row.theme,
            created_at=user_row.created_at,
            profile=profile,
        )


class SqlAlchemyVitalRepository(SqlAlchemyRepositoryBase, BaseVitalRepository):
    async def add_many(self, records: list[VitalRecord]) -> list[VitalRecord]:
        async with self._session_factory() as session:
            for rec in records:
                session.add(
                    VitalRecordModel(
                        id=str(rec.id),
                        user_id=str(rec.user_id),
                        metric_type=rec.metric_type.value,
                        value=rec.value,
                        unit=rec.unit,
                        source=rec.source,
                        recorded_at=rec.recorded_at,
                    )
                )
            await session.commit()
            return records

    async def list_by_date(self, user_id: UUID, target_date: date) -> list[VitalRecord]:
        return await self.list_by_range(user_id, target_date, target_date)

    async def list_by_range(self, user_id: UUID, start_date: date, end_date: date) -> list[VitalRecord]:
        start_dt = datetime.combine(start_date, time.min, tzinfo=timezone.utc)
        end_dt = datetime.combine(end_date, time.max, tzinfo=timezone.utc)
        async with self._session_factory() as session:
            stmt = (
                select(VitalRecordModel)
                .where(
                    and_(
                        VitalRecordModel.user_id == str(user_id),
                        VitalRecordModel.recorded_at >= start_dt,
                        VitalRecordModel.recorded_at <= end_dt,
                    )
                )
                .order_by(VitalRecordModel.recorded_at.asc())
            )
            rows = (await session.execute(stmt)).scalars().all()
            return [
                VitalRecord(
                    id=UUID(r.id),
                    user_id=UUID(r.user_id),
                    metric_type=MetricType(r.metric_type),
                    value=r.value,
                    unit=r.unit,
                    source=r.source,
                    recorded_at=r.recorded_at,
                )
                for r in rows
            ]

    async def delete_by_user(self, user_id: UUID) -> None:
        async with self._session_factory() as session:
            await session.execute(delete(VitalRecordModel).where(VitalRecordModel.user_id == str(user_id)))
            await session.commit()


class SqlAlchemyWorkoutRepository(SqlAlchemyRepositoryBase, BaseWorkoutRepository):
    async def create(self, workout: WorkoutLog) -> WorkoutLog:
        async with self._session_factory() as session:
            session.add(
                WorkoutLogModel(
                    id=str(workout.id),
                    user_id=str(workout.user_id),
                    title=workout.title,
                    category=workout.category,
                    duration_min=workout.duration_min,
                    calories_kcal=workout.calories_kcal,
                    distance_km=workout.distance_km,
                    avg_bpm=workout.avg_bpm,
                    source=workout.source,
                    logged_at=workout.logged_at,
                )
            )
            await session.commit()
            return workout

    async def get_by_id(self, user_id: UUID, workout_id: UUID) -> WorkoutLog | None:
        async with self._session_factory() as session:
            row = await session.get(WorkoutLogModel, str(workout_id))
            if not row or row.user_id != str(user_id):
                return None
            return self._to_entity(row)

    async def list_by_date(self, user_id: UUID, target_date: date) -> list[WorkoutLog]:
        return await self.list_by_range(user_id, target_date, target_date)

    async def list_by_range(self, user_id: UUID, start_date: date, end_date: date) -> list[WorkoutLog]:
        start_dt = datetime.combine(start_date, time.min, tzinfo=timezone.utc)
        end_dt = datetime.combine(end_date, time.max, tzinfo=timezone.utc)
        async with self._session_factory() as session:
            stmt = (
                select(WorkoutLogModel)
                .where(
                    and_(
                        WorkoutLogModel.user_id == str(user_id),
                        WorkoutLogModel.logged_at >= start_dt,
                        WorkoutLogModel.logged_at <= end_dt,
                    )
                )
                .order_by(desc(WorkoutLogModel.logged_at))
            )
            rows = (await session.execute(stmt)).scalars().all()
            return [self._to_entity(r) for r in rows]

    async def update(self, workout: WorkoutLog) -> WorkoutLog:
        async with self._session_factory() as session:
            row = await session.get(WorkoutLogModel, str(workout.id))
            if row and row.user_id == str(workout.user_id):
                row.title = workout.title
                row.category = workout.category
                row.duration_min = workout.duration_min
                row.calories_kcal = workout.calories_kcal
                row.distance_km = workout.distance_km
                row.avg_bpm = workout.avg_bpm
                await session.commit()
            return workout

    async def delete(self, user_id: UUID, workout_id: UUID) -> bool:
        async with self._session_factory() as session:
            row = await session.get(WorkoutLogModel, str(workout_id))
            if not row or row.user_id != str(user_id):
                return False
            await session.delete(row)
            await session.commit()
            return True

    async def delete_by_user(self, user_id: UUID) -> None:
        async with self._session_factory() as session:
            await session.execute(delete(WorkoutLogModel).where(WorkoutLogModel.user_id == str(user_id)))
            await session.commit()

    @staticmethod
    def _to_entity(row: WorkoutLogModel) -> WorkoutLog:
        return WorkoutLog(
            id=UUID(row.id),
            user_id=UUID(row.user_id),
            title=row.title,
            category=row.category,
            duration_min=row.duration_min,
            calories_kcal=row.calories_kcal,
            distance_km=row.distance_km,
            avg_bpm=row.avg_bpm,
            source=row.source,
            logged_at=row.logged_at,
        )


class SqlAlchemyMealRepository(SqlAlchemyRepositoryBase, BaseMealRepository):
    async def create(self, meal: MealLog) -> MealLog:
        async with self._session_factory() as session:
            session.add(
                MealLogModel(
                    id=str(meal.id),
                    user_id=str(meal.user_id),
                    title=meal.title,
                    meal_type=meal.meal_type,
                    calories_kcal=meal.macros.calories_kcal,
                    fat_g=meal.macros.fat_g,
                    protein_g=meal.macros.protein_g,
                    carbs_g=meal.macros.carbs_g,
                    fiber_g=meal.macros.fiber_g,
                    image_url=meal.image_url,
                    items_json=meal.items,
                    logged_at=meal.logged_at,
                )
            )
            await session.commit()
            return meal

    async def get_by_id(self, user_id: UUID, meal_id: UUID) -> MealLog | None:
        async with self._session_factory() as session:
            row = await session.get(MealLogModel, str(meal_id))
            if not row or row.user_id != str(user_id):
                return None
            return self._to_entity(row)

    async def list_by_date(self, user_id: UUID, target_date: date) -> list[MealLog]:
        return await self.list_by_range(user_id, target_date, target_date)

    async def list_by_range(self, user_id: UUID, start_date: date, end_date: date) -> list[MealLog]:
        start_dt = datetime.combine(start_date, time.min, tzinfo=timezone.utc)
        end_dt = datetime.combine(end_date, time.max, tzinfo=timezone.utc)
        async with self._session_factory() as session:
            stmt = (
                select(MealLogModel)
                .where(
                    and_(
                        MealLogModel.user_id == str(user_id),
                        MealLogModel.logged_at >= start_dt,
                        MealLogModel.logged_at <= end_dt,
                    )
                )
                .order_by(desc(MealLogModel.logged_at))
            )
            rows = (await session.execute(stmt)).scalars().all()
            return [self._to_entity(r) for r in rows]

    async def update(self, meal: MealLog) -> MealLog:
        async with self._session_factory() as session:
            row = await session.get(MealLogModel, str(meal.id))
            if row and row.user_id == str(meal.user_id):
                row.title = meal.title
                row.meal_type = meal.meal_type
                row.calories_kcal = meal.macros.calories_kcal
                row.fat_g = meal.macros.fat_g
                row.protein_g = meal.macros.protein_g
                row.carbs_g = meal.macros.carbs_g
                row.fiber_g = meal.macros.fiber_g
                row.image_url = meal.image_url
                row.items_json = meal.items
                await session.commit()
            return meal

    async def delete(self, user_id: UUID, meal_id: UUID) -> bool:
        async with self._session_factory() as session:
            row = await session.get(MealLogModel, str(meal_id))
            if not row or row.user_id != str(user_id):
                return False
            await session.delete(row)
            await session.commit()
            return True

    async def delete_by_user(self, user_id: UUID) -> None:
        async with self._session_factory() as session:
            await session.execute(delete(MealLogModel).where(MealLogModel.user_id == str(user_id)))
            await session.commit()

    @staticmethod
    def _to_entity(row: MealLogModel) -> MealLog:
        return MealLog(
            id=UUID(row.id),
            user_id=UUID(row.user_id),
            title=row.title,
            meal_type=row.meal_type,
            macros=MacroNutrients(
                calories_kcal=row.calories_kcal,
                fat_g=row.fat_g,
                protein_g=row.protein_g,
                carbs_g=row.carbs_g,
                fiber_g=row.fiber_g,
            ),
            image_url=row.image_url,
            items=list(row.items_json or []),
            logged_at=row.logged_at,
        )


class SqlAlchemySleepRepository(SqlAlchemyRepositoryBase, BaseSleepRepository):
    async def create(self, log: SleepLog) -> SleepLog:
        async with self._session_factory() as session:
            # Keep one primary sleep log per date (replace if exists)
            await session.execute(
                delete(SleepLogModel).where(
                    and_(
                        SleepLogModel.user_id == str(log.user_id),
                        SleepLogModel.sleep_date == log.sleep_date,
                    )
                )
            )
            session.add(
                SleepLogModel(
                    id=str(log.id),
                    user_id=str(log.user_id),
                    sleep_date=log.sleep_date,
                    bedtime=log.bedtime,
                    wake_time=log.wake_time,
                    duration_min=log.duration_min,
                    deep_min=log.deep_min,
                    rem_min=log.rem_min,
                    light_min=log.light_min,
                    awake_min=log.awake_min,
                    sleep_score=log.sleep_score,
                    avg_hr_bpm=log.avg_hr_bpm,
                    avg_hrv_ms=log.avg_hrv_ms,
                    notes=log.notes,
                    source=log.source,
                    logged_at=log.logged_at,
                )
            )
            await session.commit()
            return log

    async def get_by_id(self, user_id: UUID, sleep_id: UUID) -> SleepLog | None:
        async with self._session_factory() as session:
            row = await session.get(SleepLogModel, str(sleep_id))
            if not row or row.user_id != str(user_id):
                return None
            return self._to_entity(row)

    async def get_by_date(self, user_id: UUID, sleep_date: date) -> SleepLog | None:
        async with self._session_factory() as session:
            stmt = (
                select(SleepLogModel)
                .where(
                    and_(
                        SleepLogModel.user_id == str(user_id),
                        SleepLogModel.sleep_date == sleep_date,
                    )
                )
                .order_by(desc(SleepLogModel.logged_at))
                .limit(1)
            )
            row = (await session.execute(stmt)).scalar_one_or_none()
            return self._to_entity(row) if row else None

    async def list_by_range(
        self, user_id: UUID, start_date: date, end_date: date
    ) -> list[SleepLog]:
        async with self._session_factory() as session:
            stmt = (
                select(SleepLogModel)
                .where(
                    and_(
                        SleepLogModel.user_id == str(user_id),
                        SleepLogModel.sleep_date >= start_date,
                        SleepLogModel.sleep_date <= end_date,
                    )
                )
                .order_by(SleepLogModel.sleep_date.asc())
            )
            rows = (await session.execute(stmt)).scalars().all()
            return [self._to_entity(r) for r in rows]

    async def update(self, log: SleepLog) -> SleepLog:
        async with self._session_factory() as session:
            row = await session.get(SleepLogModel, str(log.id))
            if row and row.user_id == str(log.user_id):
                row.bedtime = log.bedtime
                row.wake_time = log.wake_time
                row.duration_min = log.duration_min
                row.deep_min = log.deep_min
                row.rem_min = log.rem_min
                row.light_min = log.light_min
                row.awake_min = log.awake_min
                row.sleep_score = log.sleep_score
                row.avg_hr_bpm = log.avg_hr_bpm
                row.avg_hrv_ms = log.avg_hrv_ms
                row.notes = log.notes
                await session.commit()
            return log

    async def delete(self, user_id: UUID, sleep_id: UUID) -> bool:
        async with self._session_factory() as session:
            row = await session.get(SleepLogModel, str(sleep_id))
            if not row or row.user_id != str(user_id):
                return False
            await session.delete(row)
            await session.commit()
            return True

    async def delete_by_user(self, user_id: UUID) -> None:
        async with self._session_factory() as session:
            await session.execute(delete(SleepLogModel).where(SleepLogModel.user_id == str(user_id)))
            await session.commit()

    @staticmethod
    def _to_entity(row: SleepLogModel) -> SleepLog:
        return SleepLog(
            id=UUID(row.id),
            user_id=UUID(row.user_id),
            sleep_date=row.sleep_date,
            bedtime=row.bedtime,
            wake_time=row.wake_time,
            duration_min=row.duration_min,
            deep_min=row.deep_min,
            rem_min=row.rem_min,
            light_min=row.light_min,
            awake_min=row.awake_min,
            sleep_score=row.sleep_score,
            avg_hr_bpm=row.avg_hr_bpm,
            avg_hrv_ms=row.avg_hrv_ms,
            notes=row.notes or "",
            source=row.source,
            logged_at=row.logged_at,
        )


class SqlAlchemyPlanRepository(SqlAlchemyRepositoryBase, BasePlanRepository):
    async def get_by_id(self, user_id: UUID, plan_id: UUID) -> DailyPlanItem | None:
        async with self._session_factory() as session:
            row = await session.get(DailyPlanModel, str(plan_id))
            if not row or row.user_id != str(user_id):
                return None
            return self._to_entity(row)

    async def list_by_date_and_module(
        self, user_id: UUID, plan_date: date, module: ModuleType
    ) -> list[DailyPlanItem]:
        async with self._session_factory() as session:
            stmt = (
                select(DailyPlanModel)
                .where(
                    and_(
                        DailyPlanModel.user_id == str(user_id),
                        DailyPlanModel.plan_date == plan_date,
                        DailyPlanModel.module == module.value,
                    )
                )
                .order_by(DailyPlanModel.sort_order.asc())
            )
            rows = (await session.execute(stmt)).scalars().all()
            return [self._to_entity(r) for r in rows]

    async def list_by_range(
        self, user_id: UUID, start_date: date, end_date: date
    ) -> list[DailyPlanItem]:
        async with self._session_factory() as session:
            stmt = (
                select(DailyPlanModel)
                .where(
                    and_(
                        DailyPlanModel.user_id == str(user_id),
                        DailyPlanModel.plan_date >= start_date,
                        DailyPlanModel.plan_date <= end_date,
                    )
                )
                .order_by(DailyPlanModel.plan_date.desc(), DailyPlanModel.sort_order.asc())
            )
            rows = (await session.execute(stmt)).scalars().all()
            return [self._to_entity(r) for r in rows]

    async def replace_for_date_and_module(
        self, user_id: UUID, plan_date: date, module: ModuleType, items: list[DailyPlanItem]
    ) -> list[DailyPlanItem]:
        async with self._session_factory() as session:
            await session.execute(
                delete(DailyPlanModel).where(
                    and_(
                        DailyPlanModel.user_id == str(user_id),
                        DailyPlanModel.plan_date == plan_date,
                        DailyPlanModel.module == module.value,
                    )
                )
            )
            for idx, item in enumerate(items):
                session.add(
                    DailyPlanModel(
                        id=str(item.id),
                        user_id=str(item.user_id),
                        plan_date=item.plan_date,
                        module=item.module.value,
                        title=item.title,
                        subtitle=item.subtitle,
                        target_value=item.target_value,
                        unit=item.unit,
                        is_completed=item.is_completed,
                        sort_order=idx,
                        linked_log_id=str(item.linked_log_id) if item.linked_log_id else None,
                        linked_log_type=item.linked_log_type,
                    )
                )
            await session.commit()
            return items

    async def create(self, item: DailyPlanItem) -> DailyPlanItem:
        async with self._session_factory() as session:
            session.add(
                DailyPlanModel(
                    id=str(item.id),
                    user_id=str(item.user_id),
                    plan_date=item.plan_date,
                    module=item.module.value,
                    title=item.title,
                    subtitle=item.subtitle,
                    target_value=item.target_value,
                    unit=item.unit,
                    is_completed=item.is_completed,
                    sort_order=item.sort_order,
                    linked_log_id=str(item.linked_log_id) if item.linked_log_id else None,
                    linked_log_type=item.linked_log_type,
                )
            )
            await session.commit()
            return item

    async def update(self, item: DailyPlanItem) -> DailyPlanItem:
        async with self._session_factory() as session:
            row = await session.get(DailyPlanModel, str(item.id))
            if row and row.user_id == str(item.user_id):
                row.title = item.title
                row.subtitle = item.subtitle
                row.target_value = item.target_value
                row.unit = item.unit
                row.is_completed = item.is_completed
                row.linked_log_id = str(item.linked_log_id) if item.linked_log_id else None
                row.linked_log_type = item.linked_log_type
                await session.commit()
            return item

    async def delete(self, user_id: UUID, plan_id: UUID) -> bool:
        async with self._session_factory() as session:
            row = await session.get(DailyPlanModel, str(plan_id))
            if not row or row.user_id != str(user_id):
                return False
            await session.delete(row)
            await session.commit()
            return True

    async def unlink_by_log_id(self, user_id: UUID, log_id: UUID) -> None:
        async with self._session_factory() as session:
            stmt = select(DailyPlanModel).where(
                and_(
                    DailyPlanModel.user_id == str(user_id),
                    DailyPlanModel.linked_log_id == str(log_id),
                )
            )
            rows = (await session.execute(stmt)).scalars().all()
            for row in rows:
                row.linked_log_id = None
                row.linked_log_type = None
                row.is_completed = False
            if rows:
                await session.commit()

    async def toggle(self, user_id: UUID, plan_id: UUID) -> DailyPlanItem | None:
        async with self._session_factory() as session:
            row = await session.get(DailyPlanModel, str(plan_id))
            if not row or row.user_id != str(user_id):
                return None
            row.is_completed = not row.is_completed
            await session.commit()
            return self._to_entity(row)

    async def delete_by_user(self, user_id: UUID) -> None:
        async with self._session_factory() as session:
            await session.execute(delete(DailyPlanModel).where(DailyPlanModel.user_id == str(user_id)))
            await session.commit()

    @staticmethod
    def _to_entity(row: DailyPlanModel) -> DailyPlanItem:
        return DailyPlanItem(
            id=UUID(row.id),
            user_id=UUID(row.user_id),
            plan_date=row.plan_date,
            module=ModuleType(row.module),
            title=row.title,
            subtitle=row.subtitle,
            target_value=row.target_value,
            unit=row.unit,
            is_completed=row.is_completed,
            sort_order=row.sort_order,
            linked_log_id=UUID(row.linked_log_id) if row.linked_log_id else None,
            linked_log_type=row.linked_log_type,
        )


class SqlAlchemyInsightRepository(SqlAlchemyRepositoryBase, BaseInsightRepository):
    async def get_cached(
        self, user_id: UUID, insight_date: date, module: ModuleType
    ) -> HealthInsight | None:
        async with self._session_factory() as session:
            stmt = (
                select(HealthInsightModel)
                .where(
                    and_(
                        HealthInsightModel.user_id == str(user_id),
                        HealthInsightModel.insight_date == insight_date,
                        HealthInsightModel.module == module.value,
                    )
                )
                .order_by(desc(HealthInsightModel.generated_at))
                .limit(1)
            )
            row = (await session.execute(stmt)).scalar_one_or_none()
            if not row:
                return None
            return HealthInsight(
                id=UUID(row.id),
                user_id=UUID(row.user_id),
                insight_date=row.insight_date,
                module=ModuleType(row.module),
                severity=InsightSeverity(row.severity),
                headline=row.headline,
                body=row.body,
                data_hash=row.data_hash,
                generated_at=row.generated_at,
            )

    async def save(self, insight: HealthInsight) -> HealthInsight:
        async with self._session_factory() as session:
            session.add(
                HealthInsightModel(
                    id=str(insight.id),
                    user_id=str(insight.user_id),
                    insight_date=insight.insight_date,
                    module=insight.module.value,
                    severity=insight.severity.value,
                    headline=insight.headline,
                    body=insight.body,
                    data_hash=insight.data_hash,
                    generated_at=insight.generated_at,
                )
            )
            await session.commit()
            return insight


class SqlAlchemyChatRepository(SqlAlchemyRepositoryBase, BaseChatRepository):
    async def create_session(self, chat_session: ChatSession) -> ChatSession:
        async with self._session_factory() as session:
            session.add(
                ChatSessionModel(
                    id=str(chat_session.id),
                    user_id=str(chat_session.user_id),
                    context_module=chat_session.context_module.value,
                    title=chat_session.title,
                    summary_text=chat_session.summary_text,
                    compacted_before_at=chat_session.compacted_before_at,
                    created_at=chat_session.created_at,
                    updated_at=chat_session.updated_at,
                )
            )
            await session.commit()
            return chat_session

    async def get_session(self, user_id: UUID, session_id: UUID) -> ChatSession | None:
        async with self._session_factory() as session:
            row = await session.get(ChatSessionModel, str(session_id))
            if not row or row.user_id != str(user_id):
                return None
            return self._session_to_entity(row)

    async def list_sessions(self, user_id: UUID, limit: int = 20) -> list[ChatSession]:
        async with self._session_factory() as session:
            stmt = (
                select(ChatSessionModel)
                .where(ChatSessionModel.user_id == str(user_id))
                .order_by(desc(ChatSessionModel.updated_at))
                .limit(limit)
            )
            rows = (await session.execute(stmt)).scalars().all()
            return [self._session_to_entity(r) for r in rows]

    async def add_message(self, message: ChatMessage) -> ChatMessage:
        async with self._session_factory() as session:
            session.add(
                ChatMessageModel(
                    id=str(message.id),
                    session_id=str(message.session_id),
                    role=message.role.value,
                    content=message.content,
                    attachments_json=message.attachments,
                    action_id=str(message.action_id) if message.action_id else None,
                    created_at=message.created_at,
                )
            )
            sess_row = await session.get(ChatSessionModel, str(message.session_id))
            if sess_row:
                sess_row.updated_at = datetime.now(timezone.utc)
            await session.commit()
            return message

    async def list_messages(self, session_id: UUID, limit: int = 200) -> list[ChatMessage]:
        async with self._session_factory() as session:
            stmt = (
                select(ChatMessageModel)
                .where(ChatMessageModel.session_id == str(session_id))
                .order_by(ChatMessageModel.created_at.asc())
                .limit(limit)
            )
            rows = (await session.execute(stmt)).scalars().all()
            return [self._msg_to_entity(r) for r in rows]

    async def list_uncompacted_messages(
        self, session_id: UUID, after_ts: datetime | None
    ) -> list[ChatMessage]:
        async with self._session_factory() as session:
            conditions = [ChatMessageModel.session_id == str(session_id)]
            if after_ts is not None:
                conditions.append(ChatMessageModel.created_at > after_ts)
            stmt = (
                select(ChatMessageModel)
                .where(and_(*conditions))
                .order_by(ChatMessageModel.created_at.asc())
            )
            rows = (await session.execute(stmt)).scalars().all()
            return [self._msg_to_entity(r) for r in rows]

    async def update_session_compaction(
        self, session_id: UUID, summary_text: str, compacted_before_at: datetime
    ) -> None:
        async with self._session_factory() as session:
            row = await session.get(ChatSessionModel, str(session_id))
            if row:
                row.summary_text = summary_text
                row.compacted_before_at = compacted_before_at
                await session.commit()

    @staticmethod
    def _msg_to_entity(r: ChatMessageModel) -> ChatMessage:
        return ChatMessage(
            id=UUID(r.id),
            session_id=UUID(r.session_id),
            role=ChatRole(r.role),
            content=r.content,
            attachments=list(r.attachments_json or []),
            action_id=UUID(r.action_id) if r.action_id else None,
            created_at=r.created_at,
        )

    @staticmethod
    def _session_to_entity(row: ChatSessionModel) -> ChatSession:
        return ChatSession(
            id=UUID(row.id),
            user_id=UUID(row.user_id),
            context_module=ModuleType(row.context_module),
            title=row.title,
            summary_text=row.summary_text or "",
            compacted_before_at=row.compacted_before_at,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )


class SqlAlchemyPendingActionRepository(SqlAlchemyRepositoryBase, BasePendingActionRepository):
    async def create(self, action: PendingAction) -> PendingAction:
        async with self._session_factory() as session:
            session.add(
                PendingActionModel(
                    id=str(action.id),
                    user_id=str(action.user_id),
                    session_id=str(action.session_id),
                    action_type=action.action_type.value,
                    payload_json=action.payload,
                    status=action.status.value,
                    created_at=action.created_at,
                    resolved_at=action.resolved_at,
                )
            )
            await session.commit()
            return action

    async def get_by_id(self, user_id: UUID, action_id: UUID) -> PendingAction | None:
        async with self._session_factory() as session:
            row = await session.get(PendingActionModel, str(action_id))
            if not row or row.user_id != str(user_id):
                return None
            return self._to_entity(row)

    async def list_by_ids(self, action_ids: list[UUID]) -> dict[UUID, PendingAction]:
        if not action_ids:
            return {}
        async with self._session_factory() as session:
            stmt = select(PendingActionModel).where(
                PendingActionModel.id.in_([str(aid) for aid in action_ids])
            )
            rows = (await session.execute(stmt)).scalars().all()
            return {UUID(r.id): self._to_entity(r) for r in rows}

    async def update(self, action: PendingAction) -> PendingAction:
        async with self._session_factory() as session:
            row = await session.get(PendingActionModel, str(action.id))
            if row and row.user_id == str(action.user_id):
                row.payload_json = action.payload
                row.status = action.status.value
                row.resolved_at = action.resolved_at
                await session.commit()
            return action

    @staticmethod
    def _to_entity(row: PendingActionModel) -> PendingAction:
        return PendingAction(
            id=UUID(row.id),
            user_id=UUID(row.user_id),
            session_id=UUID(row.session_id),
            action_type=ActionType(row.action_type),
            payload=dict(row.payload_json or {}),
            status=ActionStatus(row.status),
            created_at=row.created_at,
            resolved_at=row.resolved_at,
        )


class SqlAlchemyMemoryRepository(SqlAlchemyRepositoryBase, BaseMemoryRepository):
    async def create(self, entry: MemoryEntry) -> MemoryEntry:
        async with self._session_factory() as session:
            session.add(
                MemoryEntryModel(
                    id=str(entry.id),
                    user_id=str(entry.user_id),
                    category=entry.category.value,
                    content=entry.content,
                    embedding_json=entry.embedding,
                    confidence=entry.confidence,
                    created_at=entry.created_at,
                )
            )
            await session.commit()
            return entry

    async def update(self, entry: MemoryEntry) -> MemoryEntry:
        async with self._session_factory() as session:
            row = await session.get(MemoryEntryModel, str(entry.id))
            if row and row.user_id == str(entry.user_id):
                row.category = entry.category.value
                row.content = entry.content
                row.embedding_json = entry.embedding
                row.confidence = entry.confidence
                await session.commit()
            return entry

    async def list_all(self, user_id: UUID) -> list[MemoryEntry]:
        async with self._session_factory() as session:
            stmt = (
                select(MemoryEntryModel)
                .where(MemoryEntryModel.user_id == str(user_id))
                .order_by(desc(MemoryEntryModel.created_at))
            )
            rows = (await session.execute(stmt)).scalars().all()
            return [self._to_entity(r) for r in rows]

    async def search_similar(
        self, user_id: UUID, query_embedding: list[float], top_k: int = 5
    ) -> list[MemoryEntry]:
        entries = await self.list_all(user_id)
        if not query_embedding or not entries:
            return entries[:top_k]
        scored = sorted(
            entries,
            key=lambda item: self._cosine_similarity(query_embedding, item.embedding),
            reverse=True,
        )
        return scored[:top_k]

    async def delete(self, user_id: UUID, memory_id: UUID) -> bool:
        async with self._session_factory() as session:
            row = await session.get(MemoryEntryModel, str(memory_id))
            if not row or row.user_id != str(user_id):
                return False
            await session.delete(row)
            await session.commit()
            return True

    @staticmethod
    def _cosine_similarity(a: list[float], b: list[float]) -> float:
        if not a or not b or len(a) != len(b):
            return 0.0
        dot = sum(x * y for x, y in zip(a, b))
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(y * y for y in b))
        if norm_a == 0.0 or norm_b == 0.0:
            return 0.0
        return dot / (norm_a * norm_b)

    @staticmethod
    def _to_entity(row: MemoryEntryModel) -> MemoryEntry:
        return MemoryEntry(
            id=UUID(row.id),
            user_id=UUID(row.user_id),
            category=MemoryCategory(row.category),
            content=row.content,
            embedding=list(row.embedding_json or []),
            confidence=row.confidence,
            created_at=row.created_at,
        )
