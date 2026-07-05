<script setup lang="ts">
// 水平测评视图（卡牌重构）——内容列面板（不再是浮层）。小梅自适应诊断，单张卡（题数不定，无牌叠）。
// 作答走**底部共享输入框**（App 路由到 useAssess.submit）；本视图只显示卡片 / 结果 / 出错。
import { watch } from 'vue'
import BaseButton from '@/components/base/BaseButton.vue'
import BaseDots from '@/components/base/BaseDots.vue'
import Confetti from '@/components/effects/Confetti.vue'
import CardStack from '@/components/cards/CardStack.vue'
import { useAssess } from '@/composables/useAssess'
import { chime } from '@/lib/sfx'
import { t } from '@/lib/i18n'

const { running, error, question, index, result, lastAnswer, retry, apply, close } = useAssess()

// 定档揭晓的正反馈（区别于通关 fanfare）：结果一出就来一记温暖和弦铃。
watch(result, (r) => {
  if (r) chime()
})
</script>

<template>
  <section class="paper-panel flex-1 overflow-y-auto p-4">
    <div class="mb-3 flex items-center gap-2">
      <span class="font-hand flex-1 text-base font-semibold">{{ t('assess.title') }}</span>
      <button class="cursor-pointer border-0 bg-transparent text-lg leading-none text-[var(--ink-soft)] hover:text-[var(--ink)]" :title="t('common.close')" @click="close">×</button>
    </div>

    <!-- ① 出结果：HSK + 理由（弹入 + 小彩带 + chime 正反馈） -->
    <template v-if="result">
      <div class="relative">
        <Confetti :pieces="10" :waves="1" :duration-ms="2200" />
        <div class="assess-result font-hand rounded-[var(--radius-bubble)] bg-[var(--paper-lite)] p-4">
          <p class="leading-[1.7]">
            {{ t('assess.resultPre') }} <b class="text-[var(--matcha)]">HSK {{ result.hsk_level }}</b> {{ t('assess.resultPost') }}
          </p>
          <p class="mt-1 text-[0.85rem] leading-relaxed text-[var(--ink-soft)]">{{ result.reason }}</p>
        </div>
      </div>
      <div class="mt-4 flex justify-end gap-2">
        <BaseButton variant="ghost" size="sm" @click="close">{{ t('assess.resultDismiss') }}</BaseButton>
        <BaseButton variant="primary" size="sm" @click="apply">{{ t('assess.resultApply') }}</BaseButton>
      </div>
    </template>

    <!-- ② 提问中：单张卡（作答走底部共享输入）；提交后卡上回显「你：…」直到下一题 -->
    <template v-else-if="question">
      <div class="font-hand mb-2 text-[0.75rem] text-[var(--ink-soft)]">{{ t('assess.questionN', { n: index }) }}</div>
      <CardStack :question="question" :stack-depth="0" :card-key="index" class="font-hand">
        <p class="pr-6">{{ question }}</p>
        <p v-if="lastAnswer" class="mt-2 border-t border-dashed border-[color:color-mix(in_srgb,var(--ink)_20%,transparent)] pt-2 text-[0.85rem] text-[var(--ink-soft)]">
          {{ t('common.youSaid') }}{{ lastAnswer }}
        </p>
      </CardStack>
      <p v-if="error" class="mt-2 text-[0.8rem] text-[var(--warn)]">{{ error }}</p>
    </template>

    <!-- ③ 加载首题 / 出错 -->
    <template v-else>
      <div v-if="running" class="flex items-center gap-2 py-6 text-[var(--ink-soft)]">
        <BaseDots /> <span class="text-[0.85rem]">{{ t('assess.thinking') }}</span>
      </div>
      <template v-else>
        <p class="py-4 text-[0.85rem] text-[var(--warn)]">{{ error || t('assess.startFailed') }}</p>
        <div class="flex justify-end gap-2">
          <BaseButton variant="ghost" size="sm" @click="close">{{ t('common.close') }}</BaseButton>
          <BaseButton variant="outline" size="sm" @click="retry">{{ t('common.retry') }}</BaseButton>
        </div>
      </template>
    </template>
  </section>
</template>

<style scoped>
/* 定档结果卡：手绘描边 + 过冲弹入（比普通卡更"啪"一下，配合 chime 的正反馈仪式）。 */
.assess-result {
  border: var(--border-sketch);
  box-shadow: var(--shadow-soft);
  animation: assess-pop 360ms var(--ease-pop, ease-out) both;
}
@keyframes assess-pop {
  from {
    opacity: 0;
    transform: scale(0.9);
  }
}
@media (prefers-reduced-motion: reduce) {
  .assess-result {
    animation: none;
  }
}
</style>

