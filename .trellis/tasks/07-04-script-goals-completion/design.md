# 技术设计：脚本目标清单 + AI 判定通关 + 庆祝 + 完成记录

## 总体架构

三层并行、互不侵犯：
- **beat 状态机**（不动）：仍驱动小梅演出、`/detect` 推进 `beat_index`。
- **目标清单（新）**：脚本自带 `goals`（用户可见小目标）；每轮用户发言后，一个**独立 LLM 判官**
  （不碰 detect）判定各目标是否达成 → 前端清单实时点亮。
- **通关记录（新）**：全目标达成 → 庆祝 + 持久化「完成过 N 次」；场景列表显示 ✓ 徽章。

判定时机沿用 detect 的位置：useChat.send() 里已有 `detectErrors(...)` 并行调用，
在脚本模式下**并排**加一个 `checkGoals(...)` 并行调用（同一 payload，互不阻塞对话）。

## 后端

### 1. Script 加 goals（`schemas/script.py`）

`Script` 增字段 `goals: list[str] = Field(default_factory=list)`（1~3 个用户可见中文小目标，
短句、可判定）。放在 `goal`（整体一句话，保留）之外——`goals` 是清单/胜利条件，`goal`/`success`
继续喂 prompt。default_factory 保证旧数据/自定义脚本缺省不炸。

### 2. 内置脚本填 goals（`services/scripts.py`）

12 个内置脚本各补 2~3 个 goals（从 beats 提炼成用户视角短句，如便利店：
`["跟店员打招呼","问清商品价格","完成结账"]`）。不动 beats / success / build_script_system_prompt。

### 3. 自定义脚本生成 goals（`services/custom_scripts.py` + 生成 prompt）

`generate()` 走 `response_model=Script`，Script 加了 goals 后模型会一并产出；在
`build_custom_script_prompt`（prompts）里补一句要求：产出 1~3 个「用户可见、可判定」的 goals。
不需要改 save/list（payload 整块 JSON 自动带 goals）。

### 4. 目标判官（新 `services/goal_judge.py` + `prompts/goal_judge.py`）

```
class GoalProgress(BaseModel):          # LLM 输出结构
    completed_indices: list[int]        # 已达成的目标序号（1-based，模型好数）

def judge_goals(messages: list[Message], goals: list[str]) -> list[bool]:
    # 空 goals → 直接 [] ；否则把 goals 编号进 prompt，complete_structured 判官（detect_model 便宜档）
    # 把 completed_indices 转成对齐 goals 顺序的 bool[]（越界/重复安全过滤）
```

judge prompt（**独立于 detect**）：说明这是场景练习、给编号目标清单，
判定「**用户本人**是否真的说到/做到了每个目标」（不是小梅替他说、不是差不多），返回已达成序号。
窄任务 + schema，走 detect_model。判官只读对话 + goals，不需要 beat。

### 5. 通关记录表（新 `models/script_completion.py`）

```
class ScriptCompletion(SQLModel, table=True):
    __tablename__ = "script_completions"
    id: int | None = Field(default=None, primary_key=True)
    user_id: str = Field(index=True, foreign_key="users.id")
    script_id: str = Field(index=True)         # 内置("d1")或自定义("custom-…")同命名空间
    times_completed: int = 0
    first_completed_at / last_completed_at: datetime
    # (user_id, script_id) 逻辑唯一：仓储层 upsert（查到就 times+1、更新 last，否则新建）
```
新表 → `init_db` 的 create_all 自动建（无需删库；参考 CustomScript 当时的处理）。
在 `models/__init__.py` 出口登记。

### 6. 通关仓储（新 `services/completion_store.py`）

- `record_completion(session, user_id, script_id) -> int`：upsert，返回新的 times_completed（ensure_user 先行）。
- `list_completions(session, user_id) -> dict[str,int]`：{script_id: times_completed}，给徽章用。

### 7. 路由（`routers/scripts.py` 增 3 个端点）

- `POST /scripts/{id}/progress` body `{messages}` → `{goals_met: list[bool]}`：
  get_script_for 拿 goals（拿不到 script → goals_met=[]）；judge_goals；**判官失败不 500**，
  catch 后返回全 false（`{goals_met: [False]*len(goals)}`）——判定是锦上添花，绝不打断对话。
- `POST /scripts/{id}/complete` → `{script_id, times_completed}`：record_completion。
- `GET /scripts/completions` → `{completions: {script_id: times}}`（或 list），给 picker 徽章。

