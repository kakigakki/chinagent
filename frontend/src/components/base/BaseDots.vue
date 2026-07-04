<script setup lang="ts">
// 三颗墨点跳动（M4.4 Step 5，Q12）：旧「loading 三点」动画的自绘接班人。
// 使用点：气泡 hidden（等 TTS 的"正在说话"）/ 舞台字幕等待 / BaseButton loading。
// 颜色 = currentColor：放哪儿就跟哪儿的字色，抹茶按钮里自动变纸白。
withDefaults(defineProps<{ size?: 'xs' | 'sm' }>(), { size: 'sm' })
</script>

<template>
  <span
    class="dots inline-flex items-center gap-[4px] align-middle"
    :class="`dots--${size}`"
    aria-hidden="true"
    ><i /><i /><i
  /></span>
</template>

<style scoped>
/* 墨点子元素 + @keyframes 跳动动画留 CSS；wrapper 结构已原子化到模板 class */
.dots i {
  display: block;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
  animation: dot-bounce 1s ease-in-out infinite;
}
.dots--xs i {
  width: 4px;
  height: 4px;
}
/* 三颗错峰：像毛笔点出来的省略号在呼吸 */
.dots i:nth-child(2) {
  animation-delay: 0.15s;
}
.dots i:nth-child(3) {
  animation-delay: 0.3s;
}
@keyframes dot-bounce {
  0%,
  60%,
  100% {
    transform: translateY(0);
    opacity: 0.5;
  }
  30% {
    transform: translateY(-3px);
    opacity: 1;
  }
}
/* 动效敏感用户：静止的三点（仍能表达"在等"，信息不丢） */
@media (prefers-reduced-motion: reduce) {
  .dots i {
    animation: none;
    opacity: 0.7;
  }
}
</style>
