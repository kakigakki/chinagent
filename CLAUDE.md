# chinagent — 项目指令

## 前端样式：原子 CSS 优先（强制）

前端在 `frontend/`（Vue 3 + **Tailwind CSS v4** + design tokens 定义在 `src/styles/tokens.css`）。
写前端样式时**尽可能用 Tailwind 原子类，没有对应原子类才用普通 CSS**：

- **默认写原子类**，包括引用 design tokens 的任意值语法：
  `bg-[var(--paper)]` / `rounded-[var(--radius-card)]` / `text-[var(--ink)]` /
  `border-[color:var(--matcha)]` / `shadow-[var(--shadow-soft)]` 等。
- **只有原子类表达不了时才落到 `<style scoped>` 普通 CSS**。合理场景（举例）：
  `@keyframes` 动画、`::before/::after` 伪元素装饰（胶带/格纹等）、
  `popover` / `:popover-open` / `@starting-style`、`repeating-linear-gradient` 复杂背景、
  `color-mix()` 派生色、`:focus-within` 等组合状态。
- 落普通 CSS 时保持**最小**——能拆成原子类的部分拆出去，别整块 CSS 化。
- 新组件从原子类起手；已有的合理 scoped CSS 不强制回改，但改到它时顺手把能原子化的拆掉。
