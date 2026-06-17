# chinagent — 面向日本人的 AI 中文学习伙伴「小梅」

一个用来**练习 AI 应用工程**的真实项目：能持续记住用户错误、在自然对话中不断强化的 AI 中文教学伙伴。

> 这是一个学习型项目。技术栈刻意选成**真实 AI 生产栈**：Python 后端（AI 核心）+ Vue 前端（产品界面）。

## 架构

```
chinagent/
├── backend/    Python + FastAPI + 官方 anthropic SDK   ← AI 核心
│   POST /chat/stream  (SSE 流式)
└── frontend/   Vue 3 + Vite                            ← 聊天界面
   前端 fetch 流式读取后端的 SSE，逐字渲染（打字机效果）
```

## 当前进度：M0 — 流式对话 + 自适应中文导师 ✅

这一个里程碑就覆盖了 AI 应用工程的三个核心技能：
**调 LLM、流式输出（SSE）、写系统提示词（prompt engineering）。**

## 快速开始

### 最快：一键启动（推荐）

```bash
./dev.sh
```

同时起后端 + 前端，等两边就绪后自动打开浏览器。缺依赖会自动补（`.venv` / `node_modules`），
`Ctrl+C` 一次性关停。**前提**：先建好 `backend/.env` 并填入 `OPENAI_API_KEY`（见下方后端步骤）。

### 手动：分两个终端

需要两个终端：一个跑后端，一个跑前端。

### 1. 后端（Python，用 [uv](https://docs.astral.sh/uv/) 管理依赖）

```bash
cd backend
cp .env.example .env             # 编辑 .env，填入 OPENAI_API_KEY（默认供应商 OpenAI）
                                 # Key 获取：https://platform.openai.com/api-keys
                                 # 切回 Anthropic：加 LLM_PROVIDER=anthropic + ANTHROPIC_API_KEY
uv sync                          # 按 pyproject.toml 建 .venv 并装依赖
uv run uvicorn app.main:app --reload   # 跑在 http://127.0.0.1:8000
```

> 想不开前端、最快验证 AI 核心：`uv run python cli.py`（终端里直接和小梅聊）。
> 代码风格：`uv run ruff format .` 格式化，`uv run ruff check .` 静态检查。

### 2. 前端（Vue）

```bash
cd frontend
npm install
npm run dev                   # 跑在 http://127.0.0.1:5173
```

打开 http://127.0.0.1:5173 ，跟小梅说「你好，我想练习中文」。

## 学习路线（里程碑）

| 里程碑 | 内容 | 学到的 AI 工程技能 |
|---|---|---|
| **M0** ✅ | 流式对话 + 自适应导师 | LLM 调用 / streaming / prompt engineering |
| **M1** | 脚本引擎（商务/日常/旅游 beats + 自适应升降档） | agent 状态 / 编排 |
| **M2** | 错误识别 → 结构化输出 `ErrorRecord` | structured output / tool use |
| **M3** | 错误记忆持久化（SQLite）+ 检索回灌 | memory / RAG / SRS |
| **M4** | 评估 + 成本观测 | eval / observability |
| 进阶 | 语音 + 声调评分 | ASR / speech |

## 设计文档

> 以下为本地规划资料，放在 `docs/`，已按要求通过 `.gitignore` 排除在 Git 之外（链接仅本地有效）。

- [ROADMAP.md](./docs/ROADMAP.md) — ⭐主线路线图：一步步要做什么 + 每步学到的 AI 技能
- [discovery-plan.md](./docs/discovery-plan.md) — 产品发现总计划
- [prd-error-memory-engine.md](./docs/prd-error-memory-engine.md) — 核心：错误记忆引擎
- [prd-adaptive-dialogue-scripts.md](./docs/prd-adaptive-dialogue-scripts.md) — 自适应脚本系统
- [script-library-starter.md](./docs/script-library-starter.md) — 起步脚本库
- [experiment-e2-wizard-of-oz-playbook.md](./docs/experiment-e2-wizard-of-oz-playbook.md) — E2 验证手册
