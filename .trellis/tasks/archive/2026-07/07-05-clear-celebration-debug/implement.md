# 执行计划：通关庆祝增强 + 舞台 happy + 已通关态 + Debug 菜单

## 顺序（自底向上，先基建再组装）

1. **`lib/sfx.ts`**：加 `fanfare()`（上行琶音，triangle/sine 合成，~0.8s，走 master gain）。
2. **`lib/debug.ts`（新）**：`export const debugEnabled = new URLSearchParams(location.search).get('debug') === '1'`。
3. **`components/effects/Confetti.vue`（新）**：复用彩带（props: pieces/waves/durationMs），tokens 四色、
   pointer-events:none、reduced-motion 不渲染。
4. **`composables/useChat.ts`**：加 `cleared` ref；`dismissCelebration` 改为置 cleared（不清空）；
   加 `backToMain()`=exitScript；`exitScript`/`startScript` 复位 cleared；`onScriptCleared` 里 `ding()`→`fanfare()`；
   导出 `cleared` / `backToMain`。
5. **`components/stage/StageView.vue`**：加 props `happy?`、`debugState?`；`state` 计算改
   `debugState ?? (happy ? 'happy' : 现映射)`。
6. **`components/script/ScriptCelebration.vue`**：彩带换成 `<Confetti pieces=18 waves=3 duration=3500>`；
   继续按钮加 ~1s 延迟淡入（本地 ref + onMounted setTimeout）。
7. **`components/chat/MessageList.vue`**：加 `#footer` 具名插槽（TransitionGroup 内稳定 key 子节点）；
   加 prop `cleared?`，纳入 useAutoScroll key（cleared 翻 true 触发滚到底）。
8. **`components/script/ScriptClearedCard.vue`（新）**：🎉通关 + goals 全打勾 +「回到主界面」按钮（emit back）。
9. **`components/debug/DebugMenu.vue`（新）**：左下 ⚙ 浮标 + 10 按钮面板；`emit('action', id)`。
10. **`App.vue`** 组装：
    - 解构 useChat 加 `cleared` / `backToMain`；`ChatInput :disabled` 追加 `|| cleared`。
    - StageView 传 `:happy="!!celebration || cleared"`、`:debug-state="debugStageState"`。
    - MessageList 传 `:cleared="cleared"` + `#footer` 放 `<ScriptClearedCard>`（cleared 时）+ 聊天区一次性 `<Confetti>`。
    - `debugEnabled` 时挂 `<DebugMenu @action="onDebugAction">`；`debugStageState` ref；实现 `onDebugAction(id)` 10 分派。
    - 结算卡 back → `backToMain()` + 刷新 completions（沿用现有 loadCompletions）。

## 验证

- `npm run build` 过。
- 手测正常流程：闯关全达成 → 浮层彩带更久 + fanfare + 继续按钮延迟出现 → 点继续 → 留在场景、
  输入禁用、滚到底、底部结算卡 + 轻彩带一过、舞台小梅 happy → 点回到主界面 → 清空回自由聊天、列表 ✓ 徽章。
- 手测 debug：`?debug=1` 左下现 ⚙ → 10 个动作逐个点：庆祝浮层 / 预览已通关 / happy 开关 /
  错题×1 / 错题×3 / 四音效 / 立绘循环，均生效；去掉参数 → 齿轮消失、逻辑不挂载。
- reduced-motion（系统开启减弱动效）：彩带不渲染、动画降级不炸。
- 回归：未通关时 cleared 恒 false，正常对话/detect/beat/目标打勾不受影响。

## 回滚点

- 每步可独立提交；出问题回滚对应文件。基建（1-3）无副作用可先落。
