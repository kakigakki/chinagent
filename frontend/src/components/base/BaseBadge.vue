<script lang="ts">
// 纸标签的色调枚举（M4.4 Step 5）：constants/errorTypes.ts 的映射表也用这个类型。
// tokens 色经 color-mix 调成粉彩底；ghost = 素纸无色调。
export type BadgeTone = 'ghost' | 'matcha' | 'brick' | 'honey' | 'info' | 'ok' | 'warn'
</script>

<script setup lang="ts">
// 纸标签（Q12 组件自绘）：daisyUI .badge 退役——小圆角 + 描边 + 可选 tone 粉彩底。
withDefaults(defineProps<{ tone?: BadgeTone; size?: 'sm' | 'md' }>(), {
  tone: 'ghost',
  size: 'sm',
})
</script>

<template>
  <span class="pbadge" :class="[`tone-${tone}`, `is-${size}`]"><slot /></span>
</template>

<style scoped>
/* 素纸标签：底/字/描边全走 tokens */
.pbadge {
  display: inline-flex;
  align-items: center;
  gap: 0.25em;
  padding: 0.1em 0.55em;
  border-radius: 8px;
  border: 1px solid color-mix(in srgb, var(--ink) 16%, transparent);
  background: var(--paper);
  color: var(--ink);
  font-size: 0.8rem;
  line-height: 1.5;
  white-space: nowrap;
}
.is-sm {
  font-size: 0.72rem;
}

/* 色调：--tone 一个变量进来，底色(18% 掺纸)/描边(45% 透明)/字色(70% 掺墨)三处派生 */
.tone-matcha {
  --tone: var(--matcha);
}
.tone-brick {
  --tone: var(--brick);
}
.tone-honey {
  --tone: var(--honey);
}
.tone-info {
  --tone: var(--info);
}
.tone-ok {
  --tone: var(--ok);
}
.tone-warn {
  --tone: var(--warn);
}
.tone-matcha,
.tone-brick,
.tone-honey,
.tone-info,
.tone-ok,
.tone-warn {
  background: color-mix(in srgb, var(--tone) 18%, var(--paper));
  border-color: color-mix(in srgb, var(--tone) 45%, transparent);
  color: color-mix(in srgb, var(--tone) 70%, var(--ink));
}
</style>
