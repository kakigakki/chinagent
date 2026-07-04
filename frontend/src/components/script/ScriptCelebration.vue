<script setup lang="ts">
// 通关庆祝浮层（本任务的 signature 时刻）：全屏强正反馈（Duolingo 式）。
// 全目标达成时由 useChat 置 celebration → App 渲染本组件。彩带雨 + 弹入的蜂蜜星章 +
// 「太棒了，通关！」+ 达成的目标（全部打勾）+ 继续按钮（→ dismiss 退出场景）。
// boldness 全花在这里；任务清单卡保持安静。reduced-motion 降为纯 fade、无彩带。
import BaseButton from '@/components/base/BaseButton.vue'

defineProps<{
  title: string
  goals: string[]
}>()

const emit = defineEmits<{ continue: [] }>()

// 彩带碎片（静态配置，避免随机不可复现）：左位置% / 落下延迟 / 颜色 token / 旋转。
// 四色取自 tokens 的点缀色（抹茶 / 砖红 / 蜂蜜 / 信息蓝），落满整幅宽度。
const CONFETTI = [
  { left: 6, delay: 0, color: 'var(--matcha)', rot: -18 },
  { left: 14, delay: 260, color: 'var(--honey)', rot: 22 },
  { left: 22, delay: 120, color: 'var(--brick)', rot: -8 },
  { left: 31, delay: 420, color: 'var(--info)', rot: 40 },
  { left: 39, delay: 60, color: 'var(--honey)', rot: -30 },
  { left: 47, delay: 320, color: 'var(--matcha)', rot: 12 },
  { left: 55, delay: 180, color: 'var(--brick)', rot: -24 },
  { left: 63, delay: 500, color: 'var(--info)', rot: 33 },
  { left: 71, delay: 90, color: 'var(--honey)', rot: -14 },
  { left: 79, delay: 380, color: 'var(--matcha)', rot: 26 },
  { left: 87, delay: 220, color: 'var(--brick)', rot: -36 },
  { left: 94, delay: 460, color: 'var(--info)', rot: 16 },
]
</script>

<template>
  <div class="cel-overlay fixed inset-0 z-50 flex items-center justify-center p-4" role="dialog" aria-modal="true">
    <!-- 彩带雨：绝对定位的小碎片，各自延迟落下（纯装饰，reduced-motion 下整体隐藏） -->
    <div class="cel-confetti pointer-events-none absolute inset-0 overflow-hidden" aria-hidden="true">
      <span
        v-for="(c, i) in CONFETTI"
        :key="i"
        class="cel-piece absolute top-[-8%] h-3 w-2 rounded-[2px]"
        :style="{ left: c.left + '%', background: c.color, animationDelay: c.delay + 'ms', ['--rot' as string]: c.rot + 'deg' }"
      />
    </div>

    <div class="cel-card font-hand relative w-full max-w-[400px] rounded-[var(--radius-card)] bg-[var(--paper)] p-6 text-center text-[var(--ink)] shadow-[var(--shadow-soft)]">
      <!-- 蜂蜜星章：过冲弹入定格 -->
      <div class="cel-badge mx-auto mb-3 flex h-16 w-16 items-center justify-center rounded-full text-3xl">
        ⭐
      </div>
      <h2 class="text-xl font-bold">太棒了，通关！🎉</h2>
      <p class="mt-1 text-sm text-[var(--ink-soft)]">「{{ title }}」全部目标达成</p>

      <!-- 达成的目标（全部打勾）：给用户一个「我做到了这些」的清点 -->
      <ul class="mt-4 flex flex-col gap-1.5 text-left">
        <li v-for="(g, i) in goals" :key="i" class="flex items-center gap-2 text-sm">
          <span class="inline-flex h-[1.15rem] w-[1.15rem] shrink-0 items-center justify-center rounded-[6px] bg-[var(--matcha)] text-[0.7rem] text-[var(--paper-lite)]">
            ✓
          </span>
          <span class="text-[var(--ink-soft)]">{{ g }}</span>
        </li>
      </ul>

      <BaseButton variant="primary" size="md" class="mt-5 w-full" @click="emit('continue')">
        继续
      </BaseButton>
    </div>
  </div>
</template>

<style scoped>
/* 遮罩底：半透明墨色 + 淡入（派生色 color-mix，无干净原子等价）。 */
.cel-overlay {
  background: color-mix(in srgb, var(--ink) 45%, transparent);
  animation: cel-overlay-in var(--dur-gentle, 220ms) ease both;
}
/* 卡片：手绘描边 + 过冲弹入（比一般浮层更"啪"一下，强化通关的仪式感）。 */
.cel-card {
  border: var(--border-sketch);
  animation: cel-card-in 360ms var(--ease-pop, ease-out) both;
}
/* 蜂蜜星章：淡蜂蜜底，稍慢一点弹入（在卡片之后登场，形成层次）。 */
.cel-badge {
  background: color-mix(in srgb, var(--honey) 22%, var(--paper-lite));
  animation: cel-badge-in 420ms var(--ease-pop, ease-out) 120ms both;
}
/* 彩带碎片：从顶部落到底部并旋转，落速略有差异靠各自 animationDelay。 */
.cel-piece {
  animation: cel-fall 1400ms ease-in forwards;
}

@keyframes cel-overlay-in {
  from {
    opacity: 0;
  }
}
@keyframes cel-card-in {
  from {
    opacity: 0;
    transform: translateY(16px) scale(0.94);
  }
}
@keyframes cel-badge-in {
  from {
    opacity: 0;
    transform: scale(0.2) rotate(-30deg);
  }
}
@keyframes cel-fall {
  from {
    transform: translateY(0) rotate(0deg);
    opacity: 1;
  }
  to {
    transform: translateY(108vh) rotate(var(--rot, 20deg));
    opacity: 0.9;
  }
}

/* 动效敏感用户：彩带全撤，卡片/遮罩降为纯 fade。 */
@media (prefers-reduced-motion: reduce) {
  .cel-confetti {
    display: none;
  }
  .cel-overlay,
  .cel-card,
  .cel-badge {
    animation: cel-overlay-in 150ms ease both;
  }
}
</style>
