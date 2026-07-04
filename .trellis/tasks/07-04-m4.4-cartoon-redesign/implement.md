# M4.4 执行计划

> 后端零改动铁律。前端每步独立 commit（回滚粒度）。设计细节全在 design.md。

## Step 0：提示词包（用户线立刻可跑）
- [ ] research/asset-prompt-pack.md：ChatGPT 图像生成提示词（立绘4差分+防漂移流程+默认背景）+ 资产规格书。

## Step 1：地基（tokens + 字体 + 角色配置）
- [ ] tokens.css + 纸纹理 + daisyUI `kissaten` 主题接 tokens。
- [ ] lxgw-wenkai-webfont 引入（降级路径见 design §2），--font-hand 只挂台词/标题。
- [ ] characters/index.ts + PlaceholderChara.vue（SVG 占位角色，三态动效）。
- [ ] 验证：npm build；旧界面在新 tokens 下不破（此步不动布局）。

## Step 2：舞台 + 布局重排
- [ ] StageView.vue（背景/角色/台词/信息四层，状态机接 isLoading/speaking）。
- [ ] App.vue 响应式两档重排；ChatHeader 瘦身（场景横幅迁舞台）。
- [ ] 台词字幕与音声同步 reveal 联动（reveal 目标 += 舞台字幕）。
- [ ] 验证：build + 占位角色三态动效可见；reduced-motion 降级。

## Step 3：聊天流与面板绘本化
- [ ] MessageBubble / ErrorCard（便签风）手写重做；MessageList 滚动逻辑原样保留。
- [ ] WeaknessPanel / ScriptPicker / ChatInput 换 tokens。
- [ ] 验证：build + 功能清单逐项手过（朗读/同步/拼音/纠错卡/进度/HSK/弱点）。

## Step 4：收尾
- [ ] pytest 全绿（应零变化）；diff 确认后端零触碰。
- [ ] 移动端窗口宽度目检不破版。
- [ ] ROADMAP/README 状态、journal、commit、archive。
- [ ] **用户真机目检签收**（正式验收步骤）→ 立绘到货后即插替换占位。
