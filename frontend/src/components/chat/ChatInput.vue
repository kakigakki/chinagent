<script setup lang="ts">
// 输入区：textarea + 发送按钮。输入值用 defineModel 双向绑定（v-model）。
// Enter 发送、Shift+Enter 换行；点击/回车都通过 send 事件通知父组件。
import BaseButton from '@/components/base/BaseButton.vue'

const text = defineModel<string>({ required: true })
defineProps<{ disabled?: boolean; loading?: boolean }>()
const emit = defineEmits<{ send: [] }>()

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    emit('send')
  }
}
</script>

<template>
  <footer class="flex items-end gap-2">
    <textarea
      v-model="text"
      :disabled="disabled"
      rows="1"
      class="textarea textarea-bordered flex-1 resize-none"
      placeholder="用中文聊天（Enter 发送，Shift+Enter 换行）"
      @keydown="onKeydown"
    />
    <BaseButton
      variant="primary"
      :loading="loading"
      :disabled="disabled || !text.trim()"
      @click="emit('send')"
    >
      发送
    </BaseButton>
  </footer>
</template>
