# 执行计划
## Step 1（主会话）：R1 手机端 header
- [ ] SettingsRows.vue 抽取；ChatHeader 桌面 inline(hidden lg:flex) + 手机 burger(flex lg:hidden) 两套。
- [ ] burger popover 菜单：HSK/我的弱点/生词本/选择场景·退出 + SettingsRows；动作项点击关菜单。
- [ ] build；窄屏单行不溢出、菜单可用。
## Step 2（可 dispatch）：R2 全组件原子化
- [ ] App.vue + 全部 components/*.vue 逐个原子化（保留清单类的 CSS 留下）。
- [ ] 每改一批 build；值保真、DOM/行为不动。
## Step 3：收尾
- [ ] build 全绿；对照 prd 验收；commit；journal。用户真机目检签收。
