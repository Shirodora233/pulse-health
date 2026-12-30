from __future__ import annotations

import csv
import io
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from app.domain.entities import VitalRecord, WorkoutLog
from app.domain.enums import MetricType
from app.domain.repositories import BaseWearableAdapter


class SimulatedWearableAdapter(BaseWearableAdapter):
    """Generates realistic 7-day wearable vitals matching the Pulse Health prototype."""

    source_name: str = "simulator"

    def parse_records(self, user_id: UUID, raw_payload: dict[str, Any]) -> list[VitalRecord]:
        scenario = str(raw_payload.get("scenario", "hrv_watch"))
        days = int(raw_payload.get("days", 7))
        now = datetime.now(timezone.utc)
        records: list[VitalRecord] = []

        for offset in range(days - 1, -1, -1):
            day_dt = (now - timedelta(days=offset)).replace(hour=9, minute=0, second=0, microsecond=0)
            is_today = offset == 0

            # Baseline 6 previous days
            hrv_val = 44.0 + (offset % 3) * 2.0
            hr_samples = [52.0, 62.0, 68.0, 74.0, 98.0, 72.0]
            steps_val = 4820.0 + (offset * 420)
            stand_val = 11.0
            sleep_score = 78.0
            readiness_score = 8.0

            if is_today:
                if scenario == "hrv_watch":
                    hrv_val = 31.0
                    hr_samples = [50.0, 58.0, 68.0, 76.0, 108.0, 84.0, 74.0, 93.0]
                    steps_val = 2401.0
                    stand_val = 9.0
                    sleep_score = 74.0
                    readiness_score = 7.0
                elif scenario == "high_intensity":
                    hrv_val = 48.0
                    hr_samples = [50.0, 62.0, 74.0, 112.0, 148.0, 126.0, 94.0, 82.0]
                    steps_val = 9640.0
                    stand_val = 12.0
                    sleep_score = 85.0
                    readiness_score = 9.0
                elif scenario == "goal_reached":
                    hrv_val = 51.0
                    hr_samples = [48.0, 56.0, 66.0, 98.0, 118.0, 88.0, 74.0, 70.0]
                    steps_val = 8420.0
                    stand_val = 12.0
                    sleep_score = 88.0
                    readiness_score = 9.0

            sample_count = len(hr_samples)
            for idx, bpm in enumerate(hr_samples):
                if is_today:
                    # Strictly in the past up to (now - 1 min) so latest_bpm is always accurate
                    steps_back = sample_count - 1 - idx
                    ts = (now - timedelta(minutes=1)) if steps_back == 0 else (now - timedelta(minutes=steps_back * 45))
                else:
                    ts = day_dt + timedelta(hours=idx * 2)
                records.append(
                    VitalRecord.create(
                        user_id=user_id,
                        metric_type=MetricType.HEART_RATE,
                        value=bpm,
                        unit="BPM",
                        source=self.source_name,
                        recorded_at=ts,
                    )
                )

            records.extend(
                [
                    VitalRecord.create(
                        user_id=user_id,
                        metric_type=MetricType.HRV,
                        value=hrv_val,
                        unit="ms",
                        source=self.source_name,
                        recorded_at=day_dt + timedelta(hours=1),
                    ),
                    VitalRecord.create(
                        user_id=user_id,
                        metric_type=MetricType.VO2_MAX,
                        value=43.8,
                        unit="mL/kg/min",
                        source=self.source_name,
                        recorded_at=day_dt + timedelta(hours=2),
                    ),
                    VitalRecord.create(
                        user_id=user_id,
                        metric_type=MetricType.STEPS,
                        value=steps_val,
                        unit="steps",
                        source=self.source_name,
                        recorded_at=day_dt + timedelta(hours=4),
                    ),
                    VitalRecord.create(
                        user_id=user_id,
                        metric_type=MetricType.STAND_HOUR,
                        value=stand_val,
                        unit="hrs",
                        source=self.source_name,
                        recorded_at=day_dt + timedelta(hours=5),
                    ),
                    VitalRecord.create(
                        user_id=user_id,
                        metric_type=MetricType.SLEEP_SCORE,
                        value=sleep_score,
                        unit="score",
                        source=self.source_name,
                        recorded_at=day_dt,
                    ),
                    VitalRecord.create(
                        user_id=user_id,
                        metric_type=MetricType.READINESS_SCORE,
                        value=readiness_score,
                        unit="score",
                        source=self.source_name,
                        recorded_at=day_dt,
                    ),
                ]
            )

        return records


class FileImportAdapter(BaseWearableAdapter):
    """Parses JSON or CSV health exports into standard VitalRecord entities."""

    source_name: str = "file_import"

    def parse_records(self, user_id: UUID, raw_payload: dict[str, Any]) -> list[VitalRecord]:
        fmt = str(raw_payload.get("format", "json")).lower()
        records: list[VitalRecord] = []

        if fmt == "csv":
            csv_text = str(raw_payload.get("content", ""))
            reader = csv.DictReader(io.StringIO(csv_text))
            rows = list(reader)
        else:
            rows = list(raw_payload.get("records", []))

        for row in rows:
            metric_raw = str(row.get("metric_type", "")).strip().lower()
            if metric_raw not in {m.value for m in MetricType}:
                continue
            recorded_raw = row.get("recorded_at")
            recorded_at = (
                datetime.fromisoformat(str(recorded_raw).replace("Z", "+00:00"))
                if recorded_raw
                else datetime.now(timezone.utc)
            )
            records.append(
                VitalRecord.create(
                    user_id=user_id,
                    metric_type=MetricType(metric_raw),
                    value=float(row.get("value", 0.0)),
                    unit=str(row.get("unit", "")),
                    source=self.source_name,
                    recorded_at=recorded_at,
                )
            )
        return records


