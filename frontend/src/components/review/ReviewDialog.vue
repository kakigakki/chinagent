<script setup lang="ts">
// 翻卡复习浮层（M4.7 二期 B）——「小梅的错题本 · 翻卡 + 盖章」。
// 独立全屏浮层，三阶段：intro 选复习量 / quiz 逐张翻手写便签卡答题(对→盖红章+飞卡、错→给正确说法) /
// done 集章庆祝。全程只在 useReview 单例状态里流转，不进对话历史。
import { computed, ref, watch } from 'vue'
import BaseButton from '@/components/base/BaseButton.vue'
import BaseDots from '@/components/base/BaseDots.vue'
import Confetti from '@/components/effects/Confetti.vue'
import { activeCharacter } from '@/characters'
import { useReview } from '@/composables/useReview'
import { t } from '@/lib/i18n'
import type { ReviewSize } from '@/types'

const {
  active,
  stage,
  loading,
  running,
  error,
  index,
  lastResult,
  summary,
  correctCount,
  current,
  answered,
  total,
  start,
  submit,
  next,
  close,
} = useReview()

// 本地作答（每张卡清空）。
const answer = ref('')
watch(current, () => {
  answer.value = ''
})

// 复习量选项（张数在按钮上标出；大 = 全部到期）。
const SIZES: { id: ReviewSize; label: string; hint: string }[] = [
  { id: 'small', label: t('review.sizeSmall'), hint: '5' },
  { id: 'medium', label: t('review.sizeMedium'), hint: '10' },
  { id: 'large', label: t('review.sizeLarge'), hint: t('review.sizeAll') },
]

function onSubmit() {
  submit(answer.value)
}
function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    onSubmit()
  }
}

const dueTotal = computed(() => summary.value?.total ?? 0)
// 揭示的"正确说法"：错误卡用 correction、生词卡用 word（+ 释义）。
const revealText = computed(() => {
  const c = current.value
  if (!c) return ''
  return c.kind === 'error' ? c.correction || '' : c.word || ''
})
</script>

<template>
  <div
    v-if="active"
    class="rv-overlay fixed inset-0 z-50 flex items-center justify-center p-4"
    role="dialog"
    aria-modal="true"
  >
    <div class="rv-card font-hand relative w-full max-w-[440px] rounded-[var(--radius-card)] bg-[var(--paper)] p-5 text-[var(--ink)] shadow-[var(--shadow-soft)]">
      <!-- 头：小梅 + 标题 + 关闭 -->
      <div class="mb-3 flex items-center gap-2">
        <img
          v-if="!activeCharacter.placeholder"
          :src="activeCharacter.images.idle"
          :alt="activeCharacter.name"
          class="h-9 w-9 rounded-full object-cover object-top"
          style="border: 1.5px solid var(--matcha)"
        />
        <span class="flex-1 text-[0.95rem] font-semibold">{{ t('review.title') }}</span>
        <button class="rv-x cursor-pointer border-0 bg-transparent text-lg leading-none text-[var(--ink-soft)]" :title="t('common.close')" @click="close">×</button>
      </div>

      <!-- ① intro：选复习量 -->
      <template v-if="stage === 'intro'">
        <template v-if="loading">
          <div class="flex items-center gap-2 py-6 text-[var(--ink-soft)]">
            <BaseDots /> <span class="text-[0.85rem]">{{ t('review.thinking') }}</span>
          </div>
        </template>
        <template v-else-if="dueTotal === 0">
          <p class="py-6 text-center text-[var(--ink-soft)]">{{ t('review.empty') }}</p>
          <BaseButton variant="primary" size="sm" class="w-full" @click="close">{{ t('common.close') }}</BaseButton>
        </template>
        <template v-else>
          <p class="mb-3 text-sm text-[var(--ink-soft)]">{{ t('review.dueCount', { n: dueTotal }) }}</p>
          <div class="flex flex-col gap-2">
            <BaseButton
              v-for="s in SIZES"
              :key="s.id"
              variant="outline"
              size="md"
              class="w-full justify-between"
              @click="start(s.id)"
            >
              <span>{{ s.label }}</span>
              <span class="text-[0.8rem] opacity-70">{{ s.hint }}</span>
            </BaseButton>
          </div>
          <p v-if="error" class="mt-2 text-[0.8rem] text-[var(--warn)]">{{ error }}</p>
        </template>
      </template>

      <!-- ② quiz：翻卡答题 -->
      <template v-else-if="stage === 'quiz' && current">
        <!-- 进度 + 牌堆 -->
        <div class="mb-2 flex items-center justify-between text-[0.75rem] text-[var(--ink-soft)]">
          <span>{{ t('review.progress', { done: index + 1, total }) }}</span>
          <span class="rv-kind rounded-full px-2 py-[0.05rem]">
            {{ current.kind === 'error' ? t('review.kindError') : t('review.kindVocab') }}
          </span>
        </div>

        <!-- 便签卡（背后垫 1~2 张卡沿造"一叠"感） -->
        <div class="rv-deck relative">
          <div class="rv-stack rv-stack--2" aria-hidden="true"></div>
          <div class="rv-stack rv-stack--1" aria-hidden="true"></div>
          <div :key="index" class="rv-note relative rounded-[var(--radius-bubble)] px-4 py-4 leading-[1.7]">
            <!-- 题面 -->
            <p>{{ current.question }}</p>

            <!-- 判分后：盖章（对）/ 正确说法（错）+ 反馈 -->
            <div v-if="answered" class="mt-3 border-t border-dashed border-[color:color-mix(in_srgb,var(--ink)_20%,transparent)] pt-2">
              <p v-if="!lastResult?.correct" class="text-[0.85rem]">
                <span class="text-[var(--ink-soft)]">{{ t('review.correctAnswer') }}：</span>
                <b class="text-[var(--matcha)]">{{ revealText }}</b>
                <span v-if="current.kind === 'vocab' && current.meaning_ja" class="text-[var(--ink-soft)]">（{{ current.meaning_ja }}）</span>
              </p>
              <p class="mt-1 text-[0.82rem] text-[var(--ink-soft)]">{{ lastResult?.feedback }}</p>
            </div>

            <!-- 红印章：答对时盖上 -->
            <div v-if="answered && lastResult?.correct" class="rv-stamp" aria-hidden="true">✓</div>
          </div>
        </div>

        <!-- 作答 or 下一张 -->
        <template v-if="!answered">
          <textarea
            v-model="answer"
            :disabled="running"
            rows="2"
            :placeholder="t('review.answerPlaceholder')"
            class="rv-input mt-3 w-full resize-none rounded-[var(--radius-btn)] px-3 py-2 text-[0.9rem] leading-[1.6] text-[var(--ink)] outline-none disabled:opacity-60"
            @keydown="onKeydown"
          ></textarea>
          <p v-if="error" class="mt-1 text-[0.8rem] text-[var(--warn)]">{{ error }}</p>
          <div class="mt-2 flex items-center justify-between">
            <BaseButton variant="ghost" size="sm" @click="close">{{ t('common.close') }}</BaseButton>
            <BaseButton variant="primary" size="sm" :loading="running" :disabled="!answer.trim()" @click="onSubmit">
              {{ t('review.submit') }}
            </BaseButton>
          </div>
        </template>
        <template v-else>
          <div class="mt-3 flex justify-end">
            <BaseButton variant="primary" size="sm" @click="next">{{ t('review.next') }}</BaseButton>
          </div>
        </template>
      </template>

      <!-- ③ done：集章庆祝 -->
      <template v-else-if="stage === 'done'">
        <Confetti :pieces="14" :waves="2" :duration-ms="2600" />
        <div class="relative py-4 text-center">
          <div class="text-4xl">🎉</div>
          <h2 class="mt-2 text-xl font-bold">{{ t('review.finishTitle') }}</h2>
          <p class="mt-1 text-sm text-[var(--ink-soft)]">{{ t('review.finishSummary', { n: correctCount }) }}</p>
          <BaseButton variant="primary" size="md" class="mt-4 w-full" @click="close">{{ t('common.close') }}</BaseButton>
        </div>
      </template>
    </div>
  </div>
