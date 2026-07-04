# 技术设计：场景日语化

## 后端

### schema（`app/schemas/script.py`）
- `Beat` 加 `intent_ja: str = ""`。
- `Script` 加 `title_ja: str = ""`、`goal_ja: str = ""`、`roles_ja: str = ""`、
  `goals_ja: list[str] = Field(default_factory=list)`。
- 全部可选默认空 → 老数据 / 未填不炸；`build_script_system_prompt` 只读中文字段，零改动。

### 内置脚本（`app/services/scripts.py`）
- 12 个脚本每个补 `title_ja / goal_ja / goals_ja / roles_ja` + 每个 beat 的 `intent_ja`。
- 中文字段一字不动（LLM 仍用它们）。`goals_ja` 与 `goals` 一一对应、同序同长。
- 日译风格：自然、面向日本学习者（同 i18n 的 ja 文案调性）。

### 自定义脚本生成 prompt（`app/prompts/custom_script.py`）
- 要求模型**额外产出** `title_ja/goal_ja/goals_ja/roles_ja` + 每个 beat 的 `intent_ja`（自然日语，
  与中文字段语义一致）。中文字段照旧（喂 LLM）。schema 已有这些字段 → 模型直接填。
- 给一两个双语样例，强调「日语面向学习者、别机翻腔」。

### LLM 侧不变
- `build_script_system_prompt` / detect / goal_judge 全部继续用中文字段，不碰 `_ja`。

## 前端

### 类型（`types/index.ts`）
- `Beat` 加 `intent_ja?: string`；`Script` 加 `title_ja?/goal_ja?/roles_ja?: string`、`goals_ja?: string[]`。

### 显示 helper（新 `lib/scriptDisplay.ts`）
读 i18n 的 `locale`，按语言挑字段、缺则回退中文（响应式：在 computed/模板里用会跟随切换）：
```
import { locale } from '@/lib/i18n'
const jaOn = () => locale.value === 'ja'
export const dispTitle = (s) => (jaOn() && s.title_ja) ? s.title_ja : s.title
export const dispGoal  = (s) => (jaOn() && s.goal_ja) ? s.goal_ja : s.goal
export const dispRoles = (s) => (jaOn() && s.roles_ja) ? s.roles_ja : s.roles
export const dispGoals = (s) => (jaOn() && s.goals_ja?.length) ? s.goals_ja : s.goals
export const dispIntent = (b) => (jaOn() && b.intent_ja) ? b.intent_ja : b.intent
```

### 露出点接 helper
- `ScriptCard.vue`：`{{ dispTitle(script) }}` / `{{ dispGoal(script) }}` / `{{ dispRoles(script) }}`。
- `ScriptPicker.vue` 草稿预览：`dispTitle(draft)` / `dispGoal(draft)` / `dispRoles(draft)` / `v-for b in draft.beats → dispIntent(b)`。
- `StageView.vue`：场景名 `dispTitle(activeScript)`。
- `App.vue`：`onSelect` / `onSaveScript` 调 `startScript(id, dispGoals(s), dispTitle(s))`——
  把**本地化后的 goals + 标题**灌进 useChat → 任务清单 ScriptGoals、通关庆祝、结算卡自动显示日语
  （这三处已从 useChat 拿 goals/title，无需各自再接 helper）。
- 注意：`startScript` 传的是**快照**（当前 locale 的文案）；进入场景后切语言不实时改清单文案——
  可接受（场景内切语言是极少见操作；celebration/goals 快照一致即可）。若要更严谨可后续再说。

## 兼容 / 回滚

- schema 全默认空 → 无 DB 迁移、老 payload 反序列化缺字段即空 → 前端回退中文。
- LLM prompt 零改动 → 小梅中文输出不受影响。
- 回滚 = 还原这批文件。

## 验证

- 后端：起服务 / import，取内置脚本确认 `_ja` 非空；生成一个自定义脚本确认 `_ja` 有值。
- 前端 build 过。
- 手测：JA 界面下 场景列表/草稿预览/任务清单/通关庆祝/舞台场景名 全日语；⚙ 切 ZH → 全回中文；
  小梅对话仍中文；老自定义脚本（若有）显示中文不炸。
