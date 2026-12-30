from __future__ import annotations

from datetime import date, datetime, timezone
from statistics import mean

from app.domain.entities import MealLog, VitalRecord, WorkoutLog
from app.domain.enums import InsightSeverity, MetricType
from app.domain.value_objects import (
    ActivityRings,
    DailyGoals,
    HeartVitalsSummary,
    MacroNutrients,
)


class RingProgressCalculator:
    """Domain service that computes daily Move/Exercise/Stand rings and step counts."""

    def calculate(
        self,
        workouts: list[WorkoutLog],
        vitals: list[VitalRecord],
        goals: DailyGoals,
    ) -> tuple[ActivityRings, int]:
        workout_kcal = sum(w.calories_kcal for w in workouts)
        workout_min = sum(w.duration_min for w in workouts)

        steps_values = [v.value for v in vitals if v.metric_type == MetricType.STEPS]
        steps = int(max(steps_values)) if steps_values else 0

        stand_values = [v.value for v in vitals if v.metric_type == MetricType.STAND_HOUR]
        stand_hrs = int(max(stand_values)) if stand_values else 0

        active_energy_values = [v.value for v in vitals if v.metric_type == MetricType.ACTIVE_ENERGY]
        hk_active_kcal = round(max(active_energy_values), 1) if active_energy_values else 0.0

        exercise_time_values = [v.value for v in vitals if v.metric_type == MetricType.EXERCISE_TIME]
        hk_exercise_min = int(round(max(exercise_time_values))) if exercise_time_values else 0

        # Steps also contribute passive active burn (~0.035 kcal/step) capped sensibly
        passive_kcal = round(steps * 0.035, 1)
        total_move = round(max(workout_kcal + passive_kcal, hk_active_kcal), 1)
        total_exercise = max(workout_min, hk_exercise_min)

        rings = ActivityRings(
            move_kcal=total_move,
            move_goal=goals.move_goal_kcal,
            exercise_min=total_exercise,
            exercise_goal=goals.exercise_goal_min,
            stand_hrs=stand_hrs,
            stand_goal=goals.stand_goal_hrs,
        )
        return rings, steps


class NutritionBalanceEvaluator:
    """Domain service that aggregates meal macros and evaluates nutritional balance."""

    def aggregate(self, meals: list[MealLog]) -> MacroNutrients:
        total = MacroNutrients()
        for meal in meals:
            total = total.add(meal.macros)
        return total

    def summarize(
        self,
        totals: MacroNutrients,
        goals: DailyGoals,
        display_name: str,
        locale: str = "zh-CN",
    ) -> tuple[str, str]:
        cal_ratio = totals.calories_kcal / max(goals.calorie_goal_kcal, 1.0)
        protein_ratio = totals.protein_g / max(goals.protein_goal_g, 1.0)

        if locale.startswith("en"):
            if totals.calories_kcal == 0:
                return (
                    "Ready to Fuel",
                    f"No meals logged yet today, {display_name}. Tell me what you eat or snap a photo to track macros effortlessly.",
                )
            if 0.75 <= cal_ratio <= 1.1 and protein_ratio >= 0.75:
                return (
                    "Balanced Intake",
                    f"You're right on track with your daily nutrition, {display_name}. Protein and healthy fats are well balanced across your meals.",
                )
            if cal_ratio > 1.1:
                return (
                    "Slightly Over Target",
                    f"You're above your {int(goals.calorie_goal_kcal)} kcal target today. Consider a lighter, high-fiber dinner or a brisk walk.",
                )
            return (
                "Room to Fuel",
                f"You've logged {int(totals.calories_kcal)} of {int(goals.calorie_goal_kcal)} kcal. Adding lean protein and fiber will help hit your goals.",
            )

        if totals.calories_kcal == 0:
            return (
                "开启今日饮食记录",
                f"{display_name}，今天还没有记录餐食。直接告诉我你吃了什么，或拍张照片即可自动估算营养素。",
            )
        if 0.75 <= cal_ratio <= 1.1 and protein_ratio >= 0.75:
            return (
                "营养摄入均衡",
                f"{display_name}，你今天的营养节奏非常稳健，蛋白质与优质脂肪分布均衡，继续保持。",
            )
        if cal_ratio > 1.1:
            return (
                "热量略高于目标",
                f"今日已摄入 {int(totals.calories_kcal)} kcal（目标 {int(goals.calorie_goal_kcal)} kcal），建议下一餐以清淡高纤维为主，或配合轻度步行消耗。",
            )
        return (
            "仍有充足营养空间",
            f"今日已摄入 {int(totals.calories_kcal)} / {int(goals.calorie_goal_kcal)} kcal，适当补充优质蛋白与膳食纤维会让状态更稳。",
        )


