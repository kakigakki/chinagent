# 技术设计：通关庆祝增强 + 舞台 happy + 已通关态 + Debug 菜单

纯前端。核心是给 useChat 加一个「已通关」态（script 完成但留在场景），并把庆祝流程从
「继续=退出」改成「继续=进已通关态 / 回到主界面=退出」。

## 状态模型（useChat）

现有：`scriptId` / `beatIndex` / `goals` / `goalsMet` / `celebration`。新增：

- `cleared: Ref<boolean>` —— 该场景已通关且**留在场景复习**中（true 时输入禁用、显示结算卡）。

流程改造：
- **全目标达成首次**（send() 里 `onScriptCleared`）：保持现有——置 `celebration`（驱动全屏浮层）、
  `completeScript()`；音效从 `ding()` 换 **`fanfare()`**。（happy 由 App 依 celebration/cleared 派生，见下。）
- **`dismissCelebration()`（「继续」）改语义**：`celebration.value=null`；**`cleared.value=true`**；
  **不**清空 messages/scriptId/goals/beatIndex。（App 侧据 cleared 渲染结算卡+轻彩带、禁用输入、滚到底。）
- **新增 `backToMain()`（「回到主界面」）**：调 `exitScript()`（真正清空退出）。
- `exitScript()` / `startScript()`：新增复位 `cleared.value=false`（其余复位照旧）。

导出新增 `cleared`、`backToMain`。`goals` 在 cleared 态仍保留（结算卡列它、全打勾）。

## 舞台 happy（StageView）

StageView 当前 `state` 是 `isLoading→thinking / speaking→speaking / else idle` 的纯计算。
加**外部覆盖**（不改既有映射优先级，只在最前面插两层）：

- 新 prop：`happy?: boolean`（App 传 `:happy="!!celebration || cleared"`）、
  `debugState?: CharaState | null`（Debug 菜单用，见下）。
- `state` 计算改为：`debugState ?? (happy ? 'happy' : 现有映射)`。
- 立绘取图 `c.images[state] || c.images.idle`——happy.png 已在 `activeCharacter.images.happy`，天然生效；
  happy 态动效沿用 breathe（或加个轻微 bounce，可选，先复用 breathe）。

## 庆祝浮层增强（ScriptCelebration）

- **彩带分波**：把现在写死的 12 片单次落，抽成复用组件 `Confetti`（见下），本浮层用**密集 + 多波 + ~3.5s**。
- **继续按钮延迟**：按钮 `v-if` 由一个 `onMounted` 后 setTimeout ~1000ms 置 true 的本地 ref 控制
  （淡入过渡）；reduced-motion 下延迟可缩短或立即（沿用 media 降级思路，最少化）。
- happy 立绘不放浮层（决策 ②：happy 在舞台）；浮层主视觉仍是 ⭐ 星章（保留现状）。

## 复用彩带组件（新 `components/effects/Confetti.vue`）

props：`pieces?`（片数）、`waves?`（波数）、`durationMs?`、`loopOnce?`。渲染 N 片绝对定位碎片，
按 `wave` 错峰 animation-delay 落下。tokens 四色（matcha/honey/brick/info）。`pointer-events:none`。
`prefers-reduced-motion` 下不渲染（同现浮层做法）。
- 浮层：`pieces≈18, waves≈3, duration≈3500`。
- 聊天区已通关轻彩带：`pieces≈10, waves≈1, duration≈2000`（稀疏、一过、不常驻）。

## 结算卡 + 聊天区彩带（已通关态 UI）

- 新组件 `components/script/ScriptClearedCard.vue`：🎉「通关！」+ 目标全打勾清单 +「回到主界面」按钮。
  纸感卡（tokens），emit `back`。
- 放置：**在 MessageList 底部、滚动区内**——给 MessageList 加 `#footer` 具名插槽（作为 TransitionGroup
  内一个稳定 key 的子节点渲染在消息之后），App 在 cleared 时把结算卡塞进该插槽。
