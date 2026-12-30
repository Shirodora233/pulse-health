from __future__ import annotations

import json
from datetime import date
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse

from app.agent.health_agent import ActionConfirmationManager, HealthAgent
from app.agent.plan_advisor import ProactivePlanAdvisor
from app.application.services import (
    AuthService,
    DataIngestionService,
    HealthDashboardService,
    ProfileService,
)
from app.core.security import JwtTokenService
from app.domain.entities import ChatSession, MemoryEntry, User
from app.domain.enums import MemoryCategory, ModuleType
from app.domain.repositories import (
    BaseChatRepository,
    BaseFileStorage,
    BaseMemoryRepository,
    BasePendingActionRepository,
    BaseUserRepository,
)
from app.presentation.schemas import (
    ApplyProactivePlanRequest,
    ConfirmActionRequest,
    CreateChatSessionRequest,
    CreateMealRequest,
    CreateMemoryRequest,
    CreatePlanRequest,
    CreateSleepRequest,
    CreateWorkoutRequest,
    DemoAuthRequest,
    ImportDataRequest,
    LoginRequest,
    ProactiveSuggestionRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    SimulateDataRequest,
    UpdateMealRequest,
    UpdatePlanRequest,
    UpdateSleepRequest,
    UpdateWorkoutRequest,
)


class CurrentUserResolver:
    """Callable OOP dependency resolving the authenticated User from Bearer JWT."""

    def __init__(self, jwt_service: JwtTokenService, user_repo: BaseUserRepository) -> None:
        self._jwt = jwt_service
        self._user_repo = user_repo

    async def __call__(self, authorization: str | None = Header(default=None)) -> User:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing Bearer token")
        token = authorization.split(" ", 1)[1].strip()
        try:
            user_id = self._jwt.decode_user_id(token)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
        user = await self._user_repo.get_by_id(user_id)
        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
        return user


class AuthController:
    """Class-based router for registration, login, and one-click Demo."""

    def __init__(self, auth_service: AuthService, registration_enabled: bool = False) -> None:
        self._auth = auth_service
        self._registration_enabled = registration_enabled
        self.router = APIRouter(prefix="/auth", tags=["Auth"])
        self.router.add_api_route("/register", self.register, methods=["POST"])
        self.router.add_api_route("/login", self.login, methods=["POST"])
        self.router.add_api_route("/demo", self.demo, methods=["POST"])

    async def register(self, body: RegisterRequest) -> dict[str, Any]:
        if not self._registration_enabled:
            raise HTTPException(status_code=403, detail="Registration is currently disabled")
        try:
            user, token = await self._auth.register(
                body.email, body.password, body.display_name, body.locale
            )
            return self._auth_response(user, token)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    async def login(self, body: LoginRequest) -> dict[str, Any]:
        try:
            user, token = await self._auth.login(body.email, body.password)
            return self._auth_response(user, token)
        except ValueError as exc:
            raise HTTPException(status_code=401, detail=str(exc)) from exc

    async def demo(self, body: DemoAuthRequest) -> dict[str, Any]:
        if not self._registration_enabled:
            raise HTTPException(status_code=403, detail="Demo access is currently disabled; please sign in")
        user, token = await self._auth.create_demo_session(locale=body.locale)
        return self._auth_response(user, token)

    @staticmethod
    def _auth_response(user: User, token: str) -> dict[str, Any]:
        return {
            "access_token": token,
            "token_type": "bearer",
            "user": {
                "id": str(user.id),
                "email": user.email,
                "display_name": user.display_name,
                "is_demo": user.is_demo,
                "locale": user.locale,
                "theme": user.theme,
            },
        }


