<script setup lang="ts">
// 单条消息气泡。user 靠右(primary)、assistant 靠左。内容为空时显示「…」占位。
// AI(assistant) 回复用 markdown 渲染；用户消息保持纯文本（避免把用户输入当 HTML/markdown 解析）。
import { computed } from 'vue'
import { renderMarkdown } from '@/lib/markdown'
import type { ChatMessage } from '@/types'

const props = defineProps<{ message: ChatMessage }>()

const isUser = computed(() => props.message.role === 'user')
const html = computed(() => renderMarkdown(props.message.content))
</script>

<template>
  <div class="chat" :class="isUser ? 'chat-end' : 'chat-start'">
    <!-- 用户：纯文本，保留换行 -->
    <div v-if="isUser" class="chat-bubble chat-bubble-primary whitespace-pre-wrap">
      {{ message.content }}
    </div>
    <!-- AI：markdown 渲染后的 HTML（markdown-it 已转义原始 HTML，安全）-->
    <div v-else class="chat-bubble">
      <div v-if="message.content" class="markdown-body" v-html="html" />
      <span v-else>…</span>
    </div>
  </div>
</template>
