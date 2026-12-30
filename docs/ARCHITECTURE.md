# Pulse Health — 系统架构与纯面向对象设计文档

> **版本**：v1.0  
> **日期**：2026-12-30  
> **核心约束**：后端采用 **Python（FastAPI）+ 严格纯面向对象（Pure OOP）分层架构 + Docker 容器化打包**；前端采用 **React / Next.js 移动端优先 Web App / PWA**。

---

## 1. 架构总览与设计原则

### 1.1 核心架构原则
1. **严格纯面向对象（Strict Pure OOP）**：
   - 后端所有业务逻辑、领域模型、服务编排、AI 工具、模型适配、数据仓储与路由控制器均以**类（Class）与抽象接口（ABC / Protocol）**组织，禁止在模块顶层编写散装过程式业务逻辑函数。
   - 严格遵循 **SOLID** 原则与 **Clean Architecture（整洁架构）** 依赖方向：外层（Presentation / Infrastructure）依赖内层（Application / Domain），内层绝不反向依赖框架或具体数据库/LLM SDK。
2. **多模型可插拔（Strategy Pattern）**：
   - 通过 `BaseLLMProvider` 抽象统一文本生成、流式输出、Tool Calling 与多模态识图能力，运行时经由 `LLMProviderFactory` 按环境变量切换 OpenAI-Compatible（OpenAI / DeepSeek / 通义千问等）或原生 Gemini 实现。
3. **Human-in-the-Loop（确认状态机）**：
   - 所有会修改用户健康记录的 Agent 工具均不直接落库，而是生成带生命周期（`PENDING -> CONFIRMED | CANCELLED | EXPIRED`）的 `PendingAction` 实体，确保 AI 行为可控、可审计、可撤销。
4. **容器化一键交付**：
   - 后端、PostgreSQL（`pgvector`）及可选对象存储/缓存通过 `Dockerfile` 与 `docker-compose.yml` 标准化打包，实现环境一致与一键部署。

### 1.2 系统整体架构图

```mermaid
flowchart TB
    subgraph Client["移动端优先 Web App / PWA (Next.js + Tailwind CSS)"]
        UI["4 大核心页面 (Insights / Fitness / Food / Chat)"]
        Speech["语音输入 (Web Speech API)"]
        Camera["拍照识餐上传 (前端压缩)"]
        Store["状态管理 & SSE 流消费 & i18n"]
    end

    subgraph Docker["Docker Compose 运行环境"]
        subgraph Backend["Python FastAPI 纯 OOP 后端容器"]
            Pres["Presentation Layer\n(Class-Based Controllers / DTOs / SSE Presenter)"]
            App["Application Layer\n(UseCase Services / AgentOrchestrator / DemoSeeder)"]
            Agent["Agent Engine Layer\n(HealthAgent / ToolRegistry / BaseTool / SafetyGuardrail)"]
            Domain["Domain Layer\n(Entities / ValueObjects / DomainServices / Repo ABCs)"]
            Infra["Infrastructure Layer\n(SQLAlchemy Repos / PgVector Store / LLM & Wearable Adapters)"]
        end

        DB[("PostgreSQL 16 + pgvector\n(健康时序/日志/记忆向量/确认队列)")]
        Files[("本地挂载卷 / S3\n(餐食图片存储)")]
    end

    subgraph External["外部模型与数据生态"]
        LLM["LLM Providers\n(OpenAI-Compatible / Gemini)"]
        Wearable["穿戴设备同步 (Phase 2 预留)\n(Apple Health Webhook / Terra / Oura)"]
    end

    UI --> Store
    Speech --> Store
    Camera --> Store
    Store -- "HTTPS REST + SSE" --> Pres
    Pres --> App
    App --> Agent
    App --> Domain
    Agent --> Domain
    Infra -. "实现接口" .-> Domain
    App --> Infra
    Agent --> Infra
    Infra --> DB
    Infra --> Files
    Infra -- "HTTPS" --> LLM
    Wearable -. "Webhook / OAuth" .-> Pres
```

---

## 2. 后端纯面向对象（Pure OOP）类体系设计

### 2.1 分层职责与依赖规则