class AnomalyDetector:
    """Domain service that evaluates heart vitals against 7-day baselines."""

    def build_heart_summary(
        self,
        day_vitals: list[VitalRecord],
        baseline_vitals: list[VitalRecord],
    ) -> HeartVitalsSummary:
        hr_records = sorted(
            [v for v in day_vitals if v.metric_type == MetricType.HEART_RATE],
            key=lambda x: x.recorded_at,
        )
        hrv_records = sorted(
            [v for v in day_vitals if v.metric_type == MetricType.HRV],
            key=lambda x: x.recorded_at,
        )
        vo2_records = sorted(
            [v for v in (day_vitals + baseline_vitals) if v.metric_type == MetricType.VO2_MAX],
            key=lambda x: x.recorded_at,
        )

        latest_bpm = int(round(hr_records[-1].value)) if hr_records else 72
        min_bpm = int(round(min(v.value for v in hr_records))) if hr_records else 54
        max_bpm = int(round(max(v.value for v in hr_records))) if hr_records else 108
        daytime_avg = int(round(mean(v.value for v in hr_records))) if hr_records else 68

        latest_hrv = int(round(hrv_records[-1].value)) if hrv_records else 42
        baseline_hrv_values = [v.value for v in baseline_vitals if v.metric_type == MetricType.HRV]
        hrv_baseline = int(round(mean(baseline_hrv_values))) if baseline_hrv_values else 44
        hrv_delta = latest_hrv - hrv_baseline

        if hrv_delta <= -8:
            hrv_status = f"{abs(hrv_delta)}ms Below"
        elif hrv_delta >= 8:
            hrv_status = f"{hrv_delta}ms Above"
        else:
            hrv_status = "Typical"

        vo2_max = round(vo2_records[-1].value, 1) if vo2_records else 43.8
        vo2_level = "High" if vo2_max >= 42.0 else ("Above Average" if vo2_max >= 36.0 else "Fair")

        updated_label = "Just now"
        if hr_records:
            delta_min = max(
                int((datetime.now(timezone.utc) - hr_records[-1].recorded_at.replace(tzinfo=timezone.utc)).total_seconds() // 60),
                1,
            )
            updated_label = f"{delta_min}m ago" if delta_min < 60 else f"{delta_min // 60}h ago"

        return HeartVitalsSummary(
            latest_bpm=latest_bpm,
            min_bpm=min_bpm,
            max_bpm=max_bpm,
            daytime_avg_bpm=daytime_avg,
            daytime_status="Typical" if 55 <= daytime_avg <= 85 else "Elevated",
            latest_hrv_ms=latest_hrv,
            hrv_baseline_ms=hrv_baseline,
            hrv_delta_ms=hrv_delta,
            hrv_status=hrv_status,
            vo2_max=vo2_max,
            vo2_level=vo2_level,
            updated_label=updated_label,
        )

    def build_overview_insight(
        self,
        heart: HeartVitalsSummary,
        rings: ActivityRings,
        locale: str = "zh-CN",
    ) -> tuple[InsightSeverity, str, str]:
        if heart.hrv_delta_ms <= -8:
            if locale.startswith("en"):
                return (
                    InsightSeverity.WATCH,
                    "Something to Watch",
                    "Your heart rate variability is at the low end of its typical range. This can be due to many things such as recent activity or stress.",
                )
            return (
                InsightSeverity.WATCH,
                "值得关注",
                f"你的心率变异性（HRV {heart.latest_hrv_ms} ms）低于近期基线 {abs(heart.hrv_delta_ms)} ms，可能与近期训练负荷、睡眠或压力有关，建议今日以中低强度恢复为主。",
            )

        if rings.move_ratio() >= 1.0 and rings.exercise_ratio() >= 1.0:
            if locale.startswith("en"):
                return (
                    InsightSeverity.POSITIVE,
                    "Strong Momentum",
                    "Your vitals look steady and you've already closed your Move and Exercise rings today. Great recovery balance!",
                )
            return (
                InsightSeverity.POSITIVE,
                "状态极佳",
                "今日各项体征平稳，且活动与锻炼双环已闭合，保持当前恢复与补水节奏即可。",
            )

        remaining_min = max(rings.exercise_goal - rings.exercise_min, 0)
        if locale.startswith("en"):
            return (
                InsightSeverity.INFO,
                "Steady Baseline",
                f"Your daytime vitals are in your typical range. A brisk {max(remaining_min, 15)}-minute walk will give your Exercise ring a strong boost.",
            )
        return (
            InsightSeverity.INFO,
            "体征平稳",
            f"今日心率与 HRV 均处于常规区间。安排一次 {max(remaining_min, 15)} 分钟快走即可有效推进锻炼环。",
        )


class CalorieEstimator:
    """Domain service estimating calories burned by workout category and user weight."""

    MET_TABLE: dict[str, float] = {
        "walk": 3.8,
        "walking": 3.8,
        "brisk_walk": 4.5,
        "run": 8.5,
        "running": 8.5,
        "cycling": 6.8,
        "yoga": 3.0,
        "stretch": 2.5,
        "recovery": 2.5,
        "strength": 5.2,
        "hiit": 9.0,
        "swim": 7.5,
    }

    def estimate_workout_calories(self, category: str, duration_min: int, weight_kg: float) -> float:
        key = category.lower().strip()
        met = self.MET_TABLE.get(key, 4.2)
        # Standard ACSM formula: kcal = MET * 3.5 * weight_kg / 200 * minutes
        kcal = met * 3.5 * max(weight_kg, 40.0) / 200.0 * max(duration_min, 1)
        return round(kcal, 1)

    @staticmethod
    def today_utc() -> date:
        return datetime.now(timezone.utc).date()
