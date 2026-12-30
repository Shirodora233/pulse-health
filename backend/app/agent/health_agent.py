from __future__ import annotations

import asyncio
import json
import re
from collections.abc import AsyncIterator
from datetime import date
from typing import Any
from uuid import UUID

from app.agent.compactor import ConversationCompactor
from app.agent.guardrail import SafetyGuardrail
from app.agent.plan_linker import PlanLogLinker
from app.agent.tools import ToolRegistry
from app.domain.entities import (
    ChatMessage,
    DailyPlanItem,
    MealLog,
    MemoryEntry,
    PendingAction,
    SleepLog,
    WorkoutLog,
)
from app.domain.enums import ActionType, ChatRole, MemoryCategory, ModuleType
from app.domain.repositories import (
    BaseChatRepository,
    BaseLLMProvider,
    BaseMealRepository,
    BaseMemoryRepository,
    BasePendingActionRepository,
    BasePlanRepository,
    BaseSleepRepository,
    BaseWorkoutRepository,
)
from app.domain.value_objects import AgentEvent, MacroNutrients


class MemoryManager:
    """Manages long-term personalized user memory extraction and semantic recall."""

    MEMORY_TRIGGERS: list[tuple[MemoryCategory, str]] = [
        (MemoryCategory.ALLERGY, r"(过敏|allergic|allergy|intolerant|不能吃)"),
        (MemoryCategory.INJURY, r"(膝盖|腰疼|受伤|扭伤|knee|back pain|injury|sore)"),
        (MemoryCategory.PREFERENCE, r"(喜欢吃|偏好|素食|不吃|prefer|vegetarian|vegan|love eating|dislike)"),
        (MemoryCategory.GOAL, r"(目标|减脂|增肌|马拉松|goal|lose weight|build muscle|marathon)"),
        (MemoryCategory.ROUTINE, r"(习惯|每天早上|晚上|熬夜|usually|every morning|bedtime)"),
    ]

    def __init__(self, memory_repo: BaseMemoryRepository, llm: BaseLLMProvider) -> None:
        self._memory_repo = memory_repo
        self._llm = llm

    async def recall(self, user_id: UUID, query: str, top_k: int = 4) -> list[MemoryEntry]:
        embedding = await self._llm.embed_text(query)
        return await self._memory_repo.search_similar(user_id, embedding, top_k=top_k)

    async def maybe_extract_and_save(self, user_id: UUID, user_text: str) -> MemoryEntry | None:
        """Offline/mock regex fallback used when no live LLM is configured."""
        if self._llm.is_live:
            return None
        for category, pattern in self.MEMORY_TRIGGERS:
            if re.search(pattern, user_text, flags=re.IGNORECASE):
                existing = await self._memory_repo.list_all(user_id)
                if any(e.content == user_text.strip() for e in existing):
                    return None
                embedding = await self._llm.embed_text(user_text)
                entry = MemoryEntry.create(
                    user_id=user_id,
                    category=category,
                    content=user_text.strip()[:240],
                    embedding=embedding,
                )
                return await self._memory_repo.create(entry)
        return None

    def schedule_background_extraction(
        self, user_id: UUID, user_text: str, assistant_text: str
    ) -> None:
        """Non-blocking background AI memory distillation and conflict resolution."""
        if not self._llm.is_live or not user_text.strip():
            return
        asyncio.create_task(self.extract_and_reconcile(user_id, user_text, assistant_text))

    async def extract_and_reconcile(
        self, user_id: UUID, user_text: str, assistant_text: str = ""
    ) -> list[dict[str, Any]]:
        """Uses live LLM to distill atomic durable facts and add/update/delete against existing memories."""
        if not self._llm.is_live or not user_text.strip():
            return []

        existing = await self._memory_repo.list_all(user_id)
        existing_map = {str(e.id): e for e in existing}
        existing_json = [
            {"id": str(e.id), "category": e.category.value, "content": e.content}
            for e in existing[:30]
        ]

        system_prompt = (
            "You are a long-term health memory curator. Analyze the user's latest message and extract ONLY "
            "durable, reusable personal facts (dietary preferences, allergies, injuries/physical limits, "
            "fitness/nutrition goals, daily routines). "
            "Ignore transient chit-chat, greetings, one-off meal/workout logs, or simple data queries. "
            "Compare against Existing Memories: "
            "- Use action 'add' for a genuinely new durable fact (concise atomic sentence in the user's language, max 80 chars). "
            "- Use action 'update' with the existing 'id' if the new fact refines or contradicts an existing memory (e.g. switching from fat loss to muscle gain). "
            "- Use action 'delete' with the existing 'id' if the user says a past condition/goal no longer applies. "
            "- Return {\"operations\": []} if nothing durable should be saved.\n"
            'Return STRICT JSON: {"operations":[{"action":"add|update|delete","id":"optional","category":"preference|allergy|injury|goal|routine","content":"atomic fact"}]}'
        )
        user_prompt = (
            f"Existing Memories: {json.dumps(existing_json, ensure_ascii=False)}\n"
            f"User Message: {user_text}\n"
            f"Assistant Reply Context: {assistant_text[:300]}"
        )

        applied: list[dict[str, Any]] = []
        try:
            res = await self._llm.complete_json(system_prompt, user_prompt)
            ops = res.get("operations") or []
            valid_cats = {c.value for c in MemoryCategory}
            for op in ops[:3]:
                action = str(op.get("action", "")).lower()
                cat_raw = str(op.get("category", "preference")).lower()
                category = MemoryCategory(cat_raw) if cat_raw in valid_cats else MemoryCategory.PREFERENCE
                content = str(op.get("content", "")).strip()[:200]
                target_id = str(op.get("id") or "").strip()

                if action == "add" and content:
                    if any(e.content == content for e in existing):
                        continue
                    emb = await self._llm.embed_text(content)
                    entry = MemoryEntry.create(user_id, category, content, emb)
                    await self._memory_repo.create(entry)
                    applied.append({"action": "add", "id": str(entry.id), "content": content})
                elif action == "update" and target_id in existing_map and content:
                    entry = existing_map[target_id]
                    entry.category = category
                    entry.content = content
                    entry.embedding = await self._llm.embed_text(content)
                    await self._memory_repo.update(entry)
                    applied.append({"action": "update", "id": target_id, "content": content})
                elif action == "delete" and target_id in existing_map:
                    await self._memory_repo.delete(user_id, UUID(target_id))
                    applied.append({"action": "delete", "id": target_id})
        except Exception:
            pass
        return applied