| 层级 | 目录 | 职责 | 依赖约束 |
| :--- | :--- | :--- | :--- |
| **Domain（领域层）** | `backend/app/domain/` | 充血实体、不可变值对象、纯领域计算服务、仓储与外部能力抽象基类（ABC） | 仅依赖 Python 标准库（`abc`, `dataclasses`, `datetime`, `uuid`, `enum`），零外部框架依赖 |
| **Agent（智能体层）** | `backend/app/agent/` | Agent 编排器、上下文构建器、工具基类与工具集、HITL 确认管理器、安全守卫、记忆提取器 | 依赖 Domain 层抽象与 `BaseLLMProvider` |
| **Application（应用层）** | `backend/app/application/` | 业务用例编排（仪表盘聚合、运动/饮食 CRUD、数据导入/模拟、用户认证、Demo 初始化） | 依赖 Domain 与 Agent 层，通过构造器注入具体仓储 |
| **Infrastructure（基础设施层）** | `backend/app/infrastructure/` | PostgreSQL/SQLAlchemy 仓储实现、`pgvector` 记忆检索实现、多模型 Provider、穿戴设备适配器、JWT 认证、文件存储 | 实现 Domain 层定义的所有 ABC |
| **Presentation（表现层）** | `backend/app/presentation/` | 基于类的 FastAPI 路由器（Controller Classes）、Pydantic 请求/响应 DTO、统一异常处理器、依赖注入容器 | 仅调用 Application Service，不含业务判断 |

### 2.2 核心类图（Mermaid Class Diagram）

```mermaid
classDiagram
    %% ===== Domain Layer =====
    class User {
        +UUID id
        +str email
        +str display_name
        +bool is_demo
        +HealthProfile profile
        +update_goals(goals: DailyGoals)
    }

    class ActivityRings {
        <<ValueObject>>
        +float move_kcal
        +float move_goal
        +int exercise_min
        +int exercise_goal
        +int stand_hrs
        +int stand_goal
        +move_ratio() float
        +exercise_ratio() float
        +stand_ratio() float
    }

    class MacroNutrients {
        <<ValueObject>>
        +float calories_kcal
        +float fat_g
        +float protein_g
        +float carbs_g
        +float fiber_g
        +add(other: MacroNutrients) MacroNutrients
    }

    class WorkoutLog {
        +UUID id
        +UUID user_id
        +str title
        +str category
        +int duration_min
        +float calories_kcal
        +float distance_km
        +int avg_bpm
        +datetime logged_at
    }

    class MealLog {
        +UUID id
        +UUID user_id
        +str title
        +str meal_type
        +MacroNutrients macros
        +str image_url
        +datetime logged_at
    }

    class PendingAction {
        +UUID id
        +UUID user_id
        +UUID session_id
        +ActionType action_type
        +dict payload
        +ActionStatus status
        +confirm()
        +cancel()
    }

    class MemoryEntry {
        +UUID id
        +UUID user_id
        +MemoryCategory category
        +str content
        +list~float~ embedding
        +float confidence
    }

    %% ===== Agent Layer =====
    class HealthAgent {
        -BaseLLMProvider llm
        -ToolRegistry tool_registry
        -ContextBuilder context_builder
        -SafetyGuardrail guardrail
        -MemoryManager memory_manager
        +stream_reply(user_id, session_id, message, context_module, image_bytes) AsyncIterator~AgentEvent~
    }

    class BaseTool {
        <<abstract>>
        +str name
        +str description
        +bool requires_confirmation
        +schema() dict*
        +execute(user_id, args) ToolResult*
    }

    class LogWorkoutTool {
        +bool requires_confirmation = true
        +execute(user_id, args) ToolResult
    }

    class LogMealTool {
        +bool requires_confirmation = true
        +execute(user_id, args) ToolResult
    }

    class QueryHealthContextTool {
        +bool requires_confirmation = false
        +execute(user_id, args) ToolResult
    }

    class UpdateDailyPlanTool {
        +bool requires_confirmation = true
        +execute(user_id, args) ToolResult
    }

    class SafetyGuardrail {
        +inspect_input(text: str) GuardrailResult
        +validate_action_payload(action: PendingAction) GuardrailResult
    }

    %% ===== Infrastructure Abstractions =====
    class BaseLLMProvider {
        <<abstract>>
        +stream_chat(messages, tools) AsyncIterator~LLMChunk~*
        +analyze_image(prompt, image_bytes, mime_type) str*
        +embed_text(text) list~float~*
    }

    class OpenAICompatibleProvider {
        +stream_chat(messages, tools)
        +analyze_image(prompt, image_bytes, mime_type)
        +embed_text(text)
    }

    class GeminiProvider {
        +stream_chat(messages, tools)
        +analyze_image(prompt, image_bytes, mime_type)
        +embed_text(text)
    }

    class BaseWearableAdapter {
        <<abstract>>
        +str source_name
        +pull_or_parse(user_id, raw_payload) list~VitalRecord~*
    }

    class SimulatedWearableAdapter {
        +pull_or_parse(user_id, raw_payload)
    }

    class FileImportAdapter {
        +pull_or_parse(user_id, raw_payload)
    }

    class AppleHealthWebhookAdapter {
        +pull_or_parse(user_id, raw_payload)
    }

    User "1" --> "*" WorkoutLog
    User "1" --> "*" MealLog
    User "1" --> "*" PendingAction
    User "1" --> "*" MemoryEntry
    MealLog *-- MacroNutrients

    HealthAgent --> BaseLLMProvider
    HealthAgent --> BaseTool
    HealthAgent --> SafetyGuardrail
    BaseTool <|-- LogWorkoutTool
    BaseTool <|-- LogMealTool
    BaseTool <|-- QueryHealthContextTool
    BaseTool <|-- UpdateDailyPlanTool

    BaseLLMProvider <|-- OpenAICompatibleProvider
    BaseLLMProvider <|-- GeminiProvider

    BaseWearableAdapter <|-- SimulatedWearableAdapter
    BaseWearableAdapter <|-- FileImportAdapter
    BaseWearableAdapter <|-- AppleHealthWebhookAdapter
```

