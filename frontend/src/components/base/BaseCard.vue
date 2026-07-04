<script setup lang="ts">
// 基础卡片（M4.4 Step 5 起全自绘，daisyUI .card 退役）：clickable 时加 hover/指针样式，
// 点击事件靠原生 click 透传（根元素是 div）。
// 外壳走 tokens——纸白底 + 手绘描边 + 绘本圆角 + 软影。
defineProps<{ clickable?: boolean }>()
</script>

<template>
  <div
    class="paper-card rounded-[var(--radius-card)] bg-[var(--paper)] p-3 shadow-[var(--shadow-soft)]"
    :class="clickable ? 'paper-card--clickable cursor-pointer transition-colors' : ''"
  >
    <slot />
  </div>
</template>

<style scoped>
/* 手绘描边（--border-sketch 整条 shorthand，无干净原子等价）留 CSS；
   底色/圆角/软影已原子化到模板 class。 */
.paper-card {
  border: var(--border-sketch);
}
/* hover：往深一度的纸靠一点（原 hover:bg-base-300 的 tokens 版） */
.paper-card--clickable:hover {
  background: color-mix(in srgb, var(--paper-deep) 70%, var(--paper));
}
</style>
