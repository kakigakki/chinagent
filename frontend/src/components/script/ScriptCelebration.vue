<script setup lang="ts">
// 通关庆祝浮层（本任务的 signature 时刻）：全屏强正反馈（Duolingo 式）。
// 全目标达成时由 useChat 置 celebration → App 渲染本组件。彩带雨 + 弹入的蜂蜜星章 +
// 「太棒了，通关！」+ 达成的目标（全部打勾）+ 继续按钮（→ dismiss 退出场景）。
// boldness 全花在这里；任务清单卡保持安静。reduced-motion 降为纯 fade、无彩带。
import { onMounted, ref } from 'vue'
import BaseButton from '@/components/base/BaseButton.vue'
import Confetti from '@/components/effects/Confetti.vue'
import { t } from '@/lib/i18n'

defineProps<{
  title: string
  goals: string[]
}>()

const emit = defineEmits<{ continue: [] }>()

// 「继续」按钮延迟 ~1s 淡入：先让通关这一下砸实（彩带 + 音效 + 星章），再给出口，
// 避免用户瞬间点掉、根本没看到动画。
const showButton = ref(false)
onMounted(() => {
  setTimeout(() => {
    showButton.value = true
  }, 1000)
})
</script>

<template>
  <div class="cel-overlay fixed inset-0 z-50 flex items-center justify-center p-4" role="dialog" aria-modal="true">
    <!-- 彩带雨：密集多波、~3.5s（复用 Confetti，reduced-motion 下自动不渲染） -->
    <Confetti :pieces="18" :waves="3" :duration-ms="3500" />

    <div class="cel-card font-hand relative w-full max-w-[400px] rounded-[var(--radius-card)] bg-[var(--paper)] p-6 text-center text-[var(--ink)] shadow-[var(--shadow-soft)]">
      <!-- 蜂蜜星章：过冲弹入定格 -->
      <div class="cel-badge mx-auto mb-3 flex h-16 w-16 items-center justify-center rounded-full text-3xl">
        ⭐
      </div>
      <h2 class="text-xl font-bold">{{ t('celebration.cleared') }}</h2>
      <p class="mt-1 text-sm text-[var(--ink-soft)]">{{ t('celebration.allDone', { title }) }}</p>

      <!-- 达成的目标（全部打勾）：给用户一个「我做到了这些」的清点 -->
      <ul class="mt-4 flex flex-col gap-1.5 text-left">
        <li v-for="(g, i) in goals" :key="i" class="flex items-center gap-2 text-sm">
          <span class="inline-flex h-[1.15rem] w-[1.15rem] shrink-0 items-center justify-center rounded-[6px] bg-[var(--matcha)] text-[0.7rem] text-[var(--paper-lite)]">
            ✓
          </span>
          <span class="text-[var(--ink-soft)]">{{ g }}</span>
        </li>
      </ul>

      <!-- 继续按钮延迟 ~1s 淡入（先让通关动画砸实，再给出口） -->
      <Transition name="cel-btn">
        <BaseButton
          v-if="showButton"
          variant="primary"
          size="md"
          class="mt-5 w-full"
          @click="emit('continue')"
        >
          {{ t('celebration.continue') }}
        </BaseButton>
      </Transition>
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
/* 继续按钮延迟淡入（上移一点点） */
.cel-btn-enter-active {
  transition:
    opacity 260ms ease,
    transform 260ms ease;
}
.cel-btn-enter-from {
  opacity: 0;
  transform: translateY(6px);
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

/* 动效敏感用户：卡片/遮罩降为纯 fade（彩带在 Confetti 组件内部已自行撤掉）。 */
@media (prefers-reduced-motion: reduce) {
  .cel-overlay,
  .cel-card,
  .cel-badge {
    animation: cel-overlay-in 150ms ease both;
  }
}
</style>
