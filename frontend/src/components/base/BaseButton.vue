<script setup lang="ts">
// 手绘按钮（M4.4 Step 5，Q12 组件自绘）：daisyUI .btn 退役，原生 <button> + tokens 全自绘。
// - variant：primary=抹茶实底 / outline=纸底+抹茶描边（醒目）/ neutral=纸底手绘描边 / ghost=无底无边
// - :active squish（scale .96，100ms）——"纸被按下去"的手感（Q13 高频动效，克制）
// - loading 态用 BaseDots 三墨点；点击事件仍靠原生 click 透传（根元素就是 <button>）。
import BaseDots from './BaseDots.vue'

withDefaults(
  defineProps<{
    variant?: 'primary' | 'outline' | 'ghost' | 'neutral'
    size?: 'xs' | 'sm' | 'md'
    loading?: boolean
    disabled?: boolean
  }>(),
  { variant: 'neutral', size: 'md', loading: false, disabled: false },
)
</script>

<template>
  <button class="hbtn" :class="[`is-${variant}`, `is-${size}`]" :disabled="disabled || loading">
    <BaseDots v-if="loading" />
    <slot v-else />
  </button>
</template>

<style scoped>
/* 公共形：手写体 + 按钮圆角 + 手绘描边 + 软影（贴纸感） */
.hbtn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.4rem;
  font-family: var(--font-hand);
  font-size: 0.95rem;
  line-height: 1.2;
  padding: 0.45rem 1rem;
  border-radius: var(--radius-btn);
  border: var(--border-sketch);
  background: var(--paper);
  color: var(--ink);
  box-shadow: var(--shadow-soft);
  cursor: pointer;
  white-space: nowrap;
  transition:
    transform 100ms ease,
    background var(--dur-quick, 150ms) ease,
    opacity var(--dur-quick, 150ms) ease;
}
/* squish：按下去缩一口气（Q13 高频，100ms 立刻回弹） */
.hbtn:active:not(:disabled) {
  transform: scale(0.96);
}
.hbtn:hover:not(:disabled) {
  background: var(--paper-deep);
}
.hbtn:focus-visible {
  outline: 2px solid color-mix(in srgb, var(--matcha) 60%, transparent);
  outline-offset: 2px;
}
.hbtn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
  box-shadow: none;
}

/* primary：抹茶实底白字 */
.is-primary {
  background: var(--matcha);
  border-color: transparent;
  color: var(--paper-lite);
}
.is-primary:hover:not(:disabled) {
  background: color-mix(in srgb, var(--matcha) 88%, var(--ink));
}

/* outline：纸底 + 抹茶描边字（比 neutral 醒目一档） */
.is-outline {
  border-color: color-mix(in srgb, var(--matcha) 55%, transparent);
  color: var(--matcha);
}

/* ghost：无底无边无影，hover 时一层淡墨 */
.is-ghost {
  background: transparent;
  border-color: transparent;
  box-shadow: none;
}
.is-ghost:hover:not(:disabled) {
  background: color-mix(in srgb, var(--ink) 7%, transparent);
}

/* 尺寸 */
.is-sm {
  font-size: 0.85rem;
  padding: 0.3rem 0.75rem;
}
.is-xs {
  font-size: 0.75rem;
  padding: 0.15rem 0.55rem;
}

/* 动效敏感用户：squish 也免了 */
@media (prefers-reduced-motion: reduce) {
  .hbtn {
    transition: none;
  }
  .hbtn:active:not(:disabled) {
    transform: none;
  }
}
</style>
