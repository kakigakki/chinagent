<script setup lang="ts">
// 水平测评浮层（M5 Part C 重做）：小梅主动逐题问、用户逐题答的自适应诊断。
// 居中模态浮层——打开即接管注意力，全程只在 useAssess 单例状态里流转，
// 绝不写进 messages / payload（不污染对话）。三态：提问中 / 出结果 / 出错。
//
// 触发点两处（onboarding 邀请、⚙/☰ 里「测评我的水平」）都调 useAssess().start()，
// 本组件只订阅单例状态渲染，靠 active 自控显隐。
import { ref, watch } from 'vue'
import BaseButton from '@/components/base/BaseButton.vue'
import BaseDots from '@/components/base/BaseDots.vue'
import { activeCharacter } from '@/characters'
import { useAssess } from '@/composables/useAssess'
import { t } from '@/lib/i18n'

const { active, running, error, question, index, result, submit, retry, apply, close } = useAssess()

// 本地输入（用户对当前题的作答）——只暂存在组件里，提交后清空。
const answer = ref('')

// 每换一题就清掉上一题的作答（question 变化即新题）。
watch(question, () => {
  answer.value = ''
})

// 提交当前作答：交给单例 submit（内部去空白 / running 守卫 / 失败回滚）。
function onSubmit() {
  submit(answer.value)
}

// Enter 提交、Shift+Enter 换行（长答案偶尔要分行）。
function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    onSubmit()
  }
}
</script>

<template>
  <!-- 遮罩 + 居中：fixed 铺满、半透明墨底、点遮罩不误关（诊断要有始有终，只走按钮退出） -->
  <div
    v-if="active"
    class="assess-overlay fixed inset-0 z-50 flex items-center justify-center p-4"
    role="dialog"
    aria-modal="true"
  >
    <div
      class="assess-card font-hand relative w-full max-w-[420px] rounded-[var(--radius-card)] bg-[var(--paper)] p-5 text-[var(--ink)] shadow-[var(--shadow-soft)]"
    >
      <!-- 头：小梅头像 + 标题 -->
      <div class="mb-3 flex items-center gap-2">
        <img
          v-if="!activeCharacter.placeholder"
          :src="result ? activeCharacter.images.happy || activeCharacter.images.idle : activeCharacter.images.idle"
          :alt="activeCharacter.name"
          class="h-9 w-9 rounded-full border-[color:var(--matcha)] object-cover object-top"
          style="border-width: 1.5px"
        />
        <span class="text-[0.95rem] font-semibold">{{ t('assess.title') }}</span>
      </div>

      <!-- ① 出结果：定档 + 日语理由 + 采纳 / 关闭 -->
      <template v-if="result">
        <p class="leading-[1.7]">
          {{ t('assess.resultPre') }} <b class="text-[var(--matcha)]">HSK {{ result.hsk_level }}</b> {{ t('assess.resultPost') }}
        </p>
        <p class="mt-1 text-[0.85rem] leading-relaxed text-[var(--ink-soft)]">{{ result.reason }}</p>
        <div class="mt-4 flex justify-end gap-2">
          <BaseButton variant="ghost" size="sm" @click="close">{{ t('assess.resultDismiss') }}</BaseButton>
          <BaseButton variant="primary" size="sm" @click="apply">{{ t('assess.resultApply') }}</BaseButton>
        </div>
      </template>

      <!-- ② 提问中：进度 + 小梅的题（气泡）+ 作答框；提交失败时下方内联错误 -->
      <template v-else-if="question">
        <div class="mb-1 text-[0.75rem] text-[var(--ink-soft)]">{{ t('assess.questionN', { n: index }) }}</div>
        <div class="assess-bubble rounded-[var(--radius-bubble)] rounded-bl-[6px] bg-[var(--paper-lite)] px-[0.9rem] py-[0.6rem] leading-[1.65]">
          <BaseDots v-if="running" class="opacity-70" />
          <span v-else>{{ question }}</span>
        </div>

        <textarea
          v-model="answer"
          :disabled="running"
          rows="2"
          :placeholder="t('assess.answerPlaceholder')"
          class="assess-input mt-3 w-full resize-none rounded-[var(--radius-btn)] px-3 py-2 text-[0.9rem] leading-[1.6] text-[var(--ink)] outline-none disabled:opacity-60"
          @keydown="onKeydown"
        ></textarea>

        <p v-if="error" class="mt-1 text-[0.8rem] text-[var(--warn)]">{{ error }}</p>

        <div class="mt-3 flex items-center justify-between">
          <BaseButton variant="ghost" size="sm" @click="close">{{ t('assess.skip') }}</BaseButton>
          <BaseButton variant="primary" size="sm" :loading="running" :disabled="!answer.trim()" @click="onSubmit">
            {{ t('assess.answer') }}
          </BaseButton>
        </div>
      </template>

      <!-- ③ 加载中（还没拿到首题）/ 出错（开场就失败）：转圈 或 错误 + 重试 -->
      <template v-else>
        <div v-if="running" class="flex items-center gap-2 py-2 text-[var(--ink-soft)]">
          <BaseDots /> <span class="text-[0.85rem]">{{ t('assess.thinking') }}</span>
        </div>
        <template v-else>
          <p class="text-[0.85rem] text-[var(--warn)]">{{ error || t('assess.startFailed') }}</p>
          <div class="mt-3 flex justify-end gap-2">
            <BaseButton variant="ghost" size="sm" @click="close">{{ t('common.close') }}</BaseButton>
            <BaseButton variant="outline" size="sm" @click="retry">{{ t('common.retry') }}</BaseButton>
          </div>
        </template>
      </template>
    </div>
  </div>
</template>

<style scoped>
/* 遮罩底：半透明墨色（派生色 color-mix，无干净原子等价）+ 入场淡入。 */
.assess-overlay {
  background: color-mix(in srgb, var(--ink) 40%, transparent);
  animation: overlay-in var(--dur-gentle, 220ms) ease both;
}
/* 卡片：手绘描边（--border-sketch 整条 shorthand）+ 从下方轻浮入场（Q13 低频仪式）。 */
.assess-card {
  border: var(--border-sketch);
  animation: card-in var(--dur-gentle, 220ms) var(--ease-pop, ease-out) both;
}
/* 小梅题气泡：与 MessageBubble 的 bubble-chara 同一手绘描边语汇。 */
.assess-bubble {
  border: var(--border-sketch);
}
/* 作答框：便签淡底 + 细描边，聚焦时抹茶描边（组合状态 + 派生底色留 CSS）。 */
.assess-input {
  background: var(--paper-lite);
  border: 1.5px solid color-mix(in srgb, var(--ink) 14%, transparent);
  transition: border-color var(--dur-quick, 150ms) ease;
}
.assess-input:focus {
  border-color: color-mix(in srgb, var(--matcha) 55%, transparent);
}

@keyframes overlay-in {
  from {
    opacity: 0;
  }
}
@keyframes card-in {
  from {
    opacity: 0;
    transform: translateY(10px) scale(0.98);
  }
}

/* 动效敏感用户：入场降为纯 fade。 */
@media (prefers-reduced-motion: reduce) {
  .assess-overlay,
  .assess-card {
    animation: overlay-in 150ms ease both;
  }
}
</style>
