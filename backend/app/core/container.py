from __future__ import annotations

from app.agent.compactor import ConversationCompactor
from app.agent.guardrail import SafetyGuardrail
from app.agent.health_agent import ActionConfirmationManager, HealthAgent, MemoryManager
from app.agent.plan_advisor import ProactivePlanAdvisor
from app.agent.plan_linker import PlanLogLinker
from app.agent.tools import (
    GetDailyPlansTool,
    GetRecentMealsTool,
    GetRecentSleepTool,
    GetRecentWorkoutsTool,
    GetVitalsTrendTool,
    LogMealTool,
    LogSleepTool,
    LogWorkoutTool,
    QueryHealthContextTool,
    ToolRegistry,
    UpdateDailyPlanTool,
)
from app.application.services import (
    AIInsightGenerator,
    AuthService,
    DataIngestionService,
    DemoSeedService,
    HealthDashboardService,
    ProfileService,
)
from app.core.config import AppConfig
from app.core.security import JwtTokenService, PasswordHasher
from app.domain.services import (
    AnomalyDetector,
    CalorieEstimator,
    NutritionBalanceEvaluator,
    RingProgressCalculator,
)
from app.infrastructure.database import DatabaseManager
from app.infrastructure.file_storage import LocalFileStorageService
from app.infrastructure.llm_providers import LLMProviderFactory
from app.infrastructure.repositories import (
    SqlAlchemyChatRepository,
    SqlAlchemyInsightRepository,
    SqlAlchemyMealRepository,
    SqlAlchemyMemoryRepository,
    SqlAlchemyPendingActionRepository,
    SqlAlchemyPlanRepository,
    SqlAlchemySleepRepository,
    SqlAlchemyUserRepository,
    SqlAlchemyVitalRepository,
    SqlAlchemyWorkoutRepository,
)
from app.infrastructure.wearable_adapters import (
    AppleHealthWebhookAdapter,
    FileImportAdapter,
    SimulatedWearableAdapter,
    WearableAdapterRegistry,
)
from app.presentation.controllers import (
    AuthController,
    ChatController,
    CurrentUserResolver,
    DataController,
    HealthController,
    ProfileController,
)


class DIContainer:
    """Pure OOP dependency injection container wiring all architectural layers."""

    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.db = DatabaseManager(config.database_url)
        sf = self.db.session_factory

        # Security & Storage
        self.hasher = PasswordHasher()
        self.jwt_service = JwtTokenService(config.jwt_secret, config.jwt_expire_minutes)
        self.file_storage = LocalFileStorageService(config.upload_dir)

        # Repositories
        self.user_repo = SqlAlchemyUserRepository(sf)
        self.vital_repo = SqlAlchemyVitalRepository(sf)
        self.workout_repo = SqlAlchemyWorkoutRepository(sf)
        self.meal_repo = SqlAlchemyMealRepository(sf)
        self.sleep_repo = SqlAlchemySleepRepository(sf)
        self.plan_repo = SqlAlchemyPlanRepository(sf)
        self.insight_repo = SqlAlchemyInsightRepository(sf)
        self.chat_repo = SqlAlchemyChatRepository(sf)
        self.action_repo = SqlAlchemyPendingActionRepository(sf)
        self.memory_repo = SqlAlchemyMemoryRepository(sf)

        # Domain Services
        self.ring_calc = RingProgressCalculator()
        self.nutrition_eval = NutritionBalanceEvaluator()
        self.anomaly_detector = AnomalyDetector()
        self.calorie_estimator = CalorieEstimator()

        # Adapters & LLM Provider
        self.llm_provider = LLMProviderFactory.create(config)
        self.wearable_registry = WearableAdapterRegistry(
            [
                SimulatedWearableAdapter(),
                FileImportAdapter(),
                AppleHealthWebhookAdapter(),
            ]
        )

        # Agent Engine
        self.guardrail = SafetyGuardrail()
        self.memory_manager = MemoryManager(self.memory_repo, self.llm_provider)
        self.tool_registry = ToolRegistry(
            [
                LogWorkoutTool(self.user_repo, self.action_repo, self.calorie_estimator),
                LogMealTool(self.action_repo),
                LogSleepTool(self.action_repo),
                QueryHealthContextTool(
                    self.user_repo,
                    self.vital_repo,
                    self.workout_repo,
                    self.meal_repo,
                    self.plan_repo,
                    self.ring_calc,
                    self.nutrition_eval,
                    self.anomaly_detector,
                    self.sleep_repo,
                ),
                UpdateDailyPlanTool(self.action_repo),
                GetRecentWorkoutsTool(self.workout_repo),
                GetRecentMealsTool(self.meal_repo),
                GetVitalsTrendTool(self.vital_repo),
                GetDailyPlansTool(self.plan_repo),
                GetRecentSleepTool(self.sleep_repo),
            ]
        )
        self.plan_linker = PlanLogLinker(
            self.llm_provider,
            self.plan_repo,
            self.workout_repo,
            self.meal_repo,
            self.user_repo,
            self.calorie_estimator,
        )
        self.action_manager = ActionConfirmationManager(
            self.action_repo,
            self.workout_repo,
            self.meal_repo,
            self.plan_repo,
            self.guardrail,
            self.plan_linker,
            self.sleep_repo,
        )
        self.compactor = ConversationCompactor(self.chat_repo, self.llm_provider)
        self.health_agent = HealthAgent(
            self.llm_provider,
            self.tool_registry,
            self.chat_repo,
            self.guardrail,
            self.memory_manager,
            self.compactor,
        )

        # Application Services
        self.demo_seeder = DemoSeedService(
            self.vital_repo,
            self.workout_repo,
            self.meal_repo,
            self.plan_repo,
            self.memory_repo,
            self.wearable_registry,
            self.llm_provider,
            self.sleep_repo,
        )
        self.auth_service = AuthService(
            self.user_repo, self.hasher, self.jwt_service, self.demo_seeder
        )
        self.profile_service = ProfileService(self.user_repo)
        self.ai_insight_generator = AIInsightGenerator(
            self.llm_provider, self.insight_repo, self.memory_repo
        )
        self.dashboard_service = HealthDashboardService(
            self.user_repo,
            self.vital_repo,
            self.workout_repo,
            self.meal_repo,
            self.plan_repo,
            self.ring_calc,
            self.nutrition_eval,
            self.anomaly_detector,
            self.calorie_estimator,
            self.ai_insight_generator,
            self.plan_linker,
            self.sleep_repo,
        )
        self.ingestion_service = DataIngestionService(
            self.vital_repo, self.wearable_registry, self.demo_seeder, self.workout_repo
        )

        # Presentation Controllers
        self.user_resolver = CurrentUserResolver(self.jwt_service, self.user_repo)
        self.auth_controller = AuthController(
            self.auth_service, registration_enabled=config.registration_enabled
        )
        self.profile_controller = ProfileController(
            self.profile_service, self.memory_repo, self.user_resolver
        )
        self.plan_advisor = ProactivePlanAdvisor(
            self.llm_provider,
            self.user_repo,
            self.vital_repo,
            self.workout_repo,
            self.meal_repo,
            self.plan_repo,
            self.memory_repo,
            self.ring_calc,
            self.nutrition_eval,
            self.anomaly_detector,
        )
        self.health_controller = HealthController(
            self.dashboard_service, self.user_resolver, self.plan_advisor
        )
        self.chat_controller = ChatController(
            self.health_agent,
            self.action_manager,
            self.chat_repo,
            self.action_repo,
            self.file_storage,
            self.user_resolver,
        )
        self.data_controller = DataController(self.ingestion_service, self.user_resolver)
