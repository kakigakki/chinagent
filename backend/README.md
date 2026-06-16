# chinagent 后端（Python / FastAPI）

面向日本人的 AI 中文学习伙伴 —— 后端服务。
当前进度：**M0 = 流式对话 + 自适应中文导师**。

## 目录
```
backend/
├── app/
│   ├── prompts.py   # 系统提示词（导师人格 + 自适应 + 纠错规则）← prompt engineering
│   ├── llm.py       # Claude 调用 + 流式输出 ← LLM integration / streaming
│   └── main.py      # FastAPI：POST /chat/stream（SSE）← 后端 / 流式接口
├── cli.py           # 终端聊天，不用前端就能测 AI 核心
├── requirements.txt
└── .env.example
```

## 安装与运行

```bash
# 1. 进入 backend 目录
cd backend

# 2.（推荐）建虚拟环境
python3 -m venv .venv
source .venv/bin/activate

# 3. 装依赖
pip install -r requirements.txt

# 4. 配置 API Key（默认供应商：OpenAI）
cp .env.example .env
# 编辑 .env，填入 OPENAI_API_KEY
# Key 获取：https://platform.openai.com/api-keys
#
# 供应商可切换（默认 openai）：
#   想切回 Anthropic → 在 .env 里加  LLM_PROVIDER=anthropic  并填 ANTHROPIC_API_KEY
#   想换模型         → 加  CHINAGENT_MODEL=gpt-4o-mini  （更省/更快）

# 5a. 终端里直接聊天（最快验证 AI 核心）
python cli.py

# 5b. 或起 HTTP 服务（给将来的 Vue 前端用）
uvicorn app.main:app --reload
# 健康检查： curl http://127.0.0.1:8000/health
# API 文档： http://127.0.0.1:8000/docs
```

## 调用流式接口示例

```bash
curl -N -X POST http://127.0.0.1:8000/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"messages":[{"role":"user","content":"你好，我想练习中文"}]}'
```

返回是 Server-Sent Events，逐段吐字：
```
data: {"text": "你好"}
data: {"text": "！很高兴"}
...
data: [DONE]
```

## 学习路线（里程碑）
- **M0（已完成）**：流式对话 + 自适应导师系统提示词
- **M1**：脚本引擎（商务/日常/旅游 beats 驱动 + 自适应升降档）
- **M2**：错误识别 → 结构化输出（structured output / tool use）→ `ErrorRecord`
- **M3**：错误记忆持久化（SQLite）+ 检索回灌（memory / RAG / SRS）
- **M4**：评估 + 成本观测
- 之后：接 Vue3 / Nuxt3 前端

> 设计文档见 `../docs/` 目录：`../docs/prd-error-memory-engine.md`、`../docs/prd-adaptive-dialogue-scripts.md`、`../docs/script-library-starter.md`（本地文档，未纳入 Git）
