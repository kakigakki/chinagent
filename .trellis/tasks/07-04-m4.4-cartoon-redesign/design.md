# M4.4 技术设计

## 1. Design Tokens（`src/styles/tokens.css`，一切颜色圆角阴影的唯一来源）

```css
:root {
  /* 纸与墨（喫茶店的下午） */
  --paper: #FAF6EF;        /* 页面底：奶油纸 */
  --paper-deep: #F1EADF;   /* 面板/卡片底：深一度的纸 */
  --ink: #3F3A33;          /* 正文墨色（暖棕灰，不用纯黑） */
  --ink-soft: #7A7268;     /* 次要文字 */
  /* 主色与点缀 */
  --matcha: #4A7A63;       /* 主色：抹茶墨绿（按钮/链接/进度） */
  --brick: #C96F4A;        /* 点缀：砖红（小梅的角色色，V1 与全局点缀合一） */
  --honey: #E5B84B;        /* 强调：蜂蜜黄（徽章/星标） */
  /* 语义色（都往柔和调） */
  --ok: #5B8C5A;  --warn: #C0564A;
  /* 形状与影 */
  --radius-card: 16px; --radius-bubble: 18px; --radius-btn: 12px;
  --shadow-soft: 0 2px 8px rgba(63,58,51,.10);
  --border-sketch: 1.5px solid rgba(63,58,51,.14);  /* 手绘感描边 */
  /* 角色点缀色（多角色伏笔：换角色=换这一个变量） */
  --chara-accent: var(--brick);
}
```
- 纸质纹理：`body` 上叠一层极淡的 SVG feTurbulence 噪点（data-uri，透明度 ~3%），绘本纸感的点睛。
- daisyUI theme 自定义一份 `kissaten`，其变量全部引用上面 tokens（行为组件自动跟色）。

## 2. 字体（Q6 双层）

- `npm install lxgw-wenkai-webfont`（预分片 woff2 + unicode-range @font-face，浏览器按需拉分片
  ——**免掉自建子集化工具链**；若该包不可用，备选 `cn-fontsource-lxgw-wen-kai-regular`，
  再不行才回退 fonttools pyftsubset 手工子集）。
- CSS：`--font-hand: 'LXGW WenKai', serif` 只用于：小梅台词（舞台字幕 + 她的气泡）、
  页面标题、场景名、按钮文字。正文/日语释义/弱点面板 = 系统字体栈。
- `font-display: swap`（包内已带）；首屏最坏情况是先系统字体后换脸，可接受。

## 3. 角色配置（Q7 多角色插座）

`src/characters/index.ts`：
```ts
export interface Character {
  id: string; name: string; tagline: string
  accent: string                       // CSS 颜色，写入 --chara-accent
  images: { idle: string; happy: string; thinking: string; speaking: string }
  placeholder?: boolean                // true = 用内置 SVG 占位
}
export const CHARACTERS: Character[] = [{ id: 'xiaomei', name: '小梅', tagline: '喫茶店的中文老师',
  accent: '#C96F4A', images: {…assets/characters/xiaomei/{idle,happy,thinking,speaking}.png}, placeholder: true }]
export const activeCharacter = ref(CHARACTERS[0])   // V1 固定小梅
```
- 立绘文件约定：`src/assets/characters/<id>/{idle|happy|thinking|speaking}.png`（透明底）。
  `placeholder: true` 或图片 404 → 渲染内置 `PlaceholderChara.vue`（SVG 几何小人，同样有三态动效）。
- ⚙︎ 设置里加「更换老师」条目：列出 CHARACTERS（现在只有小梅，置灰注明"敬请期待"）。
- 音色/人设卡的每角色化**不在本期**（后端零改动铁律）；V1 音色沿用全局配置。

## 4. 舞台组件（核心新组件）

`src/components/stage/StageView.vue`：
```
┌─ StageView ────────────────────────────┐
│ [背景层] 场景图 or 默认喫茶店内景（cover）    │
│ [角色层] 立绘（底部对齐，高度~85%）          │
│   状态: idle=呼吸(scale/translateY 4s 循环) │
│         thinking=歪头+浮动"…"气泡           │
│         speaking=轻微律动+♪音符粒子上飘      │
│ [台词层] 底部字幕条：小梅当前句（手写体，     │
│   与音声同步 reveal 联动——舞台是它的第一现场）│
│ [信息层] 左上角色名牌「小梅」；场景模式时      │
│   右上 场景名+「第 i/N 步」徽章（从 header 迁入）│
└────────────────────────────────────────┘
```
- 状态机映射（全部来自既有 refs，零新增后端语义）：`isLoading→thinking`、
  `speaking(useAudio)→speaking`、其余→idle。开心差分 V1 先不用（缺触发信号，留着）。
- 场景背景：`assets/scenes/<script_id>.jpg` 有则用、无则默认 `kissaten.jpg`（P0 只有默认图，
  占位期用 CSS 渐变+大圆桌剪影兜底）。
- 动效全部 CSS keyframes；`prefers-reduced-motion: reduce` 时只保留淡入淡出。

## 5. 布局（Q4 响应式两档）

