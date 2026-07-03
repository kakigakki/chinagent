<script setup lang="ts">
// 根组件：只做「布局 + 状态编排」，UI 细节都拆进了 components/。
import { computed, onMounted, ref } from 'vue'
import ChatHeader from '@/components/chat/ChatHeader.vue'
import ChatInput from '@/components/chat/ChatInput.vue'
import MessageList from '@/components/chat/MessageList.vue'
import ScriptPicker from '@/components/script/ScriptPicker.vue'
import { useChat } from '@/composables/useChat'
import { useScripts } from '@/composables/useScripts'
import type { Script } from '@/types'

const { messages, input, isLoading, error, scriptId, errorsByIndex, send, startScript, exitScript } =
  useChat()
const { scripts, loading: scriptsLoading, error: scriptsError, load } = useScripts()

// 进页面就把脚本列表拉好（选择面板要用）。
onMounted(load)

// 场景选择面板是否打开。
const pickerOpen = ref(false)

// 当前激活的脚本对象（按 id 在列表里找），传给顶部栏显示场景与目标。
const activeScript = computed<Script | undefined>(() =>
  scripts.value.find((s) => s.id === scriptId.value),
)

function openPicker() {
  load() // 兜底：万一首次加载失败，打开时再拉一次
  pickerOpen.value = true
}
function onSelect(id: string) {
  pickerOpen.value = false
  startScript(id)
}
function onExit() {
  exitScript()
  pickerOpen.value = false
}
</script>

<template>
  <div class="mx-auto flex h-screen max-w-2xl flex-col gap-3 p-4">
    <ChatHeader
      :active-script="activeScript"
      :loading="isLoading"
      @open-picker="openPicker"
      @exit-script="onExit"
    />

    <!-- 选择面板 与 消息区 二选一 -->
    <ScriptPicker
      v-if="pickerOpen"
      :scripts="scripts"
      :loading="scriptsLoading"
      :error="scriptsError"
      @select="onSelect"
      @cancel="pickerOpen = false"
    />
    <MessageList v-else :messages="messages" :errors-by-index="errorsByIndex">
      <template #empty>
        跟小梅说点什么吧，比如「你好，我想练习中文」——或点右上角「选择场景」开始引导练习。
      </template>
    </MessageList>

    <!-- 对话错误横幅：SSE 中途出错 / 请求失败时显示；发起下一轮会自动清掉（runStream 里重置） -->
    <div
      v-if="error"
      class="rounded-lg border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700"
    >
      ⚠️ {{ error }}
    </div>

    <ChatInput v-model="input" :disabled="isLoading || pickerOpen" :loading="isLoading" @send="send" />
  </div>
</template>