### 2.3 后端纯 OOP 编码规范（代码审查红线）
1. **无散装业务函数**：所有用例、算法、工具、路由处理器均封装在类中；仅 `main.py` 入口允许实例化 `ApplicationBootstrap` 并暴露 ASGI `app`。
2. **依赖倒置与构造器注入**：所有 Service、Agent、Controller 通过 `__init__` 接收依赖，由 `DIContainer` 类统一装配生命周期。
3. **值对象不可变**：`ActivityRings`、`MacroNutrients`、`HeartVitalsSummary` 使用 `@dataclass(frozen=True)`，将计算逻辑内聚在值对象方法内。
4. **策略/工厂模式消除 `if-elif` 膨胀**：LLM Provider、Wearable Adapter、Agent Tool、PendingAction Executor 均通过抽象基类 + 注册表（Registry）分派。

---

## 3. 核心业务流程时序设计

### 3.1 对话记录 + HITL 确认卡片入库流程

```mermaid
sequenceDiagram
    actor User as 用户 (PWA)
    participant ChatUI as Assistant Chat UI
    participant Ctrl as ChatController
    participant Agent as HealthAgent
    participant Guard as SafetyGuardrail
    participant LLM as BaseLLMProvider
    participant Tool as LogWorkoutTool
    participant DB as PostgreSQL

    User->>ChatUI: 输入 "Log a 20 min evening walk"
    ChatUI->>Ctrl: POST /api/v1/chat/sessions/{id}/messages (SSE)
    Ctrl->>Agent: stream_reply(user_id, message, context="fitness")
    Agent->>Guard: inspect_input(message)
    Guard-->>Agent: SAFE
    Agent->>DB: 加载当日 Fitness 上下文 + Top-K 长期记忆
    Agent->>LLM: stream_chat(system_prompt + context + tools)
    LLM-->>Agent: ToolCall(log_workout, {title:"Evening Walk", duration_min:20})
    Agent->>Tool: execute(user_id, args)
    Tool->>Tool: 结合用户体重计算预估热量 (~95 kcal)
    Tool->>DB: 保存 PendingAction(status=PENDING)
    Tool-->>Agent: ToolResult(pending_action_id, preview_card)
    Agent->>LLM: 回传 ToolResult 生成友好确认文案
    LLM-->>Agent: 流式文本 ("Got it — I've queued a 20-minute evening walk...")
    Agent-->>Ctrl: SSE Events: [text_delta..., action_card, quick_replies, done]
    Ctrl-->>ChatUI: 渲染气泡 + 待确认卡片 + [Confirm 20 min walk] 按钮

    User->>ChatUI: 点击 "Confirm 20 min walk"
    ChatUI->>Ctrl: POST /api/v1/actions/{action_id}/confirm
    Ctrl->>DB: ActionExecutor 校验并写入 WorkoutLog，更新 PendingAction=CONFIRMED
    Ctrl->>DB: 重新计算当日 ActivityRings
    Ctrl-->>ChatUI: 200 OK (新 WorkoutLog + 最新 ActivityRings)
    ChatUI->>ChatUI: 卡片变更为“已记录 ✅”，顶部上下文卡三环实时动画更新
```