</template>

<style scoped>
/* 遮罩 + 卡片：同其它浮层的纸感语汇。 */
.rv-overlay {
  background: color-mix(in srgb, var(--ink) 42%, transparent);
  animation: rv-fade var(--dur-gentle, 220ms) ease both;
}
.rv-card {
  border: var(--border-sketch);
  animation: rv-card-in var(--dur-gentle, 220ms) var(--ease-pop, ease-out) both;
}
.rv-x:hover {
  color: var(--ink);
}
.rv-kind {
  background: color-mix(in srgb, var(--matcha) 14%, transparent);
  color: var(--matcha);
}

/* 便签卡 + 背后垫的"牌堆"卡沿（歪一点，露出一层叠影） */
.rv-deck {
  min-height: 7rem;
}
.rv-note {
  background: var(--paper-lite);
  border: var(--border-sketch);
  box-shadow: var(--shadow-soft);
  animation: rv-flip 320ms var(--ease-paper, ease-out) both;
  transform-origin: 50% 0;
}
.rv-stack {
  position: absolute;
  inset: 0;
  border-radius: var(--radius-bubble);
  background: var(--paper-lite);
  border: var(--border-sketch);
  opacity: 0.6;
}
.rv-stack--1 {
  transform: rotate(-2deg) translateY(4px);
}
.rv-stack--2 {
  transform: rotate(2.5deg) translateY(8px);
  opacity: 0.4;
}

/* 翻卡入场：从上沿翻下来（rotateX） */
@keyframes rv-flip {
  from {
    opacity: 0;
    transform: perspective(600px) rotateX(-70deg);
  }
}

/* 红印章：过冲弹入 + 轻微歪斜，盖到卡上 */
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

/* 作答框：便签淡底 + 聚焦抹茶描边 */
.rv-input {
  background: var(--paper-lite);
  border: 1.5px solid color-mix(in srgb, var(--ink) 14%, transparent);
  transition: border-color var(--dur-quick, 150ms) ease;
}
.rv-input:focus {
  border-color: color-mix(in srgb, var(--matcha) 55%, transparent);
}

@keyframes rv-fade {
  from {
    opacity: 0;
  }
}
@keyframes rv-card-in {
  from {
    opacity: 0;
    transform: translateY(10px) scale(0.98);
  }
}

/* 动效敏感用户：翻卡/盖章降为纯 fade、无过冲。 */
@media (prefers-reduced-motion: reduce) {
  .rv-overlay,
  .rv-card,
  .rv-note,
  .rv-stamp {
    animation: rv-fade 150ms ease both;
  }
}
</style>
