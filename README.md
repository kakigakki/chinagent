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

## 当前进度：主线至 M4.5 完成（M4.4 卡通重设计+M4.5 生词本の UI 待真机签收）；下一步 M4.6 翻译辅助

已覆盖的 AI 应用工程技能：**调 LLM、流式输出（SSE）、prompt engineering 实战迭代、
structured output / tool use、模型分工与参数调优、数据建模与按用户持久化、
SRS 调度 + 检索回灌（memory / RAG-lite）**。
核心差异化已成立：小梅会记住你的错，并在新会话里不动声色地再考你。
详细进度与下一步计划见 `docs/ROADMAP.md`（本地）。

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
> 语音（TTS）：默认 OpenAI nova 女声，零配置可用。想换 **Azure 晓晓**（中文音色最强、
> 免费层每月 50 万字符）：portal.azure.com 建「语音服务」资源，.env 加
> `TTS_PROVIDER=azure` + `AZURE_SPEECH_KEY=...` + `AZURE_SPEECH_REGION=japaneast`。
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
| **M1** ✅ | 脚本引擎（商务/日常/旅游 beats + 自适应升降档） | agent 状态 / 编排 |
| **M2** ✅ | 错误识别 → 结构化输出 `ErrorRecord` | structured output / tool use |
| **M2.5** ✅ | 用户身份 + SQLite 持久化 | 数据建模 / 会话管理 |
| **M2.9** ✅ | 对话质量冲刺（换模型 + prompt 重写 + 参数调优） | prompt 实战迭代 / 模型选型 |
| **M3** ✅ | 错误记忆引擎（持久化 + SRS 回灌 + 弱点仪表盘） | memory / RAG / SRS |
| **M4** ✅ | 评估 + 成本观测（黄金集 + 跑分 CLI + 模型定稿） | eval / observability |
| **M3.1** ✅ | beat 状态机代码化 + HSK 档位 | agent 显式状态机 / 编排 |
| **M3.5** ✅ | 语音输出 TTS + 拼音/声调标注 | 多模态输出 / provider 抽象复用 |
| 进阶 | 语音 + 声调评分 | ASR / speech |

## 设计文档

> 以下为本地规划资料，放在 `docs/`，已按要求通过 `.gitignore` 排除在 Git 之外（链接仅本地有效）。

- [ROADMAP.md](./docs/ROADMAP.md) — ⭐主线路线图：一步步要做什么 + 每步学到的 AI 技能
- [discovery-plan.md](./docs/discovery-plan.md) — 产品发现总计划
- [discovery-translation.md](./docs/discovery-translation.md) — 翻译辅助功能群的 discovery（2026-07-04）
- [prd-error-memory-engine.md](./docs/prd-error-memory-engine.md) — 核心：错误记忆引擎
- [prd-adaptive-dialogue-scripts.md](./docs/prd-adaptive-dialogue-scripts.md) — 自适应脚本系统
- [script-library-starter.md](./docs/script-library-starter.md) — 起步脚本库
- [experiment-e2-wizard-of-oz-playbook.md](./docs/experiment-e2-wizard-of-oz-playbook.md) — E2 验证手册