class AppleHealthWebhookAdapter(BaseWearableAdapter):
    """Adapter for Apple HealthKit / iOS App / Auto Export webhook payloads."""

    source_name: str = "apple_health_webhook"

    METRIC_MAP: dict[str, tuple[MetricType, str]] = {
        "heart_rate": (MetricType.HEART_RATE, "BPM"),
        "heart_rate_variability": (MetricType.HRV, "ms"),
        "heart_rate_variability_sdnn": (MetricType.HRV, "ms"),
        "vo2_max": (MetricType.VO2_MAX, "mL/kg/min"),
        "step_count": (MetricType.STEPS, "steps"),
        "apple_stand_hour": (MetricType.STAND_HOUR, "hrs"),
        "apple_stand_time": (MetricType.STAND_HOUR, "hrs"),
        "active_energy_burned": (MetricType.ACTIVE_ENERGY, "kcal"),
        "apple_exercise_time": (MetricType.EXERCISE_TIME, "min"),
        "sleep_analysis": (MetricType.SLEEP_SCORE, "score"),
    }

    def parse_records(self, user_id: UUID, raw_payload: dict[str, Any]) -> list[VitalRecord]:
        metrics = raw_payload.get("data", {}).get("metrics", [])
        records: list[VitalRecord] = []
        for metric in metrics:
            name = str(metric.get("name", "")).strip().lower()
            if name not in self.METRIC_MAP:
                continue
            mtype, default_unit = self.METRIC_MAP[name]
            units = str(metric.get("units", default_unit))
            for point in metric.get("data", []):
                val = point.get("qty")
                if val is None:
                    val = point.get("Avg")
                if val is None:
                    val = point.get("value")
                if val is None:
                    continue
                numeric_val = float(val)
                normalized_unit = units
                if mtype == MetricType.SLEEP_SCORE and units.lower() in {"hr", "hrs", "hour", "hours"}:
                    numeric_val = round(min(max((numeric_val / 8.0) * 100.0, 10.0), 100.0), 1)
                    normalized_unit = "score"
                elif mtype == MetricType.SLEEP_SCORE and units.lower() in {"min", "mins", "minute", "minutes"}:
                    numeric_val = round(min(max((numeric_val / 480.0) * 100.0, 10.0), 100.0), 1)
                    normalized_unit = "score"
                elif name == "apple_stand_time" and units.lower() in {"min", "mins", "minute", "minutes"}:
                    numeric_val = round(numeric_val / 60.0, 1)
                    normalized_unit = "hrs"
                date_str = point.get("date")
                recorded_at = (
                    datetime.fromisoformat(str(date_str).replace("Z", "+00:00"))
                    if date_str
                    else datetime.now(timezone.utc)
                )
                records.append(
                    VitalRecord.create(
                        user_id=user_id,
                        metric_type=mtype,
                        value=numeric_val,
                        unit=normalized_unit,
                        source=self.source_name,
                        recorded_at=recorded_at,
                    )
                )
        return records

    def parse_workouts(self, user_id: UUID, raw_payload: dict[str, Any]) -> list[WorkoutLog]:
        workouts_raw = raw_payload.get("data", {}).get("workouts", [])
        workouts: list[WorkoutLog] = []
        for item in workouts_raw:
            title = str(item.get("title") or item.get("name") or "Apple Health Workout").strip()
            category = str(item.get("category") or "other").strip().lower()
            duration_raw = item.get("duration_min")
            if duration_raw is None and item.get("duration") is not None:
                duration_raw = float(item["duration"]) / 60.0
            duration_min = max(1, int(round(float(duration_raw or 1))))
            calories = float(item.get("calories_kcal") or item.get("activeEnergyBurned") or 0.0)
            distance_raw = item.get("distance_km")
            distance_km = float(distance_raw) if distance_raw is not None else None
            avg_bpm_raw = item.get("avg_bpm")
            avg_bpm = int(round(float(avg_bpm_raw))) if avg_bpm_raw is not None else None
            date_str = item.get("logged_at") or item.get("start_date") or item.get("start")
            logged_at = (
                datetime.fromisoformat(str(date_str).replace("Z", "+00:00"))
                if date_str
                else datetime.now(timezone.utc)
            )
            workouts.append(
                WorkoutLog.create(
                    user_id=user_id,
                    title=title,
                    category=category,
                    duration_min=duration_min,
                    calories_kcal=round(calories, 1),
                    distance_km=round(distance_km, 2) if distance_km is not None else None,
                    avg_bpm=avg_bpm,
                    source=self.source_name,
                    logged_at=logged_at,
                )
            )
        return workouts


class WearableAdapterRegistry:
    """Registry mapping ingestion source names to BaseWearableAdapter instances."""

    def __init__(self, adapters: list[BaseWearableAdapter]) -> None:
        self._adapters: dict[str, BaseWearableAdapter] = {a.source_name: a for a in adapters}

    def get(self, source_name: str) -> BaseWearableAdapter:
        adapter = self._adapters.get(source_name)
        if not adapter:
            raise ValueError(f"Unsupported wearable adapter: {source_name}")
        return adapter
