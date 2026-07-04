<script setup lang="ts">
// 根组件：只做「布局 + 状态编排」，UI 细节都拆进了 components/。
import { computed, onMounted, ref, watch } from 'vue'
import { fetchMyErrors } from '@/api/errorApi'
import ChatHeader from '@/components/chat/ChatHeader.vue'
import ChatInput from '@/components/chat/ChatInput.vue'
import MessageList from '@/components/chat/MessageList.vue'
import WeaknessPanel from '@/components/error/WeaknessPanel.vue'
import ScriptPicker from '@/components/script/ScriptPicker.vue'
import { useAudio } from '@/composables/useAudio'
import { useChat } from '@/composables/useChat'
import { useScripts } from '@/composables/useScripts'
import { autoRead } from '@/lib/prefs'
import type { Script, StoredErrorOut } from '@/types'

const {
  messages,
  input,
  isLoading,
  error,
  scriptId,
  beatIndex,
  hskLevel,
  errorsByIndex,
  send,
  startScript,
  exitScript,
  setHskLevel,
} = useChat()
const { scripts, loading: scriptsLoading, error: scriptsError, load } = useScripts()

// 进页面就把脚本列表拉好（选择面板要用）。
onMounted(load)

// 自动朗读（M3.5，默认关）：isLoading 的 true→false 沿 = 一轮流式回复刚结束。
// 只在「开关开着 + 没出错（error 横幅未出现，回复是完整的）+ 最后一条是非空 assistant」
// 时朗读——正在流式时（isLoading 还是 true）绝不会触发。场景开场种子的回复同样适用。
const { speak } = useAudio()
watch(isLoading, (now, prev) => {
  if (!(prev && !now)) return // 只认 true→false 沿
  if (!autoRead.value || error.value) return
  const last = messages.value[messages.value.length - 1]
  if (last?.role === 'assistant' && last.content) speak(last.content)
})

// 场景选择面板是否打开。
const pickerOpen = ref(false)

// 弱点面板（M3）：与场景选择面板同级互斥——打开一个就关掉另一个。
const weaknessOpen = ref(false)
const weaknessRows = ref<StoredErrorOut[]>([])
const weaknessLoading = ref(false)
const weaknessError = ref<string | null>(null)

// 当前激活的脚本对象（按 id 在列表里找），传给顶部栏显示场景与目标。
const activeScript = computed<Script | undefined>(() =>
  scripts.value.find((s) => s.id === scriptId.value),
)

function openPicker() {
  load() // 兜底：万一首次加载失败，打开时再拉一次
  weaknessOpen.value = false // 互斥：关掉弱点面板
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

// 打开弱点面板：每次打开都重新拉一遍 /errors（数据每轮对话都可能变，别用缓存）。
async function openWeakness() {
  pickerOpen.value = false // 互斥：关掉场景选择面板
  weaknessOpen.value = true
  weaknessLoading.value = true
  weaknessError.value = null
  try {
    weaknessRows.value = await fetchMyErrors()
  } catch (e) {
    weaknessError.value = e instanceof Error ? e.message : String(e)
  } finally {
    weaknessLoading.value = false
  }
}
</script>

<template>
  <div class="mx-auto flex h-screen max-w-2xl flex-col gap-3 p-4">
    <ChatHeader
      :active-script="activeScript"
      :loading="isLoading"
      :beat-index="beatIndex"
      :hsk-level="hskLevel"
      @open-picker="openPicker"
      @exit-script="onExit"
      @open-weakness="openWeakness"
      @update-hsk="setHskLevel"
    />

    <!-- 选择面板 / 弱点面板 / 消息区 三选一（两个面板互斥，都关着才显示对话） -->
    <ScriptPicker
      v-if="pickerOpen"
      :scripts="scripts"
      :loading="scriptsLoading"
      :error="scriptsError"
      @select="onSelect"
      @cancel="pickerOpen = false"
    />
    <WeaknessPanel
      v-else-if="weaknessOpen"
      :rows="weaknessRows"
      :loading="weaknessLoading"
      :error="weaknessError"
      @close="weaknessOpen = false"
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

    <ChatInput
      v-model="input"
      :disabled="isLoading || pickerOpen || weaknessOpen"
      :loading="isLoading"
      @send="send"
    />
  </div>
</template>
