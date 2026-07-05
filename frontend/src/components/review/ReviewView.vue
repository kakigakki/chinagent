<script setup lang="ts">
// 翻卡复习视图（M4.7二期B / 卡牌重构）——内容列面板（不再是浮层）。
// 三阶段：intro 选量 / quiz 翻卡（CardStack 拟物牌叠 + 盖章）/ done 集章庆祝。
// 作答走**底部共享输入框**（App 按模式路由到 useReview.submit）；本视图只显示卡片 + 推进。
import { computed } from 'vue'
import BaseButton from '@/components/base/BaseButton.vue'
import Confetti from '@/components/effects/Confetti.vue'
import CardStack from '@/components/cards/CardStack.vue'
import { useReview } from '@/composables/useReview'
import { card } from '@/lib/sfx'
import { t } from '@/lib/i18n'
import type { ReviewSize } from '@/types'

const { stage, loading, error, index, lastResult, lastAnswer, summary, correctCount, current, answered, total, start, next, close } =
  useReview()

const SIZES: { id: ReviewSize; label: string; hint: string }[] = [
  { id: 'small', label: t('review.sizeSmall'), hint: '5' },
  { id: 'medium', label: t('review.sizeMedium'), hint: '10' },
  { id: 'large', label: t('review.sizeLarge'), hint: t('review.sizeAll') },
]

const dueTotal = computed(() => summary.value?.total ?? 0)
// 身后牌叠：min(剩余, 6) − 1（剩余 = 总数 − 当前下标）。绝不超真实剩余。
const stackDepth = computed(() => Math.min(total.value - index.value, 6) - 1)
const revealText = computed(() => {
  const c = current.value
  if (!c) return ''
  return c.kind === 'error' ? c.correction || '' : c.word || ''
})

// 推进：非末张先播换卡「刷」音，再 next()（末张 next 内部会播通关 fanfare）。
function onNext() {
  if (index.value + 1 < total.value) card()
  next()
}
</script>

<template>
  <section class="rv-panel paper-panel flex-1 overflow-y-auto p-4">
    <div class="mb-3 flex items-center gap-2">
      <span class="font-hand flex-1 text-base font-semibold">{{ t('review.title') }}</span>
      <button class="cursor-pointer border-0 bg-transparent text-lg leading-none text-[var(--ink-soft)] hover:text-[var(--ink)]" :title="t('common.close')" @click="close">×</button>
    </div>

    <!-- ① intro：选复习量 -->
    <template v-if="stage === 'intro'">
      <p v-if="loading" class="py-6 text-center text-[var(--ink-soft)]">{{ t('review.thinking') }}</p>
      <template v-else-if="dueTotal === 0">
        <p class="py-6 text-center text-[var(--ink-soft)]">{{ t('review.empty') }}</p>
        <BaseButton variant="primary" size="sm" class="w-full" @click="close">{{ t('common.close') }}</BaseButton>
      </template>
      <template v-else>
        <p class="font-hand mb-3 text-sm text-[var(--ink-soft)]">{{ t('review.dueCount', { n: dueTotal }) }}</p>
        <div class="flex flex-col gap-2">
          <BaseButton v-for="s in SIZES" :key="s.id" variant="outline" size="md" class="w-full justify-between" @click="start(s.id)">
            <span>{{ s.label }}</span><span class="text-[0.8rem] opacity-70">{{ s.hint }}</span>
          </BaseButton>
        </div>
        <p v-if="error" class="mt-2 text-[0.8rem] text-[var(--warn)]">{{ error }}</p>
      </template>
    </template>

    <!-- ② quiz：翻卡（作答走底部共享输入） -->
    <template v-else-if="stage === 'quiz' && current">
      <div class="font-hand mb-2 flex items-center justify-between text-[0.75rem] text-[var(--ink-soft)]">
        <span>{{ t('review.progress', { done: index + 1, total }) }}</span>
        <span class="rv-kind rounded-full px-2 py-[0.05rem]">{{ current.kind === 'error' ? t('review.kindError') : t('review.kindVocab') }}</span>
      </div>

      <CardStack :question="current.question" :stack-depth="stackDepth" :card-key="index" class="font-hand">
        <p class="pr-6">{{ current.question }}</p>
        <!-- 判分后：你的答案回显 + 正确说法（错）+ 反馈；盖章（对） -->
        <div v-if="answered" class="mt-3 border-t border-dashed border-[color:color-mix(in_srgb,var(--ink)_20%,transparent)] pt-2">
          <p v-if="lastAnswer" class="text-[0.85rem] text-[var(--ink-soft)]">{{ t('common.youSaid') }}{{ lastAnswer }}</p>
          <p v-if="!lastResult?.correct" class="mt-1 text-[0.85rem]">
            <span class="text-[var(--ink-soft)]">{{ t('review.correctAnswer') }}：</span>
            <b class="text-[var(--matcha)]">{{ revealText }}</b>
            <span v-if="current.kind === 'vocab' && current.meaning_ja" class="text-[var(--ink-soft)]">（{{ current.meaning_ja }}）</span>
          </p>
          <p class="mt-1 text-[0.82rem] text-[var(--ink-soft)]">{{ lastResult?.feedback }}</p>
        </div>
        <div v-if="answered && lastResult?.correct" class="rv-stamp" aria-hidden="true">✓</div>
      </CardStack>

      <p v-if="error" class="mt-2 text-[0.8rem] text-[var(--warn)]">{{ error }}</p>
      <!-- 答完才出「下一张」；没答时作答走底部输入框 -->
      <div v-if="answered" class="mt-3 flex justify-end">
        <BaseButton variant="primary" size="sm" @click="onNext">{{ t('review.next') }}</BaseButton>
      </div>
    </template>

    <!-- ③ done：集章庆祝 -->
    <template v-else-if="stage === 'done'">
      <div class="relative py-6 text-center">
        <Confetti :pieces="14" :waves="2" :duration-ms="2600" />
        <div class="text-4xl">🎉</div>
        <h2 class="font-hand mt-2 text-xl font-bold">{{ t('review.finishTitle') }}</h2>
        <p class="mt-1 text-sm text-[var(--ink-soft)]">{{ t('review.finishSummary', { n: correctCount }) }}</p>
        <BaseButton variant="primary" size="md" class="mt-4 w-full" @click="close">{{ t('common.close') }}</BaseButton>
      </div>
    </template>
  </section>
</template>

<style scoped>
.rv-kind {
  background: color-mix(in srgb, var(--matcha) 14%, transparent);
  color: var(--matcha);
}
/* 红印章：过冲弹入 + 微歪，盖到卡上（相对 CardStack 顶卡定位）。 */
.rv-stamp {
  position: absolute;
  top: 0.4rem;
  right: 0.6rem;
  width: 2.4rem;
  height: 2.4rem;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 1.4rem;
  font-weight: 700;
  color: var(--brick);
  border: 2.5px solid var(--brick);
  border-radius: 50%;
  opacity: 0.85;
  transform: rotate(-12deg);
  animation: rv-stamp-in 260ms var(--ease-pop, ease-out) both;
}
@keyframes rv-stamp-in {
  from {
    opacity: 0;
    transform: rotate(-12deg) scale(2.4);
  }
}
@media (prefers-reduced-motion: reduce) {
  .rv-stamp {
    animation: none;
  }
}
</style>