`App.vue` 重排：
- 移动/窄屏（<lg）：竖排 — StageView（40vh，可折叠成 96px 迷你条）→ 聊天流 → 错误横幅 → 输入框。
- 桌面（≥lg）：左右 — 左列 StageView（sticky，约 42%），右列 聊天流+输入框；
  ScriptPicker / WeaknessPanel 仍与聊天流互斥占右列。
- ChatHeader 瘦身：场景横幅/进度徽章迁去舞台信息层，header 只剩 标题+选择场景+我的弱点+⚙︎。

## 6. 聊天流的绘本化（改造不重写）

- MessageBubble：小梅气泡=纸白底+手绘描边+手写体+圆角 18px；用户气泡=抹茶底白字。
  🔊 按钮与拼音开关行为不变。
- 台词双呈现：舞台字幕显示"最新一句"，聊天流保留完整历史——同步 reveal 的 reveal 时机不变，
  只是 reveal 目标多了舞台字幕一处。
- ErrorCard：改成"老师的便签"视觉（蜂蜜黄便签纸+胶带贴角+手写体标题），字段布局不变。
- WeaknessPanel / ScriptPicker / ChatInput：V1 只换 tokens（颜色圆角阴影字体），结构不动。

## 7. 资产规格（交给用户的规格书要点，详见 research/asset-prompt-pack.md）

- 立绘：透明底 PNG，1024×1536（2:3 竖构图，腰部以上），4 张差分（idle 微笑/happy 大笑/
  thinking 歪头托腮/speaking 半张口），差分间脸型发型服装严格一致（垫图迭代）。
- 背景：1792×1024 横构图，水彩绘本质地，默认图=温暖的喫茶店内景（木桌/绿植/暖光）。

## 8. 风险与回滚

- 立绘迟到 → 占位角色不难看（几何风也是一种可爱），不阻塞验收。
- 字体包不可用/太大 → 三级降级路径（§2）。
- 布局重排影响自动滚动/同步 reveal → 现有 MessageList 滚动逻辑保留原样迁移，验收清单逐项过。
- 整体回滚：前端独立 commit 链，revert 即回旧界面（后端零改动）。


## 9. 组件自绘（Q12，弃 daisyUI）

- `npm uninstall daisyui`；style.css 的 kissaten @plugin 块删除，改为直接的 tokens 样式；
  index.html 的 data-theme 移除。
- BaseButton：手绘按钮（纸底/抹茶实底两 variant + ghost），--border-sketch、--radius-btn、
  font-hand，`:active` squish（scale .96，100ms）；loading 态用 BaseDots。
- BaseBadge：纸标签（小圆角+描边+可选 accent 底）。
- 新 `BaseDots.vue`：三颗墨点跳动（替代 daisyUI loading-dots 的全部使用点：气泡 hidden/
  舞台字幕等待/按钮 loading）。
- HSK select：原生 `<select>` 化妆（纸底描边圆角+自绘下箭头 background-image）。
- ⚙︎ 菜单：原生 popover API（`popovertarget`），纸面板+手绘描边；键盘 Esc/焦点由浏览器管。
- 拼音/自动朗读/音效 toggle：`<input type=checkbox>` 自绘手绘开关（轨道抹茶/滑块纸白圆点）。
- 完成判定：全局 grep 无 `btn|badge|select-|dropdown|toggle|loading-` 等 daisyUI 类名残留。

## 10. 动效体系（Q13，纸的物理）

`src/styles/motion.css`：`--dur-quick:150ms; --dur-gentle:220ms; --dur-stage:400ms;
--ease-pop:cubic-bezier(.34,1.56,.64,1); --ease-paper:ease-out`。
- 高频（克制）：消息气泡进场 fade+上移 4px（TransitionGroup，200ms）；按钮 squish；输入框 focus 描边过渡。
- 低频（戏剧）：
  - **便签入场**（灵魂时刻）：整卡从 -3° 落下微弹定格到 ±0.7°（scale 1.04→1，350ms --ease-pop），
    胶带（::before）延迟 ~200ms scaleY 压上——压上瞬间触发音效「啵」。
  - 面板切换（ScriptPicker/Weakness）：纸片滑入（translateY 8px + fade，220ms）；列表行 stagger 30ms。
  - 舞台场景背景切换：交叉淡化 400ms。
- 全部 CSS + Vue Transition/TransitionGroup，零新依赖；`prefers-reduced-motion` 降为纯 fade/无动画。

## 11. 音效（Q14，Web Audio 合成）

`src/lib/sfx.ts`：模块级 AudioContext 单例（首次用户手势后 ensure；`ctx.state !== 'running'`
时静默跳过——autoplay 策略下绝不报错）。总音量 GainNode ~0.25。
- `pop()`：正弦 300→150Hz 快速滑落 + 80ms 指数衰减（便签贴上的「啵」）。
- `ding()`：三角波 880Hz + 1320Hz 泛音，400ms 衰减（beat 通过的「叮～」，触发点=
  useChat 里 beat_completed===true 推进指针处）。
- `page()`：带通滤波白噪声 150ms 扫频（场景开场的「唰」，触发点=startScript）。
- prefs.ts 加 `sfxOn`（默认 true）；⚙︎ 菜单加「音效」开关；每个触发点检查 sfxOn。
- 便签 pop 的触发：ErrorCardList 的 TransitionGroup enter 钩子（多张便签只响一次/stagger 轻响）。
