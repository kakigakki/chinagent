<script setup lang="ts">
// 复用彩带雨：绝对定位的小碎片，分波错峰从顶部落下。庆祝浮层（密集多波）和聊天区
// 已通关轻彩带（稀疏一过）共用一份，只靠 props 调密度/波数/时长。
// 纯装饰：pointer-events:none、不挡交互；prefers-reduced-motion 下整体不渲染。
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    pieces?: number // 碎片总数
    waves?: number // 分几波错峰落
    durationMs?: number // 整场大致持续（末波起落算进去）
  }>(),
  { pieces: 16, waves: 3, durationMs: 3200 },
)

// tokens 四色轮替（抹茶 / 蜂蜜 / 砖红 / 信息蓝）。
const COLORS = ['var(--matcha)', 'var(--honey)', 'var(--brick)', 'var(--info)']
const FALL_MS = 1400 // 单片下落时长（固定），起始延迟错峰铺开在 [0, duration-FALL_MS]

// 确定性生成每片（不用随机，避免不可复现）：均匀铺开横位 + 按波错峰 + 稳定的抖动/旋转。
const confetti = computed(() => {
  const spread = Math.max(props.durationMs - FALL_MS, 0)
  const waveGap = props.waves > 1 ? spread / (props.waves - 1) : 0
  return Array.from({ length: props.pieces }, (_, i) => {
    const wave = i % props.waves
    const delay = Math.round(wave * waveGap + ((i * 53) % 220)) // 波起点 + 稳定抖动
    return {
      left: ((i + 0.5) / props.pieces) * 100, // 横向均匀铺满
      color: COLORS[i % COLORS.length],
      delay,
      rot: ((i * 47) % 80) - 40, // -40°~40° 稳定旋转
    }
  })
})
</script>

<template>
  <div class="confetti-layer pointer-events-none absolute inset-0 overflow-hidden" aria-hidden="true">
    <span
      v-for="(c, i) in confetti"
      :key="i"
      class="confetti-piece absolute top-[-8%] h-3 w-2 rounded-[2px]"
      :style="{ left: c.left + '%', background: c.color, animationDelay: c.delay + 'ms', ['--rot' as string]: c.rot + 'deg' }"
    />
  </div>
</template>

<style scoped>
.confetti-piece {
  animation: confetti-fall 1400ms ease-in forwards;
}
@keyframes confetti-fall {
  from {
    transform: translateY(0) rotate(0deg);
    opacity: 1;
  }
  to {
    transform: translateY(112vh) rotate(var(--rot, 20deg));
    opacity: 0.9;
  }
}
/* 动效敏感用户：彩带整体撤掉（装饰性，无信息损失）。 */
@media (prefers-reduced-motion: reduce) {
  .confetti-layer {
    display: none;
  }
}
</style>