class ProfileController:
    """Class-based router for profile, daily goals, and long-term memories."""

    def __init__(
        self,
        profile_service: ProfileService,
        memory_repo: BaseMemoryRepository,
        auth_dep: CurrentUserResolver,
    ) -> None:
        self._profile = profile_service
        self._memory_repo = memory_repo
        self._auth_dep = auth_dep
        self.router = APIRouter(tags=["Profile & Memory"])
        self.router.add_api_route("/profile", self.get_profile, methods=["GET"])
        self.router.add_api_route("/profile", self.update_profile, methods=["PUT"])
        self.router.add_api_route("/memories", self.list_memories, methods=["GET"])
        self.router.add_api_route("/memories/{memory_id}", self.delete_memory, methods=["DELETE"])

    async def get_profile(self, user: User = Depends()) -> dict[str, Any]:
        # Bound dynamically in build_router
        return self._serialize_profile(user)

    async def update_profile(self, body: ProfileUpdateRequest, user: User = Depends()) -> dict[str, Any]:
        updated = await self._profile.update_profile(user.id, body.model_dump(exclude_none=True))
        return self._serialize_profile(updated)

    async def list_memories(self, user: User = Depends()) -> list[dict[str, Any]]:
        entries = await self._memory_repo.list_all(user.id)
        return [
            {
                "id": str(e.id),
                "category": e.category.value,
                "content": e.content,
                "confidence": e.confidence,
                "created_at": e.created_at.isoformat(),
            }
            for e in entries
        ]

    async def delete_memory(self, memory_id: UUID, user: User = Depends()) -> dict[str, bool]:
        deleted = await self._memory_repo.delete(user.id, memory_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Memory not found")
        return {"deleted": True}

    def build_router(self) -> APIRouter:
        router = APIRouter(tags=["Profile & Memory"])
        auth_dep = self._auth_dep

        @router.get("/profile")
        async def _get(user: User = Depends(auth_dep)) -> dict[str, Any]:
            return self._serialize_profile(user)

        @router.put("/profile")
        async def _put(body: ProfileUpdateRequest, user: User = Depends(auth_dep)) -> dict[str, Any]:
            updated = await self._profile.update_profile(user.id, body.model_dump(exclude_none=True))
            return self._serialize_profile(updated)

        @router.get("/memories")
        async def _list_mem(user: User = Depends(auth_dep)) -> list[dict[str, Any]]:
            return await self.list_memories(user=user)

        @router.post("/memories")
        async def _create_mem(
            body: CreateMemoryRequest, user: User = Depends(auth_dep)
        ) -> dict[str, Any]:
            valid_cats = {c.value for c in MemoryCategory}
            cat = MemoryCategory(body.category) if body.category in valid_cats else MemoryCategory.PREFERENCE
            entry = MemoryEntry.create(user.id, cat, body.content)
            await self._memory_repo.create(entry)
            return {
                "id": str(entry.id),
                "category": entry.category.value,
                "content": entry.content,
                "confidence": entry.confidence,
                "created_at": entry.created_at.isoformat(),
            }

        @router.delete("/memories/{memory_id}")
        async def _del_mem(memory_id: UUID, user: User = Depends(auth_dep)) -> dict[str, bool]:
            return await self.delete_memory(memory_id=memory_id, user=user)

        return router

    @staticmethod
    def _serialize_profile(user: User) -> dict[str, Any]:
        p = user.profile
        return {
            "id": str(user.id),
            "email": user.email,
            "display_name": user.display_name,
            "is_demo": user.is_demo,
            "locale": user.locale,
            "theme": user.theme,
            "gender": p.gender if p else "unspecified",
            "birth_year": p.birth_year if p else 1995,
            "height_cm": p.height_cm if p else 172.0,
            "weight_kg": p.weight_kg if p else 68.0,
            "goals": {
                "move_goal_kcal": p.goals.move_goal_kcal if p else 300.0,
                "exercise_goal_min": p.goals.exercise_goal_min if p else 30,
                "stand_goal_hrs": p.goals.stand_goal_hrs if p else 12,
                "steps_goal": p.goals.steps_goal if p else 8000,
                "calorie_goal_kcal": p.goals.calorie_goal_kcal if p else 2000.0,
                "fat_goal_g": p.goals.fat_goal_g if p else 65.0,
                "protein_goal_g": p.goals.protein_goal_g if p else 130.0,
                "carbs_goal_g": p.goals.carbs_goal_g if p else 230.0,
                "fiber_goal_g": p.goals.fiber_goal_g if p else 30.0,
            },
        }


class HealthController:
    """Class-based router for Insights, Fitness, Food Intake, and Daily Plans."""

    def __init__(
        self,
        dashboard: HealthDashboardService,
        auth_dep: CurrentUserResolver,
        plan_advisor: ProactivePlanAdvisor | None = None,
    ) -> None:
        self._dashboard = dashboard
        self._auth_dep = auth_dep
        self._plan_advisor = plan_advisor

    @staticmethod
    def _parse_date(date_str: str | None) -> date:
        if not date_str:
            return date.today()
        return date.fromisoformat(date_str)

    def build_router(self) -> APIRouter:
        router = APIRouter(tags=["Health Modules"])
        auth_dep = self._auth_dep

        @router.get("/insights/overview")
        async def _overview(
            date_param: str | None = Query(default=None, alias="date"),
            accept_language: str | None = Header(default=None),
            user: User = Depends(auth_dep),
        ) -> dict[str, Any]:
            locale = accept_language or user.locale
            return await self._dashboard.get_overview(user.id, self._parse_date(date_param), locale)

        @router.post("/insights/generate")
        async def _generate_insight(
            module: str = Query(default="overview"),
            date_param: str | None = Query(default=None, alias="date"),
            accept_language: str | None = Header(default=None),
            user: User = Depends(auth_dep),
        ) -> dict[str, Any]:
            locale = accept_language or user.locale
            mod = ModuleType(module) if module in {m.value for m in ModuleType} else ModuleType.OVERVIEW
            return await self._dashboard.generate_module_insight(
                user.id, self._parse_date(date_param), mod, locale
            )

        @router.get("/fitness/daily")
        async def _fitness_daily(
            date_param: str | None = Query(default=None, alias="date"),
            accept_language: str | None = Header(default=None),
            user: User = Depends(auth_dep),
        ) -> dict[str, Any]:
            locale = accept_language or user.locale
            return await self._dashboard.get_fitness_daily(user.id, self._parse_date(date_param), locale)

        @router.post("/fitness/workouts")
        async def _create_workout(
            body: CreateWorkoutRequest, user: User = Depends(auth_dep)
        ) -> dict[str, Any]:
            return await self._dashboard.create_workout(user.id, body.model_dump())

        @router.patch("/fitness/workouts/{workout_id}")
        async def _update_workout(
            workout_id: UUID, body: UpdateWorkoutRequest, user: User = Depends(auth_dep)
        ) -> dict[str, Any]:
            item = await self._dashboard.update_workout(
                user.id, workout_id, body.model_dump(exclude_none=True)
            )
            if not item:
                raise HTTPException(status_code=404, detail="Workout not found")
            return item

        @router.delete("/fitness/workouts/{workout_id}")
        async def _delete_workout(workout_id: UUID, user: User = Depends(auth_dep)) -> dict[str, bool]:
            ok = await self._dashboard.delete_workout(user.id, workout_id)
            if not ok:
                raise HTTPException(status_code=404, detail="Workout not found")
            return {"deleted": True}

        @router.get("/food/daily")
        async def _food_daily(
            date_param: str | None = Query(default=None, alias="date"),
            accept_language: str | None = Header(default=None),
            user: User = Depends(auth_dep),
        ) -> dict[str, Any]:
            locale = accept_language or user.locale
            return await self._dashboard.get_food_daily(user.id, self._parse_date(date_param), locale)

        @router.post("/food/meals")
        async def _create_meal(body: CreateMealRequest, user: User = Depends(auth_dep)) -> dict[str, Any]:
            return await self._dashboard.create_meal(user.id, body.model_dump())

        @router.patch("/food/meals/{meal_id}")
        async def _update_meal(
            meal_id: UUID, body: UpdateMealRequest, user: User = Depends(auth_dep)
        ) -> dict[str, Any]:
            item = await self._dashboard.update_meal(
                user.id, meal_id, body.model_dump(exclude_none=True)
            )
            if not item:
                raise HTTPException(status_code=404, detail="Meal not found")
            return item

        @router.delete("/food/meals/{meal_id}")
        async def _delete_meal(meal_id: UUID, user: User = Depends(auth_dep)) -> dict[str, bool]:
            ok = await self._dashboard.delete_meal(user.id, meal_id)
            if not ok:
                raise HTTPException(status_code=404, detail="Meal not found")
            return {"deleted": True}

        @router.get("/sleep/daily")
        async def _sleep_daily(
            date_param: str | None = Query(default=None, alias="date"),
            accept_language: str | None = Header(default=None),
            user: User = Depends(auth_dep),
        ) -> dict[str, Any]:
            locale = accept_language or user.locale
            return await self._dashboard.get_sleep_daily(user.id, self._parse_date(date_param), locale)

        @router.post("/sleep/logs")
        async def _create_sleep(body: CreateSleepRequest, user: User = Depends(auth_dep)) -> dict[str, Any]:
            return await self._dashboard.create_sleep_log(user.id, body.model_dump())

        @router.patch("/sleep/logs/{sleep_id}")
        async def _update_sleep(
            sleep_id: UUID, body: UpdateSleepRequest, user: User = Depends(auth_dep)
        ) -> dict[str, Any]:
            item = await self._dashboard.update_sleep_log(
                user.id, sleep_id, body.model_dump(exclude_none=True)
            )
            if not item:
                raise HTTPException(status_code=404, detail="Sleep log not found")
            return item

        @router.delete("/sleep/logs/{sleep_id}")
        async def _delete_sleep(sleep_id: UUID, user: User = Depends(auth_dep)) -> dict[str, bool]:
            ok = await self._dashboard.delete_sleep_log(user.id, sleep_id)
            if not ok:
                raise HTTPException(status_code=404, detail="Sleep log not found")
            return {"deleted": True}

        @router.post("/plans")
        async def _create_plan(body: CreatePlanRequest, user: User = Depends(auth_dep)) -> dict[str, Any]:
            return await self._dashboard.create_plan(user.id, body.model_dump(exclude_none=True))

        @router.patch("/plans/{plan_id}")
        async def _update_plan(
            plan_id: UUID, body: UpdatePlanRequest, user: User = Depends(auth_dep)
        ) -> dict[str, Any]:
            item = await self._dashboard.update_plan(
                user.id, plan_id, body.model_dump(exclude_none=True)
            )
            if not item:
                raise HTTPException(status_code=404, detail="Plan item not found")
            return item

        @router.delete("/plans/{plan_id}")
        async def _delete_plan(plan_id: UUID, user: User = Depends(auth_dep)) -> dict[str, bool]:
            ok = await self._dashboard.delete_plan(user.id, plan_id)
            if not ok:
                raise HTTPException(status_code=404, detail="Plan item not found")
            return {"deleted": True}

        @router.patch("/plans/{plan_id}/toggle")
        async def _toggle_plan(plan_id: UUID, user: User = Depends(auth_dep)) -> dict[str, Any]:
            item = await self._dashboard.toggle_plan(user.id, plan_id)
            if not item:
                raise HTTPException(status_code=404, detail="Plan item not found")
            return item

        @router.post("/plans/proactive-suggestion")
        async def _proactive_suggestion(
            body: ProactiveSuggestionRequest,
            accept_language: str | None = Header(default=None),
            user: User = Depends(auth_dep),
        ) -> dict[str, Any]:
            if not self._plan_advisor:
                return {"should_propose": False}
            locale = accept_language or user.locale
            return await self._plan_advisor.evaluate(
                user_id=user.id,
                target_date=self._parse_date(body.date),
                active_module=body.module,
                local_time_str=body.local_time,
                locale=locale,
                force_refresh=body.force_refresh,
            )

        @router.post("/plans/proactive-apply")
        async def _proactive_apply(
            body: ApplyProactivePlanRequest,
            user: User = Depends(auth_dep),
        ) -> dict[str, Any]:
            if not self._plan_advisor:
                raise HTTPException(status_code=503, detail="Plan advisor unavailable")
            return await self._plan_advisor.apply_proposed_action(
                user_id=user.id,
                target_date=self._parse_date(body.date),
                action_payload=body.proposed_action,
            )

        return router


class ChatController:
    """Class-based router for Agent Chat SSE streaming and HITL action confirmation."""

    def __init__(
        self,
        agent: HealthAgent,
        action_manager: ActionConfirmationManager,
        chat_repo: BaseChatRepository,
        action_repo: BasePendingActionRepository,
        file_storage: BaseFileStorage,
        auth_dep: CurrentUserResolver,
    ) -> None:
        self._agent = agent
        self._actions = action_manager
        self._chat_repo = chat_repo
        self._action_repo = action_repo
        self._storage = file_storage
        self._auth_dep = auth_dep

    def build_router(self) -> APIRouter:
        router = APIRouter(tags=["Assistant Chat & HITL"])
        auth_dep = self._auth_dep

        @router.post("/chat/sessions")
        async def _create_session(
            body: CreateChatSessionRequest, user: User = Depends(auth_dep)
        ) -> dict[str, Any]:
            mod = ModuleType(body.context_module) if body.context_module in {m.value for m in ModuleType} else ModuleType.OVERVIEW
            session = ChatSession.create(user.id, mod, body.title)
            await self._chat_repo.create_session(session)
            return {
                "id": str(session.id),
                "context_module": session.context_module.value,
                "title": session.title,
                "created_at": session.created_at.isoformat(),
            }

        @router.get("/chat/sessions")
        async def _list_sessions(user: User = Depends(auth_dep)) -> list[dict[str, Any]]:
            sessions = await self._chat_repo.list_sessions(user.id)
            return [
                {
                    "id": str(s.id),
                    "context_module": s.context_module.value,
                    "title": s.title,
                    "updated_at": s.updated_at.isoformat(),
                }
                for s in sessions
            ]

        @router.get("/chat/sessions/{session_id}")
        async def _get_session(session_id: UUID, user: User = Depends(auth_dep)) -> dict[str, Any]:
            session = await self._chat_repo.get_session(user.id, session_id)
            if not session:
                raise HTTPException(status_code=404, detail="Chat session not found")
            messages = await self._chat_repo.list_messages(session_id)
            action_ids = [m.action_id for m in messages if m.action_id]
            actions_map = await self._action_repo.list_by_ids(action_ids)
            return {
                "id": str(session.id),
                "context_module": session.context_module.value,
                "title": session.title,
                "messages": [
                    {
                        "id": str(m.id),
                        "role": m.role.value,
                        "content": m.content,
                        "attachments": m.attachments,
                        "created_at": m.created_at.isoformat(),
                        "action_card": (
                            {
                                "action_id": str(actions_map[m.action_id].id),
                                "action_type": actions_map[m.action_id].action_type.value,
                                "status": actions_map[m.action_id].status.value,
                                "payload": actions_map[m.action_id].payload,
                            }
                            if m.action_id and m.action_id in actions_map
                            else None
                        ),
                    }
                    for m in messages
                ],
            }

        @router.post("/chat/sessions/{session_id}/messages")
        async def _stream_message(
            session_id: UUID,
            content: str = Form(default=""),
            context_module: str = Form(default="overview"),
            image: UploadFile | None = File(default=None),
            user: User = Depends(auth_dep),
        ) -> StreamingResponse:
            session = await self._chat_repo.get_session(user.id, session_id)
            if not session:
                raise HTTPException(status_code=404, detail="Chat session not found")

            image_bytes: bytes | None = None
            image_mime = "image/jpeg"
            image_url: str | None = None
            if image is not None:
                image_bytes = await image.read()
                image_mime = image.content_type or "image/jpeg"
                image_url = await self._storage.save_image(user.id, image.filename or "meal.jpg", image_bytes)

            mod = ModuleType(context_module) if context_module in {m.value for m in ModuleType} else session.context_module

            async def event_stream():
                async for event in self._agent.stream_reply(
                    user_id=user.id,
                    session_id=session_id,
                    user_message=content,
                    context_module=mod,
                    image_bytes=image_bytes,
                    image_mime=image_mime,
                    image_url=image_url,
                    default_locale=user.locale,
                ):
                    data = json.dumps(event.payload, ensure_ascii=False)
                    yield f"event: {event.event_type}\ndata: {data}\n\n"

            return StreamingResponse(event_stream(), media_type="text/event-stream")

        @router.post("/actions/{action_id}/confirm")
        async def _confirm_action(
            action_id: UUID,
            body: ConfirmActionRequest | None = None,
            user: User = Depends(auth_dep),
        ) -> dict[str, Any]:
            try:
                action, created = await self._actions.confirm(
                    user.id, action_id, body.payload if body else None
                )
                return {
                    "action_id": str(action.id),
                    "status": action.status.value,
                    "created_record": created,
                }
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

        @router.post("/actions/{action_id}/cancel")
        async def _cancel_action(action_id: UUID, user: User = Depends(auth_dep)) -> dict[str, Any]:
            try:
                action = await self._actions.cancel(user.id, action_id)
                return {"action_id": str(action.id), "status": action.status.value}
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

        return router


class DataController:
    """Class-based router for simulator, CSV/JSON import, and wearable webhook."""

    def __init__(self, ingestion: DataIngestionService, auth_dep: CurrentUserResolver) -> None:
        self._ingestion = ingestion
        self._auth_dep = auth_dep

    def build_router(self) -> APIRouter:
        router = APIRouter(prefix="/data", tags=["Data Ingestion"])
        auth_dep = self._auth_dep

        @router.post("/simulate")
        async def _simulate(
            body: SimulateDataRequest, user: User = Depends(auth_dep)
        ) -> dict[str, Any]:
            counts = await self._ingestion.simulate(user.id, scenario=body.scenario)
            return {"scenario": body.scenario, "seeded": counts}

        @router.post("/import")
        async def _import(
            body: ImportDataRequest, user: User = Depends(auth_dep)
        ) -> dict[str, Any]:
            count = await self._ingestion.ingest(user.id, "file_import", body.model_dump())
            return {"imported_records": count}

        @router.post("/webhooks/wearable")
        async def _webhook(
            payload: dict[str, Any], user: User = Depends(auth_dep)
        ) -> dict[str, Any]:
            return await self._ingestion.ingest_wearable(user.id, "apple_health_webhook", payload)

        return router
