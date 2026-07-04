# 执行计划：脚本目标清单 + 通关

## 后端（先做，冒烟过再动前端）

1. `schemas/script.py`：Script 加 `goals: list[str] = Field(default_factory=list)`。加
   `GoalProgressRequest{messages}` / `GoalProgressResult{goals_met: list[bool]}` /
   `CompleteResult{script_id, times_completed}` / `CompletionsResult{completions: dict[str,int]}`。
2. `services/scripts.py`：12 个内置脚本各补 2~3 个 `goals`（用户视角短句，从 beats 提炼）。不动其余。
3. `prompts/`（自定义脚本生成 prompt）：补「产出 1~3 个用户可见、可判定的 goals」。
4. `prompts/goal_judge.py`（新）：GOAL_JUDGE_PROMPT（独立于 detect，判用户是否真达成各编号目标）。
   `prompts/__init__.py` 出口登记（若需要）。
5. `services/goal_judge.py`（新）：`GoalProgress{completed_indices}` + `judge_goals(messages, goals)->bool[]`
   （空 goals 直接 []；detect_model；越界过滤；对齐 goals 顺序）。
6. `models/script_completion.py`（新）：ScriptCompletion 表；`models/__init__.py` 登记。
7. `services/completion_store.py`（新）：`record_completion` / `list_completions`（ensure_user 借 error_store）。
8. `routers/scripts.py`：加 `POST /scripts/{id}/progress`（judge，失败返回全 false，不 500）、
   `POST /scripts/{id}/complete`、`GET /scripts/completions`。
9. 冒烟：起服务或直接 import——(a) get 一个脚本看有 goals；(b) judge_goals(简短达成对话, goals) 返回合理 bool[]；
   (c) record_completion 两次 → times 1→2；list_completions 带上。贴关键输出。

## 前端

10. `types.ts`：Script 加 `goals: string[]`。`api/scriptApi.ts`：加 checkGoals / completeScript / fetchCompletions。
11. `composables/useChat.ts`：加 goals/goalsMet/celebration 状态；startScript(id,goals,title) 初始化；
    send() 脚本模式并排 checkGoals → 单调 OR 进 goalsMet；全 true 首次 → celebration 置位 + completeScript；
    exitScript/startScript 清理；dismissCelebration()=清+exitScript。导出新符号。
12. `components/script/ScriptGoals.vue`（新）：任务清单卡（⬜/✅ + 打勾动画，原子类优先，reduced-motion）。
13. `components/script/ScriptCelebration.vue`（新）：全屏通关庆祝浮层（signature 时刻，强动画 + 继续按钮）。
14. `components/script/ScriptPicker.vue`：已通关脚本显示「✓ 已通关」徽章（吃 completions map）。
15. `App.vue`：onSelect→startScript(script.id,script.goals,script.title)；挂 ScriptGoals（脚本视图上方）+
    ScriptCelebration（根层）；拉 fetchCompletions 传 picker；通关 dismiss 后刷新 completions。
16. `npm run build` 过；rg 确认无类型/引用问题。

## 验证

- 手测：进「便利店」→ 任务清单出现（3 项空框）→ 逐步完成对话 → 清单逐条打勾 → 全亮触发全屏庆祝 →
  继续 → 退出场景 → 场景列表「便利店」显示 ✓ 已通关 → 重玩仍可、再通关 times+1。
- 判官/网络失败：断开或 mock 502 → 对话照常、清单不动、不报错、不打断。
- 自定义脚本：生成一个 → payload 带 goals → 进入也有清单。

## 回滚点

- 后端 1-8 先行，9 冒烟过再动前端。新表自动建、无删库。前端出问题只回滚 10-15。
