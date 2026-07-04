# 技术设计

## R1 手机端 header（design-sensitive，主会话自己做）
- 抽 `components/chat/SettingsRows.vue`：把 ⚙ popover 里的三个 toggle（拼音/自动朗读/音效）+ 更换老师
  搬进去，props 接 prefs 状态与 setter（或直接 import prefs——它是模块级单例，可直接用）。
  desktop ⚙ popover 和 mobile burger 菜单都渲染它，一份逻辑两处用。
- ChatHeader 模板分两套：
  - 桌面 inline 组：`class="hidden lg:flex ..."`（现有 HSK BaseSelect + ⚙按钮 + 我的弱点/生词本/选择场景）。
  - 手机 burger：`class="flex lg:hidden"`——一个 ☰ 按钮 `popovertarget="mobile-menu"`；
    `#mobile-menu` popover 里纵向列：HSK（BaseSelect 或档位行）、我的弱点、生词本、选择场景/退出、
    分隔线、SettingsRows。定位复用 onPopToggle 的 getBoundingClientRect 手法（贴右上）。
  - 菜单项点击后要关菜单：普通 emit 前调 `menuEl.hidePopover()`；但 SettingsRows 里的 toggle 不关
    （popover light-dismiss 只认面板外点击，面板内点 toggle 本就不关——和现有 ⚙ 一致）。
- burger 菜单项里的动作按钮点了要关菜单 + emit（否则菜单挡着看不到面板）。

## R2 原子化（可并行，dispatch 子 agent）
- 逐组件：把 `<style scoped>` 里的**静态、可原子化**声明搬到模板 class；保留清单见 prd R2。
- token 任意值写法：`bg-[var(--paper)]` `text-[var(--ink)]` `rounded-[var(--radius-card)]`
  `shadow-[var(--shadow-soft)]` `border-[color:var(--matcha)]`；`--font-hand` → 已有 `.font-hand`
  工具类（保留）或 `font-[family-name:var(--font-hand)]`——沿用现有 `.font-hand`。
- 值保真；build 过；DOM/行为不动。复杂声明整块留 CSS，不硬翻。
