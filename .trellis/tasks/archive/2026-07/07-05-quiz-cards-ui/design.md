# 技术设计：测评/复习卡牌化独立界面

## 布局改造（App.vue）
内容列中段 v-if/else-if 链新增两支：ScriptPicker / WeaknessPanel / VocabPanel / **AssessView** /
**ReviewView** / (else) 对话。AssessView 在 `assessActive`(useAssess.active)、ReviewView 在
`reviewActive`(useReview.active) 时显示；打开测评/复习即互斥关掉其它面板。
移动端：进入测评/复习时把 StageView 折叠（复用其 collapsed localStorage 或加个 prop）。

## 共享输入（ChatInput 模式路由）
底部 ChatInput 保持 `v-model="input"`(useChat.input 当唯一文本缓冲)。App 新增：
- `onComposerSend()`：assessActive→`assessSubmit(input); input=''` / reviewActive→`reviewSubmit(input); input=''`
  / 否则 `send()`（chat 自清）。
- `inputDisabled`：浏览面板开 → true；assess → running || result || !question；review → running ||
  answered || stage!=='quiz'；否则 cleared。
- `inputPlaceholder`：按模式给 assess/review/chat 的 placeholder。
ChatInput 传 `:disabled="inputDisabled"` `:placeholder="inputPlaceholder"` `@send="onComposerSend"`。

## 共享卡牌组件（components/cards/CardStack.vue 新）
职责：物理卡叠 + 顶卡翻卡入场 + TTS，内容用**默认插槽**（各视图填题面/判分/盖章）。
- props：`stackDepth?: number = 0`（身后摞数，0~5，测评传 0）、`question: string`（TTS 用）、
  `cardKey: string|number`（变化即触发翻卡入场动画）。
- 渲染：身后 stackDepth 张卡沿（渐进 translate + rotate + 阴影 + 纸色深浅，拟物）＋ 顶卡（flip-in keyed cardKey）
  内含 slot ＋ 右下 🔊（speak(question)）。
- TTS：watch cardKey → 若 autoRead 则 speak(question)；组件卸载 / cardKey 变时 stop() 上一条。
- reduced-motion：翻卡降级 fade。
换卡的 **飞走 + 发牌** 由视图控制（answered 卡 leave 动画 + 下一张 cardKey 变触发 flip-in），
视图在 next() 时播 `card()` 音。

## 视图
- `components/assess/AssessView.vue`（替代 AssessDialog）：用 CardStack（stackDepth=0）。三态：
  提问(卡=小梅题, 作答走底部输入)/结果(卡=HSK+理由, 「设为水平」「再聊聊」)/出错(重试)。
- `components/review/ReviewView.vue`（替代 ReviewDialog）：intro 选量 / quiz（CardStack stackDepth=
  min(剩余,6)-1，卡=题+判分/盖章，「下一张」触发飞走+card()音+next）/ done 集章庆祝(Confetti+fanfare)。
- 旧 AssessDialog.vue / ReviewDialog.vue 删除；根级不再挂它们。

## 音效
- `lib/sfx.ts` 加 `card()`（短促「刷」——比 page 短、更脆的纸片滑动；文件层自动支持 assets/sfx/card.*）
  + 公开分发器。ReviewView/AssessView 换卡时调 card()。
- DebugMenu 加「🃏 音效 card」试听（+ App onDebugAction 分派）。预览翻卡复习动作已在。

## 兼容 / 回滚
- 纯前端。useAssess/useReview 状态机（active/submit/…）语义不变，仅表现层 + 作答来源改。
- 回滚 = 还原前端这批文件。detect/beat/判官/SRS/后端零改动。

## 验证
- build 过；手测：⚙/邀请开测评 → 内容列出卡片、底部输入答题、🔊读题、结果设档；复习入口 → 卡叠(张数
  =min剩余6)、答对盖章、换卡飞走+card()音、集章庆祝;移动端进入折叠舞台;浏览面板时输入禁用;自由聊天照旧。
