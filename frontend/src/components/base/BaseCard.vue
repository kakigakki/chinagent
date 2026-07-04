<script setup lang="ts">
// 基础卡片：薄封装 daisyUI 的 .card。clickable 时加 hover/指针样式，
// 点击事件靠原生 click 透传（根元素是 div）。
// M4.4 Step 3：外壳走 tokens——纸白底 + 手绘描边 + 绘本圆角 + 软影（结构与行为不动）。
// hover 底色改在 scoped CSS 里做（Tailwind 工具类会被 scoped 的 background 声明压住）。
defineProps<{ clickable?: boolean }>()
</script>

<template>
  <div
    class="paper-card card p-3"
    :class="clickable ? 'paper-card--clickable cursor-pointer transition-colors' : ''"
  >
    <slot />
  </div>
</template>

<style scoped>
.paper-card {
  background: var(--paper);
  border: var(--border-sketch);
  border-radius: var(--radius-card);
  box-shadow: var(--shadow-soft);
}
/* hover：往深一度的纸靠一点（原 hover:bg-base-300 的 tokens 版） */
.paper-card--clickable:hover {
  background: color-mix(in srgb, var(--paper-deep) 70%, var(--paper));
}
</style>
