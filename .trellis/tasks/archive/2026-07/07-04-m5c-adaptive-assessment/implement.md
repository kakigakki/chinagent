# 执行计划：小梅自适应诊断问答测评

## 后端

1. `app/schemas/assess.py` 重写：`QAPair` / `AssessTurnRequest` / `AssessTurn`（+ model_validator 双分支校验、reason 假名校验）。删 `AssessRequest` / `AssessResult`。
2. `app/prompts/assess.py` 重写：`ASSESS_TURN_PROMPT` + `FORCE_FINISH_SUFFIX`。删 `ASSESS_PROMPT`。
3. `app/services/assess.py` 重写：`assess_turn(qa)` + `_format_qa` + `MAX_QUESTIONS=6`。删旧 `assess`。
4. `app/routers/assess.py` 改：`POST /assess/turn`（body AssessTurnRequest → AssessTurn），502 兜底。
5. 检查 `app/prompts/__init__.py`、`app/llm/__init__.py` 等出口是否 re-export 了旧名（ASSESS_PROMPT），同步改。
6. 冒烟：起服务，curl `/assess/turn` 空 qa → 得首题；构造一段「初级」问答 → 得下一题或低档；「高级」→ 高档。

## 前端

7. `api/assessApi.ts` 重写：`QAPair` / `AssessTurn` / `assessTurn(qa)`。
8. `composables/useAssess.ts` 重写：单例状态机（active/running/error/qa/question/index/result）+ wire/start/submit/apply/close。
9. 新增 `components/chat/AssessDialog.vue`：三态浮层（提问 / 结果 / 出错），tokens 风、原子类优先，reduced-motion。
10. 删 `components/chat/AssessBanner.vue`；onboarding 邀请改为不依赖 messages ≥3 的极简 invite（可内联在 App.vue 顶部）。
11. `components/chat/SettingsRows.vue` 改：「测评我的水平」→ `start()`；去掉 canAssess / 结果内联 / assessError 那套。
12. `App.vue` 改：`wireAssess(setHskLevel)`、onboarding 条件改 `hskLevel===null`、挂 `<AssessDialog/>`、去掉 userMessageCount 依赖。
13. 类型 / 构建：`npm run build`（或 tsc）过；无 `assess(messages)` / `AssessResult` / `canAssess` 残留引用。

## 验证

- `rg -n "AssessResult|ASSESS_PROMPT|canAssess|userMessageCount|/assess\b|AssessBanner" backend frontend/src` → 无残留。
- 手测：全新用户（无档位）→ 顶部邀请 → 点开 → 小梅逐题问 → 答几题 → 出 HSK n + 日语理由 → 设为我的水平 → 下拉档位同步、邀请消失、聊天记录未被污染。
- 设置里「测评我的水平」也能重开诊断。

## 回滚点

- 后端一组（1-4）先行、冒烟过再动前端；前端出问题只回滚 7-12，后端 `/assess/turn` 可独立存在。
