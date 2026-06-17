<script setup lang="ts">
// 消息滚动区：渲染消息气泡列表，空状态用 #empty 插槽自定义，
// 内容增长时自动滚到底（useAutoScroll）。
import { ref } from 'vue'
import MessageBubble from './MessageBubble.vue'
import { useAutoScroll } from '@/composables/useAutoScroll'
import type { ChatMessage } from '@/types'

const props = defineProps<{ messages: ChatMessage[] }>()

const scrollEl = ref<HTMLElement | null>(null)
// 监听所有消息内容拼起来的字符串：流式逐字追加时会变 → 触发滚动。
useAutoScroll(scrollEl, () => props.messages.map((m) => m.content).join(''))
</script>

<template>
  <main ref="scrollEl" class="rounded-box bg-base-200 flex-1 overflow-y-auto p-4">
    <p v-if="messages.length === 0" class="mt-10 text-center opacity-50">
      <slot name="empty">跟小梅说点什么吧～</slot>
    </p>
    <MessageBubble v-for="(m, i) in messages" :key="i" :message="m" />
  </main>
</template>
