<script setup lang="ts">
// 基础卡片：薄封装 daisyUI 的 .card。clickable 时加 hover/指针样式，
// 点击事件靠原生 click 透传（根元素是 div）。
defineProps<{ clickable?: boolean }>()
</script>

<template>
  <div
    class="card bg-base-100 p-3"
    :class="clickable ? 'hover:bg-base-300 cursor-pointer transition-colors' : ''"
  >
    <slot />
  </div>
</template>
