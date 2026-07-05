# 执行计划：测评/复习卡牌化独立界面

## 基建
1. `lib/sfx.ts`：加 `card()`（短脆「刷」synth + 文件层）+ 公开分发器。
2. `components/cards/CardStack.vue`（新）：物理卡叠(stackDepth) + 顶卡翻卡(keyed cardKey) + slot + 🔊/autoRead TTS + reduced-motion。

## 视图（替换浮层）
3. `components/review/ReviewView.vue`：把 ReviewDialog 内容搬来，改用 CardStack + 底部共享输入作答；
   quiz 用 stackDepth=min(剩余,6)-1；换卡飞走 + card() 音；作答框删掉(用底部)。intro/done 照旧。
4. `components/assess/AssessView.vue`：把 AssessDialog 内容搬来，CardStack(stackDepth=0)；作答走底部输入。
5. 删 `ReviewDialog.vue` / `AssessDialog.vue`。

## App 接线
6. `App.vue`：内容列 v-if/else-if 加 AssessView(assessActive)/ReviewView(reviewActive)；
   ChatInput 改共享——onComposerSend 路由 + inputDisabled + inputPlaceholder；根级删两个浮层挂载；
   移动端进入测评/复习折叠舞台(StageView collapsed)。destructure useAssess/useReview 所需状态。
7. ChatInput：支持 :placeholder prop（若还没有）。

## 收尾
8. DebugMenu + App onDebugAction 加「card 音效」试听。i18n review.*/assess.* 补齐(已大部分在)。
9. build 过；rg 确认无 AssessDialog/ReviewDialog 残留引用。

## 验证
10. 手测全流程(见 design)；桌面/移动端;浏览面板输入禁用;自由聊天不受影响;reduced-motion。