class ActionConfirmationManager:
    """Executes confirmed PendingActions and persists resulting domain entities."""

    def __init__(
        self,
        action_repo: BasePendingActionRepository,
        workout_repo: BaseWorkoutRepository,
        meal_repo: BaseMealRepository,
        plan_repo: BasePlanRepository,
        guardrail: SafetyGuardrail,
        plan_linker: PlanLogLinker | None = None,
        sleep_repo: BaseSleepRepository | None = None,
    ) -> None:
        self._action_repo = action_repo
        self._workout_repo = workout_repo
        self._meal_repo = meal_repo
        self._plan_repo = plan_repo
        self._guardrail = guardrail
        self._plan_linker = plan_linker
        self._sleep_repo = sleep_repo

    async def confirm(
        self, user_id: UUID, action_id: UUID, updated_payload: dict[str, Any] | None = None
    ) -> tuple[PendingAction, dict[str, Any]]:
        action = await self._action_repo.get_by_id(user_id, action_id)
        if not action:
            raise ValueError("Pending action not found")

        action.confirm(updated_payload)
        check = self._guardrail.validate_action_payload(action)
        if not check.is_safe:
            raise ValueError(check.warning_message)

        created_record: dict[str, Any] = {}
        p = action.payload

        if action.action_type == ActionType.LOG_WORKOUT:
            workout = WorkoutLog.create(
                user_id=user_id,
                title=str(p.get("title", "Workout")),
                category=str(p.get("category", "walk")),
                duration_min=int(p.get("duration_min", 20)),
                calories_kcal=float(p.get("calories_kcal", 95.0)),
                distance_km=float(p["distance_km"]) if p.get("distance_km") is not None else None,
                avg_bpm=int(p["avg_bpm"]) if p.get("avg_bpm") is not None else None,
                source="agent_confirmed",
            )
            await self._workout_repo.create(workout)
            linked_plan = (
                await self._plan_linker.match_and_link_workout(user_id, workout)
                if self._plan_linker
                else None
            )
            created_record = {
                "type": "workout",
                "id": str(workout.id),
                "title": workout.title,
                "calories_kcal": workout.calories_kcal,
                "duration_min": workout.duration_min,
                "linked_plan": linked_plan,
            }
        elif action.action_type == ActionType.LOG_MEAL:
            meal = MealLog.create(
                user_id=user_id,
                title=str(p.get("title", "Meal")),
                meal_type=str(p.get("meal_type", "meal")),
                macros=MacroNutrients(
                    calories_kcal=float(p.get("calories_kcal", 400.0)),
                    fat_g=float(p.get("fat_g", 14.0)),
                    protein_g=float(p.get("protein_g", 25.0)),
                    carbs_g=float(p.get("carbs_g", 45.0)),
                    fiber_g=float(p.get("fiber_g", 6.0)),
                ),
                image_url=p.get("image_url"),
                items=list(p.get("items", [])),
            )
            await self._meal_repo.create(meal)
            linked_plan = (
                await self._plan_linker.match_and_link_meal(user_id, meal)
                if self._plan_linker
                else None
            )
            created_record = {
                "type": "meal",
                "id": str(meal.id),
                "title": meal.title,
                "calories_kcal": meal.macros.calories_kcal,
                "linked_plan": linked_plan,
            }
        elif action.action_type == ActionType.LOG_SLEEP and self._sleep_repo:
            sdate = date.fromisoformat(str(p.get("sleep_date") or date.today().isoformat()))
            sleep_log = SleepLog.create(
                user_id=user_id,
                sleep_date=sdate,
                bedtime=str(p.get("bedtime") or "23:15"),
                wake_time=str(p.get("wake_time") or "07:00"),
                duration_min=int(p.get("duration_min", 450)),
                deep_min=int(p["deep_min"]) if p.get("deep_min") is not None else None,
                rem_min=int(p["rem_min"]) if p.get("rem_min") is not None else None,
                awake_min=int(p["awake_min"]) if p.get("awake_min") is not None else None,
                notes=str(p.get("notes") or ""),
                source="agent_confirmed",
            )
            await self._sleep_repo.create(sleep_log)
            created_record = {
                "type": "sleep",
                "id": str(sleep_log.id),
                "duration_min": sleep_log.duration_min,
                "sleep_score": sleep_log.sleep_score,
            }
        elif action.action_type == ActionType.UPDATE_PLAN:
            op = str(p.get("operation", "add")).lower()
            mod = ModuleType(str(p.get("module", ModuleType.FITNESS.value)))
            pdate = date.fromisoformat(str(p.get("plan_date", date.today().isoformat())))
            existing = await self._plan_repo.list_by_date_and_module(user_id, pdate, mod)
            target_id = str(p.get("plan_id") or "").strip()
            target_title = str(p.get("target_title") or p.get("title") or "").strip().lower()

            def _matches(item: DailyPlanItem) -> bool:
                if target_id and str(item.id) == target_id:
                    return True
                if target_title and target_title in item.title.lower():
                    return True
                return False

            if op == "toggle":
                matched = next((item for item in existing if _matches(item)), None)
                if matched:
                    await self._plan_repo.toggle(user_id, matched.id)
                    created_record = {"type": "plan", "operation": "toggle", "id": str(matched.id), "title": matched.title}
                else:
                    raise ValueError("Matching plan item not found to toggle")
            elif op == "delete":
                remaining = [item for item in existing if not _matches(item)]
                await self._plan_repo.replace_for_date_and_module(user_id, pdate, mod, remaining)
                created_record = {"type": "plan", "operation": "delete", "title": str(p.get("title") or target_title)}
            elif op == "replace":
                replaced = False
                updated_list: list[DailyPlanItem] = []
                for item in existing:
                    if not replaced and _matches(item):
                        item.title = str(p.get("title", item.title))
                        item.subtitle = str(p.get("subtitle", item.subtitle))
                        item.target_value = float(p.get("target_value", item.target_value))
                        item.unit = str(p.get("unit", item.unit))
                        replaced = True
                    updated_list.append(item)
                if not replaced:
                    updated_list.append(
                        DailyPlanItem.create(
                            user_id=user_id,
                            plan_date=pdate,
                            module=mod,
                            title=str(p.get("title", "Updated Plan Item")),
                            subtitle=str(p.get("subtitle", "")),
                            target_value=float(p.get("target_value", 0)),
                            unit=str(p.get("unit", "")),
                            sort_order=len(updated_list),
                        )
                    )
                await self._plan_repo.replace_for_date_and_module(user_id, pdate, mod, updated_list)
                created_record = {"type": "plan", "operation": "replace", "title": str(p.get("title", ""))}
            else:
                new_item = DailyPlanItem.create(
                    user_id=user_id,
                    plan_date=pdate,
                    module=mod,
                    title=str(p.get("title", "New Plan Item")),
                    subtitle=str(p.get("subtitle", "")),
                    target_value=float(p.get("target_value", 0)),
                    unit=str(p.get("unit", "")),
                    sort_order=len(existing),
                )
                await self._plan_repo.replace_for_date_and_module(user_id, pdate, mod, [*existing, new_item])
                created_record = {"type": "plan", "operation": "add", "id": str(new_item.id), "title": new_item.title}

        await self._action_repo.update(action)
        return action, created_record

    async def cancel(self, user_id: UUID, action_id: UUID) -> PendingAction:
        action = await self._action_repo.get_by_id(user_id, action_id)
        if not action:
            raise ValueError("Pending action not found")
        action.cancel()
        return await self._action_repo.update(action)


