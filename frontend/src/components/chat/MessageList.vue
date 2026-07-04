<script setup lang="ts">
// 消息滚动区：渲染消息气泡列表，空状态用 #empty 插槽自定义，
// 内容增长时自动滚到底（useAutoScroll）。
// M2：每个回合的纠错卡跟在「对应助手回复」后面展示。
import { computed, ref } from 'vue'
import MessageBubble from './MessageBubble.vue'
import ErrorCardList from '@/components/error/ErrorCardList.vue'
import { useAutoScroll } from '@/composables/useAutoScroll'
import { t } from '@/lib/i18n'
import type { ChatMessage, ErrorRecord } from '@/types'
import type { ComponentPublicInstance } from 'vue'

const props = withDefaults(
  defineProps<{
    messages: ChatMessage[]
    // 纠错卡：键是「用户消息在 messages 里的下标」。
    errorsByIndex?: Record<number, ErrorRecord[]>
    // 已通关态：翻 true 时把 #footer（结算卡）滚进视野（纳入下面的滚动 key）。
    cleared?: boolean
  }>(),
  { errorsByIndex: () => ({}), cleared: false },
)

// TransitionGroup 是组件：ref 拿到的是实例，用 $el 取回渲染出的 <main> DOM 元素喂给 useAutoScroll。
const scrollGroup = ref<ComponentPublicInstance | null>(null)
const scrollEl = computed<HTMLElement | null>(
  () => (scrollGroup.value?.$el as HTMLElement | undefined) ?? null,
)
// 监听消息内容 + 纠错卡数量：流式增长或卡片出现时都滚到底。
// hidden 的消息按空串计（07-04）：藏着时 content 再涨也不引起滚动（画面上没变化），
// reveal 的瞬间字符串突变 → 触发一次滚动，把刚亮出来的全文滚进视野。
useAutoScroll(scrollEl, () => [
  props.messages.map((m) => (m.hidden ? '' : m.content)).join(''),
  Object.keys(props.errorsByIndex).length,
  props.cleared, // 已通关翻 true → 滚到底把结算卡带进视野
])
</script>

<template>
  <!-- 气泡进场动效（design §10）：TransitionGroup name="msg" 只做 enter（fade+上移 4px，
       200ms）——leave/move 不定义，避免干扰流式内容更新与自动滚动（transform 不占布局）。
       气泡与其纠错卡交替（bubble → 该回合纠错卡 → 下一 bubble），顺序靠稳定 key 维持。 -->
  <TransitionGroup
    ref="scrollGroup"
    tag="main"
    name="msg"
    class="paper-panel flex-1 overflow-y-auto p-4"
  >
    <p v-if="messages.length === 0" key="empty" class="mt-10 text-center opacity-50">
      <slot name="empty">{{ t('chat.empty') }}</slot>
    </p>
    <template v-for="(m, i) in messages" :key="`m${i}`">
      <MessageBubble :message="m" />
      <!-- 助手回复后面，挂上「上一条用户消息(i-1)」识别到的纠错卡 -->
      <ErrorCardList
        v-if="m.role === 'assistant' && errorsByIndex[i - 1]?.length"
        :key="`e${i}`"
        :errors="errorsByIndex[i - 1]"
      />
    </template>
    <!-- 底部具名插槽：已通关结算卡挂这里（滚动区内、消息之后）；平时空 div、零高度无害 -->
    <div key="footer"><slot name="footer" /></div>
  </TransitionGroup>
</template>
