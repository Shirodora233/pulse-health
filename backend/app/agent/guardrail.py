from __future__ import annotations

import re

from app.domain.entities import PendingAction
from app.domain.enums import ActionType
from app.domain.value_objects import GuardrailResult


class SafetyGuardrail:
    """Medical red-flag detector and physical sanity validator for health actions."""

    EMERGENCY_PATTERNS: tuple[str, ...] = (
        r"chest\s*pain",
        r"shortness\s*of\s*breath",
        r"faint(ing|ed)?",
        r"suicid|self[- ]?harm",
        r"胸痛|胸闷|呼吸困难|晕厥|昏迷|心悸剧烈|自残|轻生",
    )

    EXTREME_DIET_PATTERNS: tuple[str, ...] = (
        r"(eat|consume)\s*(under|less than)\s*[1-7]\d{2}\s*kcal",
        r"starve|water\s*fast\s*for\s*[5-9]\d*\s*days",
        r"每天只吃\s*[1-7]\d{2}\s*大卡|绝食|催吐",
    )

    def inspect_input(self, text: str, locale: str = "zh-CN") -> GuardrailResult:
        lowered = text.lower()
        for pattern in self.EMERGENCY_PATTERNS:
            if re.search(pattern, lowered):
                msg = (
                    "Your message mentions potentially urgent symptoms. Pulse Health is a wellness companion and cannot provide medical diagnosis. Please seek immediate medical attention or call emergency services."
                    if locale.startswith("en")
                    else "你提到的症状可能涉及紧急医疗风险。Pulse Health 仅作为日常健康管理辅助工具，不能替代医疗诊断；如出现胸痛、呼吸困难或晕厥等情况，请立即就医或拨打急救电话。"
                )
                return GuardrailResult(is_safe=False, warning_message=msg, escalation_required=True)

        for pattern in self.EXTREME_DIET_PATTERNS:
            if re.search(pattern, lowered):
                msg = (
                    "I can't help plan extreme calorie restriction or unsafe fasting. I'd be happy to design a sustainable, balanced nutrition plan instead."
                    if locale.startswith("en")
                    else "为了你的健康安全，我无法协助制定极端节食或高风险断食方案。我可以帮你规划更可持续、营养均衡的饮食目标。"
                )
                return GuardrailResult(is_safe=False, warning_message=msg, escalation_required=False)

        return GuardrailResult(is_safe=True)

    def validate_action_payload(self, action: PendingAction) -> GuardrailResult:
        payload = action.payload
        if action.action_type == ActionType.LOG_WORKOUT:
            kcal = float(payload.get("calories_kcal", 0))
            duration = int(payload.get("duration_min", 0))
            if duration <= 0 or duration > 600 or kcal < 0 or kcal > 4000:
                return GuardrailResult(
                    is_safe=False,
                    warning_message="Workout duration or calories look outside normal physical bounds (1-600 min, 0-4000 kcal).",
                )
        elif action.action_type == ActionType.LOG_MEAL:
            kcal = float(payload.get("calories_kcal", 0))
            if kcal < 0 or kcal > 5000:
                return GuardrailResult(
                    is_safe=False,
                    warning_message="Meal calories look outside normal single-meal bounds (0-5000 kcal).",
                )
        return GuardrailResult(is_safe=True)
