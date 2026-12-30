from __future__ import annotations

from enum import Enum


class MetricType(str, Enum):
    HEART_RATE = "heart_rate"
    HRV = "hrv"
    VO2_MAX = "vo2_max"
    STEPS = "steps"
    STAND_HOUR = "stand_hour"
    ACTIVE_ENERGY = "active_energy"
    EXERCISE_TIME = "exercise_time"
    SLEEP_SCORE = "sleep_score"
    READINESS_SCORE = "readiness_score"


class ModuleType(str, Enum):
    OVERVIEW = "overview"
    FITNESS = "fitness"
    FOOD = "food"
    SLEEP = "sleep"
    READINESS = "readiness"


class InsightSeverity(str, Enum):
    WATCH = "watch"
    INFO = "info"
    POSITIVE = "positive"


class ChatRole(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


class ActionType(str, Enum):
    LOG_WORKOUT = "log_workout"
    LOG_MEAL = "log_meal"
    LOG_SLEEP = "log_sleep"
    UPDATE_PLAN = "update_plan"
    SAVE_MEMORY = "save_memory"


class ActionStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class MemoryCategory(str, Enum):
    PREFERENCE = "preference"
    ALLERGY = "allergy"
    INJURY = "injury"
    GOAL = "goal"
    ROUTINE = "routine"
