# Pulse Health — Agent-Driven Personal Health Companion

移动端优先的 Agent 驱动健康应用，包含 **严格纯面向对象（Pure OOP）Python/FastAPI 后端（Docker 化）** 与 **Next.js 移动端 PWA 前端**。

- 产品需求文档：[docs/PRD.md](docs/PRD.md)
- 系统架构与纯 OOP 设计文档：[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

## 快速启动（WSL Docker 部署后端）

在 WSL 终端进入项目目录后，一键启动 PostgreSQL（含 `pgvector`）与后端容器：

```bash
cp .env.example .env
docker compose up -d --build
```

验证后端健康检查：

```bash
curl http://localhost:8000/health
```

> 默认 `LLM_PROVIDER=mock`，无需配置任何外部 API Key 即可完整体验 Demo 数据、SSE 流式对话、HITL 确认卡片入库与拍照识餐流程。如需切换真实大模型，修改 `.env` 中的 `LLM_PROVIDER=openai_compatible`（配合 `LLM_BASE_URL`、`LLM_API_KEY`）或 `LLM_PROVIDER=gemini`（配合 `GEMINI_API_KEY`）后重启容器即可。

## 启动前端（Next.js PWA）

```bash
cd frontend
npm install
npm run dev
```

打开浏览器访问 `http://localhost:3000`，点击 **一键体验 Demo 模式** 即可进入完整闭环。

## 运行后端端到端测试

```bash
backend/.venv/Scripts/python.exe -m unittest discover -s backend/tests -v
```