### 3.2 拍照识餐（多模态）流程

```mermaid
sequenceDiagram
    actor User as 用户 (PWA)
    participant UI as Food / Chat UI
    participant Ctrl as MultimodalController
    participant Storage as FileStorageService
    participant Agent as HealthAgent
    participant LLM as BaseLLMProvider
    participant DB as PostgreSQL

    User->>UI: 拍摄/选择餐食照片（可选附言“吃了半份”）
    UI->>UI: 前端 Canvas 压缩图片 (最大 1024px, JPEG)
    UI->>Ctrl: POST /api/v1/chat/sessions/{id}/messages (multipart/form-data)
    Ctrl->>Storage: save_meal_image(user_id, image_bytes) -> image_url
    Ctrl->>Agent: stream_reply(..., image_bytes, image_url)
    Agent->>LLM: analyze_image(营养识别结构化 Prompt + 用户饮食记忆 + 图片)
    LLM-->>Agent: JSON {title, calories, fat_g, protein_g, carbs_g, fiber_g, items[]}
    Agent->>Agent: SafetyGuardrail 校验热量/营养素合理范围
    Agent->>DB: 创建 PendingAction(type=LOG_MEAL, payload=营养明细+image_url)
    Agent-->>UI: SSE 推送估算说明 + 可编辑营养确认卡片
    User->>UI: （可选微调分量/数值）点击确认入库
    UI->>Ctrl: POST /api/v1/actions/{action_id}/confirm
    Ctrl->>DB: 写入 MealLog 并更新今日宏量营养素汇总
    Ctrl-->>UI: 实时刷新 Food Intake 环与 Recent Meals
```

### 3.3 主动洞察与 Today's Plan 生成流程
1. 用户进入首页或某个日期，或当日完成一笔重要数据写入（体征同步 / 运动 / 饮食确认）后，触发 `InsightOrchestrator.refresh_if_stale(user_id, target_date)`。
2. **规则引擎优先（Domain Layer）**：`AnomalyDetector` 计算近 7 日 HRV/心率均值与标准差，确定客观事实（如 `HRV 31ms，低于 7 日基线 13ms`）及三环/营养素缺口。
3. **LLM 润色与计划生成（Agent Layer）**：仅将聚合后的结构化事实 + 用户长期记忆发给 LLM，输出：
   - 首页 Banner（`severity: watch | info | positive`、`title`、`summary`）
   - Fitness / Food 模块状态总结
   - 3 条可执行 `Today's Plan` 任务卡片
4. 结果按 `(user_id, target_date, data_version_hash)` 缓存到 PostgreSQL，避免每次刷新页面重复消耗 Token。

---

## 4. 数据库 Schema 设计（PostgreSQL 16 + pgvector）

所有业务表均以 `user_id` 作为隔离键，时间字段统一使用 `TIMESTAMPTZ`（UTC 存储，前端按本地时区展示）。

