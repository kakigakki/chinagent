<script setup lang="ts">
// 纸感下拉（M4.4 打磨）：原生 <select> 的弹出菜单是 OS 渲染的、没法配咖啡馆纸感，
// 所以自绘——触发器是张纸片小签，菜单是浮起的「手写菜单卡」（原生 popover API：
// Esc 关 / 点外关 / top-layer 都白送，只手写定位 + 选项行）。
// 泛型化：value 用 number|null（HSK 档位），label 展示——将来别处要下拉也能复用。
import { computed, ref } from 'vue'

interface Option {
  value: number | null
  label: string
}
const props = defineProps<{
  modelValue: number | null
  options: Option[]
  disabled?: boolean
  ariaLabel?: string
}>()
const emit = defineEmits<{ 'update:modelValue': [value: number | null] }>()

// 每个实例一个唯一 popover id（页面上可能有多个 BaseSelect）。
let seq = 0
const popId = `sel-pop-${(seq = (Math.random() * 1e6) | 0)}`

const current = computed(
  () => props.options.find((o) => o.value === props.modelValue) ?? props.options[0],
)

const trigger = ref<HTMLButtonElement | null>(null)
const popEl = ref<HTMLElement | null>(null)

// 打开时把菜单摆到触发器正下方、左缘对齐（CSS anchor 尚未普及，手动定位最稳）。
function onToggle(event: Event) {
  if ((event as { newState?: string }).newState !== 'open') return
  const t = trigger.value
  const pop = popEl.value
  if (!t || !pop) return
  const rect = t.getBoundingClientRect()
  pop.style.top = `${rect.bottom + 6}px`
  const left = Math.min(rect.left, window.innerWidth - pop.offsetWidth - 8)
  pop.style.left = `${Math.max(8, left)}px`
}

function pick(value: number | null) {
  emit('update:modelValue', value)
  popEl.value?.hidePopover()
}
</script>

<template>
  <button
    ref="trigger"
    type="button"
    class="sel-trigger"
    :popovertarget="popId"
    :disabled="disabled"
    :aria-label="ariaLabel"
  >
    <span class="sel-label">{{ current?.label }}</span>
    <svg viewBox="0 0 10 6" class="sel-caret" aria-hidden="true">
      <path
        d="M1 1l4 4 4-4"
        fill="none"
        stroke="currentColor"
        stroke-width="1.5"
        stroke-linecap="round"
        stroke-linejoin="round"
      />
    </svg>
  </button>

  <div :id="popId" ref="popEl" popover class="sel-menu" @toggle="onToggle">
    <button
      v-for="o in options"
      :key="String(o.value)"
      type="button"
      class="sel-option"
      :class="{ 'sel-option--active': o.value === modelValue }"
      @click="pick(o.value)"
    >
      <span class="sel-check">{{ o.value === modelValue ? '✓' : '' }}</span>
      {{ o.label }}
    </button>
  </div>
</template>

<style scoped>
/* 触发器：纸片小签 + 手写体 + 手绘描边 + 墨色小箭头 */
.sel-trigger {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  background: var(--paper);
  border: var(--border-sketch);
  border-radius: var(--radius-btn);
  box-shadow: var(--shadow-soft);
  color: var(--ink);
  font-family: var(--font-hand);
  font-size: 0.85rem;
  line-height: 1.4;
  padding: 0.3rem 0.6rem;
  cursor: pointer;
  transition:
    background var(--dur-quick, 150ms) ease,
    transform 100ms ease;
}
.sel-trigger:hover:not(:disabled) {
  background: var(--paper-deep);
}
.sel-trigger:active:not(:disabled) {
  transform: scale(0.97);
}
.sel-trigger:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.sel-trigger:focus-visible {
  outline: 2px solid color-mix(in srgb, var(--matcha) 60%, transparent);
  outline-offset: 2px;
}
.sel-caret {
  width: 0.6rem;
  height: 0.4rem;
  opacity: 0.6;
}

/* 菜单：浮起的手写菜单卡（fixed + inset 复位，位置由 onToggle 摆） */
.sel-menu {
  position: fixed;
  inset: auto;
  margin: 0;
  min-width: 8rem;
  padding: 0.3rem;
  background: var(--paper);
  border: var(--border-sketch);
  border-radius: var(--radius-card);
  box-shadow: 0 6px 24px rgba(63, 58, 51, 0.18);
}
/* 打开时轻轻浮起（@starting-style 是渐进增强，不支持也直接显示） */
.sel-menu:popover-open {
  opacity: 1;
  transform: translateY(0);
  transition:
    opacity var(--dur-gentle, 220ms) ease,
    transform var(--dur-gentle, 220ms) ease;
}
@starting-style {
  .sel-menu:popover-open {
    opacity: 0;
    transform: translateY(-6px);
  }
}

/* 选项行：手写体，hover 一层淡抹茶，当前项抹茶字 + 勾 */
.sel-option {
  display: flex;
  align-items: center;
  gap: 0.3rem;
  width: 100%;
  text-align: left;
  border: none;
  background: transparent;
  color: var(--ink);
  font-family: var(--font-hand);
  font-size: 0.9rem;
  padding: 0.35rem 0.5rem;
  border-radius: 8px;
  cursor: pointer;
}
.sel-option:hover {
  background: color-mix(in srgb, var(--matcha) 12%, transparent);
}
.sel-option--active {
  color: var(--matcha);
  font-weight: 600;
}
.sel-check {
  width: 0.9rem;
  text-align: center;
  font-size: 0.8rem;
}

@media (prefers-reduced-motion: reduce) {
  .sel-trigger,
  .sel-menu:popover-open {
    transition: none;
  }
  .sel-trigger:active:not(:disabled) {
    transform: none;
  }
}
</style>
