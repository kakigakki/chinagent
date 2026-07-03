# M2.9 对话质量冲刺：换模型 + prompt 重写 + 参数调优 + 可靠性修复

## Goal

一次性解决 2026-07-03 全项目 review 定位出的「中文对话很傻」根因，并顺手修掉 review 出的 5 个 HIGH 可靠性问题。详细背景见 `docs/ROADMAP.md` 的 M2.9 节。

## Requirements

### R1. 模型分工纠正（根因 1）
- 对话模型升到中档（默认值改掉 `config.py` 里 openai 的 `gpt-5.4-nano`，或经 `.env` 明确配置）。
- 错误识别 `detect_model` 继续用 nano 级便宜模型（本来的设计意图，现在是反的）。
- 保持供应商抽象不破坏：OpenAI / Anthropic 两条路径都能跑。

### R2. tutor.py 系统提示词重写（根因 3）
- 消除硬矛盾：「每次回复 1~3 句」vs 升档「用更长的句子」→ 弹性表述（默认短，用户流畅时可放开聊深）。
- 人设具体化：小梅补上年龄/城市/职业/兴趣/说话习惯（2~3 行），消灭通用客服腔。
- 加 2~3 段完整多轮对话 few-shot：自然聊天（追问+recast+分享自己）/ 用户卡住时降档 / 用户流畅时升档，各一段。
- 扩充日本学习者系统性错误模式：假朋友之外加「的/得/地」、「了」的过度回避、SOV 语序迁移、量词缺失，各配一个 recast 示例。

### R3. scripts.py 场景提示词减负（根因 3 延伸）
- 「保持角色」一节的「严禁/❌」负面清单压缩为一条正向原则 + 最多 2~3 个反例。
- beat 状态机代码化**不在本期范围**（那是 M3.1），本期只动 prompt 文本。

### R4. LLM 参数调优（根因 7）
- 对话 temperature 0.7~0.8；detect/structured 0~0.2。
- 统一 OpenAI（`max_completion_tokens=2048`）与 Anthropic（`max_tokens=1024`）的上限为同一常量，量级贴合「短回复」的实际需要。

### R5. 前端对话历史卫生（根因 6）
- 请求失败的「⚠️ 出错了…」文案不再写入 assistant 消息内容（改独立 UI 错误态），避免回灌 LLM 上下文。
- 场景种子指令「（请开始这个场景…）」不再永驻历史每轮重发（首轮后剔除，或改由后端注入）。

### R6. 可靠性修复（review 5 个 HIGH）
1. `routers/chat.py` SSE 生成器加 try/except，LLM 异常时发错误事件而非静默截断；前端识别错误事件并展示。
2. `routers/errors.py` 落库失败单独捕获，不殃及已成功的识别结果（不再 500）。
3. `models/error.py` 给 `(user_id, dedup_key)` 加联合唯一约束（注意：SQLite 已有旧表，需处理已存在数据/表结构迁移或重建）。
4. `llm/client.py` OpenAI/Anthropic 客户端加 `timeout`。
5. `schemas/chat.py` `Message.role` 改 `Literal["user", "assistant"]`。

## Constraints

- 遵守项目风格：后端逐行教材级注释（见 `.claude/` 记忆与既有代码风格）。
- 不引入新依赖（本期全部用现有栈可完成）。
- 不动数据库数据模型的业务含义（唯一约束除外）。
- prompt 改动要在 Langfuse 上可对比（改前后各跑一组相同测试对话）。

## Acceptance Criteria

- [x] `uv run pytest` 全绿（13 passed）；`uv run ruff check .` 无报错；前端 `npm run build` 通过。
- [x] 对话默认走中档模型（gpt-5.4-mini）、detect 走便宜模型（gpt-5.4-nano）——实机冒烟确认，Langfuse trace 已生成。
- [x] tutor.py 含具体人设（26岁/上海/编辑/口癖）+ 3 段多轮 few-shot；「1~3 句」改为弹性长度，与升档规则不再矛盾。
- [x] 同一组测试对话改前 vs 改后对比（`research/transcript-baseline.md` / `transcript-after.md`）：
      「勉強」误读消失、加粗/菜单式罗列消失、出现自我分享和自然追问、便利店重复确认消失。质变级改善。
- [x] SSE 错误语义：单测覆盖（异常→error 事件、无 [DONE]；正常→[DONE]）；前端只写独立 error 状态并新增错误横幅 UI。
      ※ 浏览器里的手动断网验证留给下次起前端时顺手做（逻辑已过 build + review）。
- [x] 去重并发安全：`(user_id, dedup_key)` 唯一约束 + IntegrityError 转更新路径均有单测；
      同点两次落库 → 单行 `occurrence_count=2` 已验证（真·并行压测不在本期范围）。
- [x] `role: "system"` 请求被 422 拒绝（单测）。
