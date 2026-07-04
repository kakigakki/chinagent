# 前端重构：手机端 header 独立(burger) + 全组件原子 CSS 化

## Goal

① 手机端 header 从桌面端分离——控件在窄屏不再溢出/错乱。
② 把 `CLAUDE.md` 的「原子 CSS 优先」规则**回溯**到所有既存 `.vue` 组件。
两者都属 M4.4 重设计的收尾打磨，纯前端、后端零改动。

## Requirements

### R1. 手机端 header 独立
- **<lg（手机/窄屏）**：header 只留 标题 + 一个 ☰ burger 按钮；点开是菜单（popover/sheet），
  里面纵向列出所有控件：HSK 档位、我的弱点、生词本、选择场景/退出场景、以及拼音/自动朗读/音效开关、更换老师。
- **≥lg（桌面）**：保持现在的 inline 行为不变（inline 控件 + ⚙ popover）。
- 复用现有 popover API 模式（Esc/点外关闭白送）；burger 菜单里的开关点击不关菜单。
- 不重复造轮子：设置项（三个 toggle + 更换老师）desktop 的 ⚙ popover 和 mobile 的 burger 菜单
  尽量共用一个子组件（如 `SettingsRows.vue`），避免两份漂移。

### R2. 全组件原子 CSS 化（回溯 CLAUDE.md 规则）
- 逐个过 `frontend/src/**/*.vue`（App.vue + 全部 components/）。
- **原子化**：布局(flex/grid/gap)、间距(p/m)、尺寸(w/h/min/max)、圆角、阴影、字体(font-hand 等)、
  简单 token 色（`bg-[var(--paper)]`/`text-[var(--ink)]`/`border-[color:var(--matcha)]`）、简单 transition。
- **保留 scoped CSS**（原子类表达不了或硬塞会变可读性灾难的）：`@keyframes`、`::before/::after`
  伪元素装饰（胶带/格纹/剪影）、`popover`/`:popover-open`/`@starting-style`、
  `repeating-linear-gradient` 等复杂背景、`color-mix()` 派生色、`:focus-within`/`:hover:not(:disabled)`
  等组合/伪类态。
- **铁律：视觉输出保持不变、DOM 结构与交互行为一字不动**。只是把静态样式声明从 `<style>` 搬到 class。

## Constraints

- 后端零改动；每个组件改完 `npm run build` 必须过。
- 值必须**逐一保真**（用任意值语法引用 token，别改数值）。
- 不为了原子化而牺牲可读性——复杂声明留 CSS（见 R2 保留清单）。这是对规则的正确执行，不是偷懒。
- 遵守 M4.4 的既有教训：不套 `<Transition mode=out-in>` 于 TransitionGroup 之上；改动别碰 useChat/useAudio 语义。

## Acceptance Criteria

- [x] 手机窄屏 header = 标题 + ☰；burger 菜单纵向列全部控件（含 SettingsRows）；build 绿。真机目检待签。
- [x] 桌面端 inline 行 + ⚙ popover 保持（SettingsRows 抽出两处共用）。
- [x] 13 组件原子化（App/MessageList/PinyinText/ScriptCard/ScriptPicker/ErrorCardList 本就无 style）；保留清单类 CSS 留下。
- [x] build 全绿；后端零触碰。
- [~] 用户真机目检签收：待用户确认（重点见下方 4 条：ChatInput 行距/格纹/4行、Badge/Button 的 sm 尺寸、手机 burger 菜单）。