class HealthAgent:
    """Core pure OOP conversational health agent orchestrating tools, vision, memory, and SSE."""

    WORKOUT_KEYWORDS: tuple[str, ...] = (
        "walk", "run", "jog", "yoga", "stretch", "swim", "cycle", "cycling", "workout", "gym", "hiit",
        "散步", "快走", "步行", "跑步", "慢跑", "瑜伽", "拉伸", "游泳", "骑行", "健身", "训练", "运动",
    )
    MEAL_KEYWORDS: tuple[str, ...] = (
        "ate", "eat", "breakfast", "lunch", "dinner", "snack", "salad", "bowl", "coffee", "egg", "chicken", "salmon",
        "吃了", "早餐", "午饭", "午餐", "晚饭", "晚餐", "加餐", "沙拉", "鸡胸", "三文鱼", "米饭", "面条", "咖啡", "酸奶",
    )
    LOG_VERBS: tuple[str, ...] = ("log", "add", "record", "track", "did", "ate", "had", "记录", "记一下", "打卡", "刚", "吃了")

    FRIENDLY_TOOL_STATUS: dict[str, tuple[str, str]] = {
        "get_vitals_trend": ("正在翻看你近几天的体征变化...", "Looking through your recent vitals trend..."),
        "get_recent_meals": ("正在核对你最近的饮食记录...", "Checking your recent meal logs..."),
        "get_recent_workouts": ("正在翻找你最近的运动记录...", "Reviewing your recent workouts..."),
        "get_daily_plans": ("正在翻看你的今日与近期健康安排...", "Checking your daily health plans..."),
        "get_recent_sleep": ("正在翻看你近几晚的睡眠记录...", "Reviewing your recent sleep logs..."),
    }

    def __init__(
        self,
        llm: BaseLLMProvider,
        tool_registry: ToolRegistry,
        chat_repo: BaseChatRepository,
        guardrail: SafetyGuardrail,
        memory_manager: MemoryManager,
        compactor: ConversationCompactor | None = None,
    ) -> None:
        self._llm = llm
        self._tools = tool_registry
        self._chat_repo = chat_repo
        self._guardrail = guardrail
        self._memory = memory_manager
        self._compactor = compactor

    @staticmethod
    def _is_english(text: str) -> bool:
        has_cjk = bool(re.search(r"[\u4e00-\u9fff]", text))
        return not has_cjk and bool(re.search(r"[a-zA-Z]", text))

    async def stream_reply(
        self,
        user_id: UUID,
        session_id: UUID,
        user_message: str,
        context_module: ModuleType,
        image_bytes: bytes | None = None,
        image_mime: str = "image/jpeg",
        image_url: str | None = None,
        default_locale: str = "zh-CN",
    ) -> AsyncIterator[AgentEvent]:
        en = self._is_english(user_message) if user_message.strip() else default_locale.startswith("en")
        locale = "en-US" if en else "zh-CN"

        attachments = [{"type": "image", "url": image_url}] if image_url else []
        await self._chat_repo.add_message(
            ChatMessage.create(
                session_id=session_id,
                role=ChatRole.USER,
                content=user_message or ("[Photo uploaded]" if en else "[已上传餐食照片]"),
                attachments=attachments,
            )
        )

        # 1. Safety guardrail check
        safety = self._guardrail.inspect_input(user_message, locale=locale)
        if not safety.is_safe:
            await self._chat_repo.add_message(
                ChatMessage.create(session_id=session_id, role=ChatRole.ASSISTANT, content=safety.warning_message)
            )
            yield AgentEvent("text_delta", {"delta": safety.warning_message})
            yield AgentEvent("done", {"escalation": safety.escalation_required})
            return

        # 2. Load live health context & recall long-term memory
        ctx_tool = self._tools.get("query_health_context")
        ctx_result = await ctx_tool.execute(user_id, session_id, {})
        ctx = ctx_result.data
        memories = await self._memory.recall(user_id, user_message or "nutrition meal")
        saved_mem = await self._memory.maybe_extract_and_save(user_id, user_message)
        if saved_mem:
            yield AgentEvent(
                "memory_saved",
                {"id": str(saved_mem.id), "category": saved_mem.category.value, "content": saved_mem.content},
            )

        # 3. Multimodal Meal Photo Recognition Flow
        if image_bytes:
            estimated = await self._llm.analyze_meal_image(user_message, image_bytes, image_mime)
            estimated["image_url"] = image_url
            meal_tool = self._tools.get("log_meal")
            tool_res = await meal_tool.execute(user_id, session_id, estimated)
            title = tool_res.data["title"]
            kcal = int(round(tool_res.data["calories_kcal"]))
            p = int(round(tool_res.data["protein_g"]))
            f = int(round(tool_res.data["fat_g"]))
            c = int(round(tool_res.data["carbs_g"]))
            reply_text = (
                f"I analyzed your meal photo as **{title}** (~{kcal} kcal · {p}g P · {f}g F · {c}g C). Ready to add it to today's Food log?"
                if en
                else f"我识别出这餐大约是 **{title}**（约 {kcal} kcal · 蛋白质 {p}g · 脂肪 {f}g · 碳水 {c}g）。确认后我将帮你写入今日饮食记录："
            )
            async for chunk in self._llm.stream_text([{"role": "assistant", "content": reply_text}]):
                yield AgentEvent("text_delta", {"delta": chunk})
            yield AgentEvent(
                "action_card",
                {
                    "action_id": tool_res.pending_action_id,
                    "action_type": ActionType.LOG_MEAL.value,
                    "status": "pending",
                    "summary": tool_res.summary,
                    "payload": tool_res.data,
                },
            )
            quick_replies = (
                ["Confirm meal", "Log a 20 min walk"]
                if en
                else ["确认记录这餐", "记录 20 分钟晚间散步"]
            )
            yield AgentEvent("quick_replies", {"items": quick_replies})
            await self._chat_repo.add_message(
                ChatMessage.create(
                    session_id=session_id,
                    role=ChatRole.ASSISTANT,
                    content=reply_text,
                    action_id=UUID(tool_res.pending_action_id) if tool_res.pending_action_id else None,
                )
            )
            yield AgentEvent("done", {})
            return

        # 4. Live LLM Native Function Calling Path (Pre-injected Today Context + Multi-turn Read/Write Tools)
        if self._llm.is_live:
            mem_text = "; ".join(m.content for m in memories) if memories else ("None yet" if en else "暂无")
            if self._compactor:
                summary_text, history_msgs = await self._compactor.prepare_context(user_id, session_id)
            else:
                summary_text = ""
                raw_hist = await self._chat_repo.list_messages(session_id, limit=20)
                history_msgs = [
                    {"role": h.role.value, "content": h.content}
                    for h in raw_hist
                    if h.role in (ChatRole.USER, ChatRole.ASSISTANT)
                ]

            summary_block = f"\nEarlier Conversation Summary: {summary_text}" if summary_text else ""
            system_prompt = (
                "You are Pulse Health AI, an empathetic, concise personal health companion. "
                "Never diagnose medical conditions. Always reply in the same language as the user. "
                "Format your reply using clean Markdown (bold, lists, tables when helpful). "
                "When presenting trends, multi-metric comparisons, or daily goal progress, you SHOULD embed 1 to 3 "
                "Intelligent UI visual cards using fenced ```ui code blocks containing STRICT valid JSON (no comments). "
                "IMPORTANT: NEVER use ```ui blocks to draw fake confirmation cards or pending logs! "
                "```ui is ONLY for read-only data visualizations. "
                "Whenever the user wants to log/record/add a workout, meal, sleep, or plan item (or asks for a confirmation card), "
                "you MUST call the real function tool (log_workout, log_meal, log_sleep, or update_daily_plan) — the app automatically renders the interactive Confirm/Cancel card from your tool call.\n"
                "Supported ```ui card schemas:\n"
                '1. Smooth Trend Line Chart: {"type":"line_chart","title":"HRV 趋势","metric":"HRV","value":"31","unit":"ms","color":"#0068DA","points":[{"label":"12/24","value":44},{"label":"12/30","value":31}]}\n'
                '2. Multi-Metric KPI Grid: {"type":"kpi_grid","title":"核心体征","items":[{"label":"静息心率","value":"68","unit":"bpm","delta":"典型区间","trend":"neutral"},{"label":"恢复期 HRV","value":"31","unit":"ms","delta":"↓ 15 ms","trend":"down"}]}\n'
                '3. Progress Ring Card: {"type":"progress_ring","title":"每日活动目标","percent":81,"center_label":"目标进度","headline":"活动热量","current":"244","target":"300","unit":"kcal","color":"#34C759"}\n'
                '4. Macro/Metric Bar List: {"type":"bar_list","title":"今日营养分布","items":[{"label":"蛋白质","value":96,"target":130,"unit":"g","color":"#34C759"}]}\n'
                "Today's live summary (including today_heart_samples with intra-day timestamps) is pre-injected below. "
                "CRITICAL: Always treat Today's Live Summary as the single source of truth; if earlier conversation messages mention outdated numbers from before a data refresh, ignore the old numbers and use Today's Live Summary. "
                "If the user asks about multi-day trends, past days, or specific meal/workout/sleep/plan details, "
                "call the read-only query tools (get_vitals_trend, get_recent_meals, get_recent_workouts, get_recent_sleep, get_daily_plans). "
                "When the user wants to log a workout, log a meal, or add to Today's Plan, "
                "you MUST call the write tool (log_workout, log_meal, or update_daily_plan) with realistic estimates.\n"
                f"Today's Live Summary: {json.dumps(ctx, ensure_ascii=False)}\n"
                f"User Long-Term Memory: {mem_text}\n"
                f"Active Module: {context_module.value}"
                f"{summary_block}"
            )
            messages_payload: list[dict[str, Any]] = [
                {"role": "system", "content": system_prompt},
                *history_msgs,
            ]

            schemas = self._tools.openai_schemas()
            direct_content = ""

            # Bounded ReAct loop: supports chaining read-only query tools before final answer or HITL write tool
            nudged_missing_tool = False
            for _round in range(4):
                llm_result = await self._llm.chat_with_tools(messages_payload, schemas)
                tool_calls = llm_result.get("tool_calls") or []
                direct_content = llm_result.get("content") or ""

                if not tool_calls:
                    # Self-healing guard: if model promised a confirmation card in text without invoking a tool, nudge it once
                    promised_card = bool(
                        re.search(
                            r"(下方卡片|确认卡片|点击确认|确认写入|Ready to add|confirm below|confirmation card)",
                            direct_content,
                            flags=re.IGNORECASE,
                        )
                    )
                    if promised_card and not nudged_missing_tool:
                        nudged_missing_tool = True
                        messages_payload.append({"role": "assistant", "content": direct_content})
                        messages_payload.append(
                            {
                                "role": "user",
                                "content": (
                                    "[System Guard] You mentioned a confirmation card in text without invoking a tool. "
                                    "You MUST call the appropriate function tool (log_workout, log_meal, or update_daily_plan) right now."
                                ),
                            }
                        )
                        continue
                    break

                # Check if any tool call is a HITL write tool (requires user confirmation)
                write_call = None
                for call in tool_calls:
                    fn = call.get("function", {}).get("name", "")
                    if fn in self._tools.list_names() and self._tools.get(fn).requires_confirmation:
                        write_call = call
                        break

                if write_call:
                    fn_name = write_call.get("function", {}).get("name", "")
                    raw_args = write_call.get("function", {}).get("arguments", "{}")
                    try:
                        parsed_args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
                    except json.JSONDecodeError:
                        parsed_args = {}

                    tool_res = await self._tools.get(fn_name).execute(user_id, session_id, parsed_args)
                    confirm_prompt = (
                        f"You just queued a pending action ({fn_name}): {json.dumps(tool_res.data, ensure_ascii=False)}. "
                        "Write a concise, friendly 1-2 sentence confirmation message in the user's language asking them to confirm."
                    )
                    full_parts: list[str] = []
                    async for delta in self._llm.stream_text(
                        [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_message},
                            {"role": "system", "content": confirm_prompt},
                        ]
                    ):
                        full_parts.append(delta)
                        yield AgentEvent("text_delta", {"delta": delta})

                    final_text = "".join(full_parts) or tool_res.summary
                    action_type_map = {
                        "log_workout": ActionType.LOG_WORKOUT.value,
                        "log_meal": ActionType.LOG_MEAL.value,
                        "log_sleep": ActionType.LOG_SLEEP.value,
                        "update_daily_plan": ActionType.UPDATE_PLAN.value,
                    }
                    yield AgentEvent(
                        "action_card",
                        {
                            "action_id": tool_res.pending_action_id,
                            "action_type": action_type_map.get(fn_name, ActionType.LOG_WORKOUT.value),
                            "status": "pending",
                            "summary": tool_res.summary,
                            "payload": tool_res.data,
                        },
                    )
                    quick_replies = (
                        ["How are my rings today?", "Suggest a 30 min workout"]
                        if en
                        else ["我今天三环怎么样？", "推荐 30 分钟运动"]
                    )
                    yield AgentEvent("quick_replies", {"items": quick_replies})
                    await self._chat_repo.add_message(
                        ChatMessage.create(
                            session_id=session_id,
                            role=ChatRole.ASSISTANT,
                            content=final_text,
                            action_id=UUID(tool_res.pending_action_id) if tool_res.pending_action_id else None,
                        )
                    )
                    yield AgentEvent("done", {})
                    return

                # Otherwise execute all read-only query tools and feed observations back to LLM
                messages_payload.append(
                    {
                        "role": "assistant",
                        "content": direct_content,
                        "tool_calls": tool_calls,
                    }
                )
                for call in tool_calls:
                    call_id = call.get("id", "call_read")
                    fn_name = call.get("function", {}).get("name", "")
                    raw_args = call.get("function", {}).get("arguments", "{}")
                    try:
                        parsed_args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
                    except json.JSONDecodeError:
                        parsed_args = {}
                    if fn_name in self._tools.list_names():
                        zh_hint, en_hint = self.FRIENDLY_TOOL_STATUS.get(
                            fn_name,
                            ("正在核对你的健康记录...", "Checking your health records..."),
                        )
                        yield AgentEvent("tool_status", {"text": en_hint if en else zh_hint})
                        tool_res = await self._tools.get(fn_name).execute(user_id, session_id, parsed_args)
                        obs_content = json.dumps(tool_res.data, ensure_ascii=False)
                    else:
                        obs_content = json.dumps({"error": f"Unknown tool {fn_name}"})
                    messages_payload.append(
                        {
                            "role": "tool",
                            "tool_call_id": call_id,
                            "content": obs_content,
                        }
                    )

            # Stream final synthesized response
            if direct_content:
                for idx in range(0, len(direct_content), 16):
                    yield AgentEvent("text_delta", {"delta": direct_content[idx : idx + 16]})
                final_text = direct_content
            else:
                full_parts = []
                async for delta in self._llm.stream_text(
                    [m for m in messages_payload if m.get("role") in ("system", "user", "assistant") and m.get("content")]
                ):
                    full_parts.append(delta)
                    yield AgentEvent("text_delta", {"delta": delta})
                final_text = "".join(full_parts)

            quick_replies = (
                ["Log a 20 min evening walk", "Show my 7-day HRV trend", "What did I eat today?"]
                if en
                else ["记录 20 分钟晚间散步", "看下我近 7 天 HRV 趋势", "我今天具体吃了什么？"]
            )
            yield AgentEvent("quick_replies", {"items": quick_replies})
            await self._chat_repo.add_message(
                ChatMessage.create(session_id=session_id, role=ChatRole.ASSISTANT, content=final_text)
            )
            self._memory.schedule_background_extraction(user_id, user_message, final_text)
            if self._compactor:
                await self._compactor.schedule_background_if_needed(user_id, session_id)
            yield AgentEvent("done", {})
            return

        # 5. Offline Mock Fallback Path (Regex Intent Routing when LLM_PROVIDER=mock)
        lowered = user_message.lower()
        has_log_verb = any(v in lowered for v in self.LOG_VERBS)
        has_workout = any(k in lowered for k in self.WORKOUT_KEYWORDS)
        has_meal = any(k in lowered for k in self.MEAL_KEYWORDS)

        if has_log_verb and has_workout:
            workout_args = self._parse_workout_intent(user_message, en)
            tool_res = await self._tools.get("log_workout").execute(user_id, session_id, workout_args)
            kcal = int(round(tool_res.data["calories_kcal"]))
            dur = tool_res.data["duration_min"]
            title = tool_res.data["title"]
            reply_text = (
                f"Got it — I've queued a {dur}-minute {title.lower()} (~{kcal} kcal). Ready to add it to today's Fitness log?"
                if en
                else f"收到 — 我已为你准备好 **{title}**（{dur} 分钟，预计消耗 ~{kcal} kcal）。确认添加到今日运动记录吗？"
            )
            async for chunk in self._llm.stream_text([{"role": "assistant", "content": reply_text}]):
                yield AgentEvent("text_delta", {"delta": chunk})
            yield AgentEvent(
                "action_card",
                {
                    "action_id": tool_res.pending_action_id,
                    "action_type": ActionType.LOG_WORKOUT.value,
                    "status": "pending",
                    "summary": tool_res.summary,
                    "payload": tool_res.data,
                },
            )
            quick_replies = (
                [f"Confirm {dur} min walk", "Suggest a 30 min workout"]
                if en
                else [f"确认记录 {dur} 分钟", "推荐 30 分钟运动"]
            )
            yield AgentEvent("quick_replies", {"items": quick_replies})
            await self._chat_repo.add_message(
                ChatMessage.create(
                    session_id=session_id,
                    role=ChatRole.ASSISTANT,
                    content=reply_text,
                    action_id=UUID(tool_res.pending_action_id) if tool_res.pending_action_id else None,
                )
            )
            yield AgentEvent("done", {})
            return

        if has_log_verb and has_meal:
            meal_args = self._parse_meal_intent(user_message, en)
            tool_res = await self._tools.get("log_meal").execute(user_id, session_id, meal_args)
            kcal = int(round(tool_res.data["calories_kcal"]))
            title = tool_res.data["title"]
            reply_text = (
                f"Got it — I've estimated **{title}** at ~{kcal} kcal. Ready to add it to today's Food log?"
                if en
                else f"好的 — 我估算 **{title}** 约为 {kcal} kcal（蛋白 {int(tool_res.data['protein_g'])}g · 碳水 {int(tool_res.data['carbs_g'])}g · 脂肪 {int(tool_res.data['fat_g'])}g）。确认加入今日饮食记录吗？"
            )
            async for chunk in self._llm.stream_text([{"role": "assistant", "content": reply_text}]):
                yield AgentEvent("text_delta", {"delta": chunk})
            yield AgentEvent(
                "action_card",
                {
                    "action_id": tool_res.pending_action_id,
                    "action_type": ActionType.LOG_MEAL.value,
                    "status": "pending",
                    "summary": tool_res.summary,
                    "payload": tool_res.data,
                },
            )
            quick_replies = (
                ["Confirm meal", "How are my macros today?"]
                if en
                else ["确认记录这餐", "我今天营养均衡吗？"]
            )
            yield AgentEvent("quick_replies", {"items": quick_replies})
            await self._chat_repo.add_message(
                ChatMessage.create(
                    session_id=session_id,
                    role=ChatRole.ASSISTANT,
                    content=reply_text,
                    action_id=UUID(tool_res.pending_action_id) if tool_res.pending_action_id else None,
                )
            )
            yield AgentEvent("done", {})
            return

        # 5. Conversational Q&A backed by live health context + long-term memory
        mem_text = "; ".join(m.content for m in memories) if memories else ("None yet" if en else "暂无")
        reply_text = self._compose_contextual_fallback(user_message, ctx, mem_text, en)
        system_prompt = (
            "You are Pulse Health AI, an empathetic, concise personal health companion. "
            "Never diagnose medical conditions. Use exact numbers from the live user context below.\n"
            f"Live Context: {ctx}\nUser Long-Term Memory: {mem_text}\nActive Module: {context_module.value}"
        )

        # If a live external LLM is configured, stream directly from it; MockLLMProvider streams reply_text
        messages_for_llm = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ]
        full_reply_parts: list[str] = []
        if self._llm.__class__.__name__ == "MockLLMProvider":
            async for chunk in self._llm.stream_text([{"role": "assistant", "content": reply_text}]):
                full_reply_parts.append(chunk)
                yield AgentEvent("text_delta", {"delta": chunk})
        else:
            async for chunk in self._llm.stream_text(messages_for_llm):
                full_reply_parts.append(chunk)
                yield AgentEvent("text_delta", {"delta": chunk})

        final_text = "".join(full_reply_parts) or reply_text
        quick_replies = (
            ["Log a 20 min evening walk", "Suggest a 30 min workout", "How are my macros today?"]
            if en
            else ["记录 20 分钟晚间散步", "推荐 30 分钟运动", "我今天饮食达标吗？"]
        )
        yield AgentEvent("quick_replies", {"items": quick_replies})
        await self._chat_repo.add_message(
            ChatMessage.create(session_id=session_id, role=ChatRole.ASSISTANT, content=final_text)
        )
        yield AgentEvent("done", {})

    @staticmethod
    def _parse_workout_intent(text: str, en: bool) -> dict[str, Any]:
        dur_match = re.search(r"(\d+)\s*(min|minute|minutes|分钟|分)", text, flags=re.IGNORECASE)
        duration = int(dur_match.group(1)) if dur_match else 20
        lowered = text.lower()
        if any(k in lowered for k in ("run", "jog", "跑")):
            return {"title": "Evening Run" if en else "慢跑训练", "category": "run", "duration_min": duration}
        if any(k in lowered for k in ("yoga", "stretch", "瑜伽", "拉伸")):
            return {"title": "Mobility Stretch" if en else "舒缓拉伸", "category": "stretch", "duration_min": duration}
        if any(k in lowered for k in ("cycle", "bike", "骑行")):
            return {"title": "Cycling Session" if en else "骑行训练", "category": "cycling", "duration_min": duration}
        return {"title": "Evening Walk" if en else "晚间散步", "category": "walk", "duration_min": duration}

    @staticmethod
    def _parse_meal_intent(text: str, en: bool) -> dict[str, Any]:
        lowered = text.lower()
        if any(k in lowered for k in ("salmon", "三文鱼")):
            return {
                "title": "Grilled Salmon Bowl" if en else "香煎三文鱼能量碗",
                "meal_type": "lunch",
                "calories_kcal": 620.0,
                "protein_g": 42.0,
                "fat_g": 22.0,
                "carbs_g": 54.0,
                "fiber_g": 8.0,
            }
        if any(k in lowered for k in ("salad", "chicken", "沙拉", "鸡胸")):
            return {
                "title": "Chicken Protein Salad" if en else "鸡胸肉高蛋白沙拉",
                "meal_type": "lunch",
                "calories_kcal": 430.0,
                "protein_g": 38.0,
                "fat_g": 14.0,
                "carbs_g": 34.0,
                "fiber_g": 9.0,
            }
        if any(k in lowered for k in ("yogurt", "酸奶", "早餐", "breakfast", "egg", "蛋")):
            return {
                "title": "Greek Yogurt & Eggs" if en else "高蛋白轻食早餐",
                "meal_type": "breakfast",
                "calories_kcal": 360.0,
                "protein_g": 26.0,
                "fat_g": 12.0,
                "carbs_g": 35.0,
                "fiber_g": 5.0,
            }
        clean_title = re.sub(r"^(log|add|record|记录|记一下|刚吃了|吃了)\s*", "", text.strip(), flags=re.IGNORECASE)
        return {
            "title": (clean_title[:40] or ("Balanced Meal" if en else "均衡正餐")),
            "meal_type": "meal",
            "calories_kcal": 480.0,
            "protein_g": 28.0,
            "fat_g": 16.0,
            "carbs_g": 55.0,
            "fiber_g": 7.0,
        }

    @staticmethod
    def _compose_contextual_fallback(
        user_message: str, ctx: dict[str, Any], mem_text: str, en: bool
    ) -> str:
        rings = ctx["rings"]
        macros = ctx["macros"]
        heart = ctx["heart"]
        lowered = user_message.lower()

        if any(k in lowered for k in ("hrv", "heart", "vital", "心率", "体征")):
            if en:
                return (
                    f"Your latest heart rate is {heart['latest_bpm']} BPM (range {heart['min_bpm']}–{heart['max_bpm']} BPM) "
                    f"and your recovery HRV is {heart['latest_hrv_ms']} ms ({heart['hrv_status']} vs your {heart['hrv_baseline_ms']} ms baseline). "
                    "Prioritize hydration, light mobility, and an early bedtime tonight."
                )
            return (
                f"你最新心率为 {heart['latest_bpm']} BPM（今日区间 {heart['min_bpm']}–{heart['max_bpm']} BPM），"
                f"恢复期 HRV 为 {heart['latest_hrv_ms']} ms（对比近 7 日基线 {heart['hrv_baseline_ms']} ms：{heart['hrv_status']}）。"
                "建议今晚注意补水、以轻度拉伸替代高强度冲刺，并保证充足睡眠。"
            )

        if any(k in lowered for k in ("food", "meal", "macro", "calorie", "饮食", "热量", "蛋白", "吃")):
            remaining = max(int(ctx["calorie_goal"] - macros["calories_kcal"]), 0)
            if en:
                return (
                    f"Today you've logged {int(macros['calories_kcal'])} of {int(ctx['calorie_goal'])} kcal "
                    f"({int(macros['protein_g'])}g protein · {int(macros['fat_g'])}g fat · {int(macros['carbs_g'])}g carbs · {int(macros['fiber_g'])}g fiber). "
                    f"You have about {remaining} kcal remaining."
                )
            return (
                f"今日已记录摄入 {int(macros['calories_kcal'])} / {int(ctx['calorie_goal'])} kcal"
                f"（蛋白质 {int(macros['protein_g'])}g · 脂肪 {int(macros['fat_g'])}g · 碳水 {int(macros['carbs_g'])}g · 膳食纤维 {int(macros['fiber_g'])}g），"
                f"距离目标还有约 {remaining} kcal 空间。"
            )

        rem_ex = max(int(rings["exercise_goal"] - rings["exercise_min"]), 0)
        if en:
            return (
                f"You've burned {int(rings['move_kcal'])} of {int(rings['move_goal'])} active calories and closed "
                f"{rings['stand_hrs']} of {rings['stand_goal']} stand hours. "
                f"A brisk {max(rem_ex, 15)}-minute walk will close your Exercise ring."
            )
        return (
            f"今天已消耗 {int(rings['move_kcal'])} / {int(rings['move_goal'])} 活动大卡，"
            f"完成 {rings['stand_hrs']} / {rings['stand_goal']} 站立小时，步数 {ctx['steps']:,} 步。"
            f"再进行一次 {max(rem_ex, 15)} 分钟快走就能顺利闭合锻炼环！"
        )
