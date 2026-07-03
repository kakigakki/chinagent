# M2.9 执行计划

> 顺序原则：先修可靠性（否则 SSE 静默截断会污染后面所有 prompt 效果判断）→ 再换模型/调参 → 最后重写 prompt 并对比验收。
> 每步做完跑一次该步的验证命令，全部完成后跑最后的全量验收。

## 基线记录（动手前）

- [ ] 0.1 用当前代码跑一组基准对话：自由聊 5 轮 + 便利店场景 5 轮，记下 Langfuse trace 链接（改后对比用）。

## Step 1：可靠性修复（R6，约半天）

- [ ] 1.1 `schemas/chat.py`：`Message.role` → `Literal["user", "assistant"]`。
      验证：curl 发 `role: "system"` → 422。
- [ ] 1.2 `llm/client.py`：OpenAI/Anthropic 客户端构造加 `timeout=60.0`。
- [ ] 1.3 `routers/chat.py`：`event_generator` 包 try/except，异常时 yield 错误 SSE 事件 + 正常结束时 yield `[DONE]`；同步改前端 `chatApi.ts`/`useChat.ts` 识别错误事件。
      验证：杀后端 LLM key（临时改成错的）发消息 → 前端出现明确错误态。
- [ ] 1.4 `routers/errors.py`：`save_errors` 单独 try/except，落库失败仅日志、照常返回识别结果。
- [ ] 1.5 `models/error.py`：`(user_id, dedup_key)` 联合唯一约束 + `error_store.py` 改 upsert 语义。
      注意：本地 `chinagent.db` 是旧表结构，SQLite 不支持 ALTER 加约束——学习项目直接删库重建即可（数据不重要），在 commit message 里注明。
      验证：并发两次相同 `/detect` → 单行、count 正确。
- [ ] 1.6 补测试：`tests/test_error_store.py`（去重/复犯累计）+ `/detect` 落库失败不 500（可 monkeypatch session）。

## Step 2：模型与参数（R1 + R4，约 1 小时）

- [ ] 2.1 `config.py`：openai 默认对话模型改中档；`detect_model` 默认显式指向 nano。
- [ ] 2.2 `client.py`：对话路径 temperature 0.75、structured 路径 0.1；两家 max_tokens 统一为模块级常量（对话 1024 足够）。
- [ ] 2.3 验证：跑 CLI 聊两轮，Langfuse 上确认 `/chat/stream` 与 `/detect` 用的模型分开了。

## Step 3：前端历史卫生（R5，约 1 小时）

- [ ] 3.1 `useChat.ts`：失败文案改独立 `error` ref 驱动 UI（不进 `messages`）。
- [ ] 3.2 种子指令处理：首轮发送后从后续 payload 剔除（或后端按 `script_id` + 空历史自动注入，二选一，选简单的前者）。
- [ ] 3.3 验证：断网发消息 → 恢复后再发，检查 network 面板里 messages 不含报错文案和种子指令。

## Step 4：prompt 重写（R2 + R3，约半天~1 天，本期核心）

- [ ] 4.1 `prompts/tutor.py` 按 PRD R2 重写：人设卡 → 正向对话原则 → 弹性长度 → recast（保留）→ 日本学习者错误模式（扩充）→ few-shot 2~3 段。
- [ ] 4.2 `services/scripts.py`：压缩「严禁」清单为正向原则 + ≤3 反例；升降档措辞与新长度规则对齐。
- [ ] 4.3 重跑 0.1 的同一组对话，Langfuse 里改前 vs 改后对比，主观验收「自然度」。
- [ ] 4.4 若效果不满意：只允许再迭代 prompt 两轮（防止无 evals 下的玄学调优陷阱），仍不满意就记录问题、留给 M4 evals 系统解决。

## 收尾

- [ ] 5.1 全量检查：`uv run pytest` / `uv run ruff format . && uv run ruff check .` / `npm run build`。
- [ ] 5.2 对照 prd.md 的 Acceptance Criteria 逐条勾。
- [ ] 5.3 更新 `docs/ROADMAP.md` M2.9 状态为 ✅，按 trellis 流程 spec update + commit。

## 回滚点

- Step 1/2/3 各自独立成 commit，任一步出问题可单独 revert。
- prompt 重写（Step 4）单独 commit；旧 prompt 在 git 历史里，效果不行可秒退。