- **滚到底**：给 MessageList 加 prop `cleared?: boolean`，纳入 `useAutoScroll` 的 key 数组
  （cleared 翻 true → 触发一次滚动，把结算卡滚进视野）。
- 聊天区轻彩带：App 在 cleared 态于内容列渲染一个 `<Confetti>`（absolute 覆盖聊天区、pointer-events:none）；
  一次性（2s 后 CSS 动画结束自然消失，或渲染后 setTimeout 卸载）。

## 输入禁用（ChatInput）

App 已有 `:disabled="pickerOpen || weaknessOpen || vocabOpen"` → 追加 `|| cleared`。

## Debug 菜单（?debug=1）

- **开关**：`lib/debug.ts` 导出 `debugEnabled`（模块级常量：`new URLSearchParams(location.search).get('debug')==='1'`，
  读一次、不持久化）。非 debug 时相关组件/逻辑**完全不挂载**。
- **组件** `components/debug/DebugMenu.vue`：左下角 fixed ⚙ 齿轮浮标（`z-40`，低于庆祝浮层 z-50），
  点开一个小面板（popover 或简单 v-if 面板）列 10 个按钮。DebugMenu 是「哑」按钮列，
  通过 `emit('action', id)` 上抛动作 id；**所有动作由 App 的 `onDebugAction(id)` 集中实现**
  （App 持 useChat 全部 refs/方法，也能 import sfx）。
- App `onDebugAction(id)` 分派（10 个）：
  1. `celebrate`：`celebration.value = {scriptId:'debug', title:'调试场景', goals:['目标一','目标二','目标三']}`。
     （debug 下「继续」dismissCelebration 会置 cleared——但无真消息；见 #2 一并造）
  2. `preview-cleared`：塞几条假消息进 `messages`、设 `goals`/`goalsMet` 全 true、`scriptId='debug'`、
     `cleared=true`（→ 结算卡 + 轻彩带 + 输入禁用 + 舞台 happy 全部现形）。
  3. `happy-toggle`：切 `debugStageState` 在 `'happy'` / `null` 之间（App 持 `debugStageState` ref，传 StageView）。
  4. `error-1`：往 messages 造一对「假用户句 + 假小梅回复」并给 `errorsByIndex` 挂 1 张示例 ErrorRecord。
  5. `error-3`：同上但挂 3 张（看便签错峰 stagger 落下）。
  6-9. `sfx-fanfare/ding/pop/page`：直接调对应 sfx 函数。
  10. `chara-cycle`：点一次把 `debugStageState` 在 idle→thinking→speaking→happy→null 间轮进一格。
- `debugStageState: Ref<CharaState|null>`（App 持有，传 StageView 的 `debug-state`）。#3/#10 都写它。
- 退出/清场（backToMain / exitScript）应一并清 `debugStageState`（回归真实状态机）。

## 涉及文件

- 改：`composables/useChat.ts`、`lib/sfx.ts`(+fanfare)、`components/script/ScriptCelebration.vue`、
  `components/stage/StageView.vue`、`components/chat/MessageList.vue`(+footer slot & cleared key)、`App.vue`。
- 新：`components/effects/Confetti.vue`、`components/script/ScriptClearedCard.vue`、
  `components/debug/DebugMenu.vue`、`lib/debug.ts`。
- 无改：`characters/index.ts`（happy.png 已加载）、ChatInput（仅 App 传参变化）、后端一律不动。

## 兼容 / 回滚

- 无 API/后端/DB 改动。Debug 全部 `?debug=1` 门控，生产不受影响。
- cleared 是新增分支，正常闯关不受影响（未通关时 cleared 恒 false）。
- 回滚 = 还原这批前端文件。

## 待验证的坑

- MessageList footer 塞进 TransitionGroup：需稳定 key、别触发 leave 动画错乱（沿用 msg 组不定义 leave 的现状）。
- debug「继续」进 cleared 但无真消息时结算卡也要能显示（结算卡只依赖 goals，不依赖 messages）。
- 庆祝浮层 z-50 > DebugMenu z-40：debug 触发庆祝时浮层盖住齿轮，符合预期。
