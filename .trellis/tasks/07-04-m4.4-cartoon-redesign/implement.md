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

## Step 5：组件自绘 + 删 daisyUI（design §9）
- [ ] BaseDots / BaseButton / BaseBadge 重做；select/popover 菜单/toggle 化妆；kissaten 块清理；
      `npm uninstall daisyui`；类名残留全局扫描清零。
- [ ] 验证：build + 键盘操作 select/菜单/开关。

## Step 6：动效 + 音效（design §10/§11）
- [ ] motion.css + 气泡/面板/便签/舞台过渡接线（TransitionGroup）。
- [ ] sfx.ts 三音色 + prefs.sfxOn + ⚙︎ 开关 + 三个触发点接线。
- [ ] 验证：build；reduced-motion 降级路径 review。

## Step 4：收尾
- [ ] pytest 全绿（应零变化）；diff 确认后端零触碰。
- [ ] 移动端窗口宽度目检不破版。
- [ ] ROADMAP/README 状态、journal、commit、archive。
- [ ] **用户真机目检签收**（正式验收步骤）→ 立绘到货后即插替换占位。


---
## 工程线状态（2026-07-04）
Step 1-6 全部完成、build+95测试绿、后端零改动。**剩余 = 用户侧**：① ChatGPT 生成可爱版立绘（提示词包 v2）放入 assets 后我关 placeholder ② 真机目检签收。任务保持 in_progress 挂起，不 archive。运行时 bug 已修 3 个（三点动画/面板切换/便签动画）。人设+音色已在后续对话改成可爱小女孩+晓双。