| 表名 | 核心字段 | 说明与索引 |
| :--- | :--- | :--- |
| `users` | `id (UUID PK)`, `email (UNIQUE)`, `password_hash`, `display_name`, `is_demo`, `locale`, `theme`, `created_at` | 用户主表 |
| `health_profiles` | `user_id (PK/FK)`, `gender`, `birth_year`, `height_cm`, `weight_kg`, `move_goal_kcal`, `exercise_goal_min`, `stand_goal_hrs`, `steps_goal`, `calorie_goal_kcal`, `fat_goal_g`, `protein_goal_g`, `carbs_goal_g`, `fiber_goal_g` | 基础生理参数与每日目标 |
| `vital_records` | `id (UUID PK)`, `user_id (FK)`, `metric_type` (`heart_rate` / `hrv` / `vo2_max` / `steps` / `stand_hour` / `sleep_score` / `readiness_score`), `value`, `unit`, `source`, `recorded_at` | 体征时序记录；联合索引 `(user_id, metric_type, recorded_at DESC)` |
| `workout_logs` | `id (UUID PK)`, `user_id (FK)`, `title`, `category`, `duration_min`, `calories_kcal`, `distance_km`, `avg_bpm`, `source`, `logged_at` | 运动记录；索引 `(user_id, logged_at DESC)` |
| `meal_logs` | `id (UUID PK)`, `user_id (FK)`, `title`, `meal_type`, `calories_kcal`, `fat_g`, `protein_g`, `carbs_g`, `fiber_g`, `image_url`, `items_json`, `logged_at` | 饮食记录；索引 `(user_id, logged_at DESC)` |
| `daily_plans` | `id (UUID PK)`, `user_id (FK)`, `plan_date (DATE)`, `module` (`fitness` / `food`), `title`, `subtitle`, `target_value`, `unit`, `is_completed`, `sort_order` | Today's Plan 每日计划项 |
| `health_insights` | `id (UUID PK)`, `user_id (FK)`, `insight_date (DATE)`, `module` (`overview` / `fitness` / `food`), `severity`, `headline`, `body`, `data_hash`, `generated_at` | 主动洞察与页面状态总结缓存 |
| `chat_sessions` | `id (UUID PK)`, `user_id (FK)`, `context_module`, `title`, `created_at`, `updated_at` | 对话会话 |
| `chat_messages` | `id (UUID PK)`, `session_id (FK)`, `role` (`user` / `assistant` / `tool`), `content`, `attachments_json`, `action_id (FK nullable)`, `created_at` | 对话消息记录 |
| `pending_actions` | `id (UUID PK)`, `user_id (FK)`, `session_id (FK)`, `action_type`, `payload_json`, `status` (`pending` / `confirmed` / `cancelled` / `expired`), `created_at`, `resolved_at` | HITL 确认状态表 |
| `memory_entries` | `id (UUID PK)`, `user_id (FK)`, `category` (`preference` / `allergy` / `injury` / `goal` / `routine`), `content`, `embedding (VECTOR(1536))`, `source_message_id`, `created_at` | 长期记忆表；支持 `pgvector` HNSW 相似度检索 |

---

## 5. REST & SSE API 契约总览

基础前缀：`/api/v1`；鉴权头：`Authorization: Bearer <access_token>`。

| 模块 | 方法与路径 | 说明 |
| :--- | :--- | :--- |
| **Auth** | `POST /auth/register` / `POST /auth/login` / `POST /auth/demo` | 注册、登录、一键创建并登录 Demo 体验账号 |
| **Profile** | `GET /profile` / `PUT /profile` | 获取与更新个人档案、每日目标、语言与主题 |
| **Insights** | `GET /insights/overview?date=YYYY-MM-DD` | 首页聚合数据（主动洞察 Banner、Heart/HRV 卡片、Fitness 摘要、Sleep/Readiness 只读预览） |
| **Fitness** | `GET /fitness/daily?date=YYYY-MM-DD` | 运动页全量数据（三环、AI 总结、四维指标、Today's Plan、Recent Activity） |
| **Fitness** | `POST /fitness/workouts` / `PATCH /fitness/workouts/{id}` / `DELETE /fitness/workouts/{id}` | 手动增删改运动记录 |
| **Food** | `GET /food/daily?date=YYYY-MM-DD` | 饮食页全量数据（热量环、AI 总结、四大营养素、Today's Plan、Recent Meals） |
| **Food** | `POST /food/meals` / `PATCH /food/meals/{id}` / `DELETE /food/meals/{id}` | 手动增删改餐食记录 |
| **Plans** | `PATCH /plans/{id}/toggle` / `POST /plans/regenerate` | 勾选完成计划项 / 触发重新生成今日计划 |
| **Chat** | `POST /chat/sessions` / `GET /chat/sessions/{id}` | 创建或拉取会话及历史消息 |
| **Chat SSE** | `POST /chat/sessions/{id}/messages` | 发送文本或图片消息，返回 `text/event-stream`（`text_delta`、`action_card`、`quick_replies`、`done`） |
| **HITL** | `POST /actions/{id}/confirm` / `POST /actions/{id}/cancel` | 确认（支持附带用户微调后的 payload）或取消待执行动作 |
| **Memory** | `GET /memories` / `DELETE /memories/{id}` | 查看与删除 Agent 长期记忆条目 |
| **Ingestion** | `POST /data/simulate` / `POST /data/import` / `POST /data/webhooks/wearable` | 生成模拟体征数据 / CSV·JSON 导入 / 预留穿戴设备 Webhook 接入 |

---

## 6. 前端架构设计（Next.js PWA）