schema 放 `schemas/script.py`：`GoalProgressRequest{messages}`, `GoalProgressResult{goals_met}`,
`CompleteResult{script_id, times_completed}`, `CompletionsResult{completions: dict[str,int]}`。
messages 复用 chat 的 Message。

## 前端

### 8. API（`api/scriptApi.ts` 增）

- `checkGoals(scriptId, messages) -> boolean[]`（POST progress，失败抛错交调用方静默）。
- `completeScript(scriptId) -> {times_completed}`（POST complete）。
- `fetchCompletions() -> Record<string, number>`（GET completions）。
- `types.ts` 的 `Script` 加 `goals: string[]`。

### 9. useChat 接目标进度 + 通关（`composables/useChat.ts`）

- 新状态：`goals: Ref<string[]>`、`goalsMet: Ref<boolean[]>`、`celebration: Ref<{title,goals}|null>`。
- `startScript(id, goals=[], title='')`：记下 goals、`goalsMet = goals.map(()=>false)`、celebration=null。
  （App.onSelect 传 script.goals / script.title）
- `send()` 脚本模式：并排加 `checkGoals(scriptId, payload)`（不 await，`.then` 里
  **单调 OR** 进 goalsMet：`met[i] = met[i] || r[i]`，防判官抖动回退；`.catch` 静默）。
  达成后若 `goalsMet` 全 true 且 celebration 还没触发 → 置 `celebration={title,goals}`，
  并 `completeScript(id)`（记录，fire-and-forget），播一个大 √ 音效（sfx 里加或复用 ding）。
- `exitScript()` / `startScript()`：清 goals/goalsMet/celebration。
- `dismissCelebration()`：清 celebration + `exitScript()`（继续按钮走这里）。
- 导出上述新状态/方法。

### 10. 任务清单 UI（新 `components/script/ScriptGoals.vue`）

脚本模式下显示在消息区上方的一张小卡：标题「任务」+ goals 列表，每项 `⬜/✅`（met 打勾）。
打勾用 tokens 风 + 勾选动画（scoped @keyframes，reduced-motion 降级）。App 在
`scriptId!==null && goals.length` 时渲染，传 `:goals` `:met`。原子类优先。

### 11. 通关庆祝（新 `components/script/ScriptCelebration.vue`）

全屏浮层（fixed inset-0 z-50），Duolingo 式强正反馈：庆祝色块/彩带（CSS 动画，纯装饰）+
大字「太棒了，通关！🎉」+ 列出达成的目标（全部打勾）+ 一个「继续」按钮 → dismissCelebration。
App 在 `celebration!==null` 时渲染。信号足、动画到位但 reduced-motion 降为纯 fade。
（这是本任务的"signature 时刻"，把boldness花在这里；清单卡保持安静。）

### 12. 场景列表 ✓ 徽章（`ScriptPicker.vue` + 数据源）

App/useScripts 拉 `fetchCompletions()`（进入 picker 时或 onMounted），把 `{id:times}` 传给
ScriptPicker；卡片上 times>0 显示「已通关 ✓」小徽章（重玩不禁用）。通关后 dismiss 时刷新
completions（下次开 picker 就带上新徽章）。

### 13. App.vue 接线

- `onSelect(script)` → `startScript(script.id, script.goals, script.title)`。
- 脚本视图上方挂 `<ScriptGoals>`；根层挂 `<ScriptCelebration>`（celebration 驱动）。
- 拉 completions 传给 ScriptPicker。

## 兼容 / 回滚

- 新表 `script_completions` 由 create_all 自动建，**无需删库**、无破坏性迁移。
- Script.goals 有默认空列表：老自定义脚本 payload 缺 goals → 反序列化为 []（清单不显示，不炸）。
- detect / beat / chat 流程零改动（判定/通关全是并行附加）。
- 判官/记录任何失败都静默降级，绝不打断对话。
- 回滚 = 还原这批文件 + 删新表（可留空表无害）。

## 数据一致性要点

- goalsMet 单调递增（前端 OR），避免判官抖动导致已点亮的目标回退。
- 通关只在 goalsMet 首次全 true 时触发一次（celebration 置位即闸门），completeScript 幂等语义靠
  「一次会话触发一次」保证；重玩是新的一次 startScript，闸门重置，可再次通关 → times+1。
