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
      class="paper-input flex-1 resize-none"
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

<style scoped>
/* M4.4 Step 3：输入框换 tokens 壳——纸白底 + 手绘描边 + 按钮圆角 + 软影；
   聚焦时描边染抹茶（主色反馈）。行为（Enter 发送等）不动。 */
.paper-input {
  background: var(--paper);
  color: var(--ink);
  border: var(--border-sketch);
  border-radius: var(--radius-btn);
  box-shadow: var(--shadow-soft);
  /* daisyUI textarea 退役后自补基础排版（原本由 .textarea 承担） */
  padding: 0.55rem 0.9rem;
  font: inherit;
  line-height: 1.5;
  min-height: 2.75rem;
}
.paper-input:focus {
  outline: none;
  border-color: var(--matcha);
}
</style>
