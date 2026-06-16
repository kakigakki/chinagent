<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import { useChat } from './composables/useChat'

const { messages, input, isLoading, send } = useChat()

// 新消息进来时自动滚到底部
const scrollEl = ref<HTMLElement | null>(null)
watch(
  () => messages.value.map((m) => m.content).join(''),
  async () => {
    await nextTick()
    scrollEl.value?.scrollTo({ top: scrollEl.value.scrollHeight })
  },
)

function onKeydown(e: KeyboardEvent) {
  // Enter 发送，Shift+Enter 换行
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    send()
  }
}
</script>

<template>
  <div class="mx-auto flex h-screen max-w-2xl flex-col gap-3 p-4">
    <header>
      <h1 class="text-xl font-bold">小梅 · 中文学习伙伴</h1>
      <p class="text-sm opacity-60">面向日本人的 AI 中文陪练 — M0 流式对话</p>
    </header>

    <!-- 消息区：daisyUI 的 chat 组件做气泡 -->
    <main ref="scrollEl" class="rounded-box bg-base-200 flex-1 overflow-y-auto p-4">
      <p v-if="messages.length === 0" class="mt-10 text-center opacity-50">
        跟小梅说点什么吧，比如「你好，我想练习中文」。
      </p>
      <div
        v-for="(m, i) in messages"
        :key="i"
        class="chat"
        :class="m.role === 'user' ? 'chat-end' : 'chat-start'"
      >
        <div
          class="chat-bubble whitespace-pre-wrap"
          :class="m.role === 'user' ? 'chat-bubble-primary' : ''"
        >
          {{ m.content || '…' }}
        </div>
      </div>
    </main>

    <!-- 输入区 -->
    <footer class="flex items-end gap-2">
      <textarea
        v-model="input"
        :disabled="isLoading"
        rows="1"
        class="textarea textarea-bordered flex-1 resize-none"
        placeholder="用中文聊天（Enter 发送，Shift+Enter 换行）"
        @keydown="onKeydown"
      />
      <button
        class="btn btn-primary"
        :disabled="isLoading || !input.trim()"
        @click="send"
      >
        <span v-if="isLoading" class="loading loading-dots loading-sm" />
        <span v-else>发送</span>
      </button>
    </footer>
  </div>
</template>