- **框架**：Next.js（App Router）+ TypeScript + Tailwind CSS（直接映射原型 `tailwind.config` 的 Light/Dark Design Tokens）。
- **PWA 支持**：配置 `manifest.json`、移动端图标、Service Worker 缓存静态资源与 App Shell，支持 iOS/Android“添加到主屏幕”。
- **状态与缓存**：
  - `TanStack Query` 管理服务端数据（Insights / Fitness / Food / Plans），在 `POST /actions/{id}/confirm` 成功后精准 `invalidateQueries`，实现顶部上下文卡片与各页面三环/进度条零延迟联动。
  - `Zustand` 管理轻量全局 UI 状态（当前选中日期、当前主题、底部 AI 栏展开态）。
- **核心可视化组件**：
  - `ActivityRingsSVG`：三环圆角进度条（支持平滑过渡动画与迷你尺寸复用）。
  - `MacroRingSVG`：饮食宏量营养素三段环形图。
  - `ActionConfirmationCard`：聊天内嵌结构化待确认卡片（支持行内微调数值 + 一键确认/取消）。
  - `VoiceInputController`：封装浏览器 `SpeechRecognition` / `webkitSpeechRecognition`，并在不支持时优雅降级提示。
- **国际化（i18n）**：内置 `zh-CN` / `en-US` 双语字典与 `useTranslation` Hook，一键切换即时生效。

---

## 7. 工程目录结构与 Docker 容器化部署

### 7.1 推荐仓库目录结构

```text
e:\Project\health\
├── docs/
│   ├── PRD.md
│   └── ARCHITECTURE.md
├── backend/                          # Python FastAPI 严格纯 OOP 后端
│   ├── Dockerfile                    # 多阶段构建（uv/pip + slim runtime）
│   ├── pyproject.toml
│   ├── alembic/                      # 数据库迁移
│   └── app/
│       ├── main.py                   # 仅负责 ApplicationBootstrap().create_app()
│       ├── core/                     # Config, DIContainer, Security, Logging 类
│       ├── domain/                   # Entities, ValueObjects, Services, Repository ABCs
│       ├── agent/                    # HealthAgent, BaseTool, Tools/*, Guardrail, ContextBuilder
│       ├── application/              # UseCase Services, DemoSeeder, IngestionService
│       ├── infrastructure/           # SQLAlchemy Repos, PgVector, LLM Providers, Wearable Adapters
│       └── presentation/             # Class-Based Controllers, Pydantic DTOs, SSE Presenter
├── frontend/                         # Next.js 移动端优先 PWA
│   ├── Dockerfile
│   ├── public/manifest.json
│   └── src/
│       ├── app/                      # 路由页面 (insights, fitness, food, chat, profile)
│       ├── components/               # Rings, Cards, Dock, ChatBar, ActionCard
│       ├── hooks/                    # useSSEChat, useVoiceInput, useHealthQueries
│       ├── i18n/                     # zh.json, en.json
│       └── styles/                   # 原型 Tailwind Tokens
├── docker-compose.yml                # 一键编排：postgres(pgvector) + backend + frontend
└── .env.example                      # LLM_PROVIDER / API_KEY / DB_URL 等配置模板
```

### 7.2 Docker Compose 编排规划
- **`db`**：`pgvector/pgvector:pg16`，持久化数据卷 `pg_data`，带健康检查 `pg_isready`。
- **`backend`**：基于 `python:3.12-slim` 多阶段构建，启动前自动执行 Alembic 迁移，挂载 `uploads_data` 卷保存餐食图片，非 root 用户运行，暴露 `8000` 端口。
- **`frontend`**：Next.js `standalone` 模式容器（开发期支持本地 `npm run dev` 热重载，生产期 Docker 一键打包），暴露 `3000` 端口。

### 7.3 关键环境变量（`.env.example`）
```env
# Database
DATABASE_URL=postgresql+asyncpg://pulse:pulse@db:5432/pulse_health

# Auth
JWT_SECRET=change-me-in-production
JWT_EXPIRE_MINUTES=10080

# LLM Provider Selection (openai_compatible | gemini)
LLM_PROVIDER=openai_compatible
LLM_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=sk-xxxx
LLM_CHAT_MODEL=gpt-4o-mini
LLM_VISION_MODEL=gpt-4o-mini
LLM_EMBEDDING_MODEL=text-embedding-3-small

# Optional Native Gemini
GEMINI_API_KEY=
GEMINI_MODEL=gemini-2.5-flash
```
