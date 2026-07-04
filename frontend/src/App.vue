<script setup lang="ts">
// 根组件：只做「布局 + 状态编排」，UI 细节都拆进了 components/。
import { computed, onMounted, ref } from 'vue'
import { fetchMyErrors } from '@/api/errorApi'
import { listVocab } from '@/api/vocabApi'
import BaseButton from '@/components/base/BaseButton.vue'
import AssessDialog from '@/components/chat/AssessDialog.vue'
import ChatHeader from '@/components/chat/ChatHeader.vue'
import ChatInput from '@/components/chat/ChatInput.vue'
import MessageList from '@/components/chat/MessageList.vue'
import WeaknessPanel from '@/components/error/WeaknessPanel.vue'
import ScriptPicker from '@/components/script/ScriptPicker.vue'
import ScriptGoals from '@/components/script/ScriptGoals.vue'
import ScriptCelebration from '@/components/script/ScriptCelebration.vue'
import StageView from '@/components/stage/StageView.vue'
import VocabPanel from '@/components/vocab/VocabPanel.vue'
import { useAssess } from '@/composables/useAssess'
import { useChat } from '@/composables/useChat'
import { useScripts } from '@/composables/useScripts'
import { deleteScript, fetchCompletions, saveScript } from '@/api/scriptApi'
import type { Script, StoredErrorOut, VocabOut } from '@/types'

const {
  messages,
  input,
  isLoading,
  error,
  scriptId,
  beatIndex,
  hskLevel,
  errorsByIndex,
  goals,
  goalsMet,
  celebration,
  send,
  startScript,
  exitScript,
  dismissCelebration,
  setHskLevel,
} = useChat()
const { scripts, loading: scriptsLoading, error: scriptsError, load, reload } = useScripts()

// M5 Part C：把水平测评单例接上 setHskLevel（诊断结果经 setHskLevel 同步下拉/请求）。
// 诊断本身在 AssessDialog 浮层里进行，不读也不写对话；这里只提供触发与写档口径。
const { wire: wireAssess, start: startAssess } = useAssess()
wireAssess(setHskLevel)

// onboarding 邀请显隐：还没设过档位就邀请测一测（不再要求先聊够几句）；
// 点开诊断或手动撤下后不再出现。设了档位（含诊断采纳后）自然消失。
const assessInviteDismissed = ref(false)
const showAssessInvite = computed(
  () => hskLevel.value === null && !assessInviteDismissed.value,
)

// 进页面就把脚本列表 + 通关记录拉好（选择面板 / 已通关徽章要用）。
onMounted(() => {
  load()
  loadCompletions()
})

// 自动朗读的触发点（原来是这里的一个 watch(isLoading)）已迁进 useChat 的 runStream
// 收尾处：07-04 的「音声同步显示」需要拿到具体消息对象和音频开始的精确时机，
// watch isLoading 的 true→false 沿只能猜「最后一条」，隔靴搔痒。App.vue 不再管朗读。

// 场景选择面板是否打开。
const pickerOpen = ref(false)

// 弱点面板（M3）：与场景选择面板同级互斥——打开一个就关掉另一个。
const weaknessOpen = ref(false)
const weaknessRows = ref<StoredErrorOut[]>([])
const weaknessLoading = ref(false)
const weaknessError = ref<string | null>(null)

// 生词本面板（M4.5）：第三个同级互斥面板。picker / weakness / vocab 三者只能开一个。
const vocabOpen = ref(false)
const vocabRows = ref<VocabOut[]>([])
const vocabLoading = ref(false)
const vocabError = ref<string | null>(null)

// 当前激活的脚本对象（按 id 在列表里找），传给顶部栏显示场景与目标。
const activeScript = computed<Script | undefined>(() =>
  scripts.value.find((s) => s.id === scriptId.value),
)

function openPicker() {
  load() // 兜底：万一首次加载失败，打开时再拉一次
  weaknessOpen.value = false // 互斥：关掉另两个面板
  vocabOpen.value = false
  pickerOpen.value = true
}
function onSelect(id: string) {
  pickerOpen.value = false
  // 带上目标清单 + 标题给闯关层（任务清单 / 庆祝浮层用）。
  const s = scripts.value.find((x) => x.id === id)
  startScript(id, s?.goals ?? [], s?.title ?? '')
}
function onExit() {
  exitScript()
  pickerOpen.value = false
}

// 通关庆祝「继续」：关庆祝浮层 + 退出场景，并刷新通关记录（列表徽章即时更新）。
async function onCelebrationContinue() {
  dismissCelebration()
  await loadCompletions()
}

// M5 Part B：保存自定义脚本 → 落库 → 强制重拉列表（reload 绕缓存守卫）→ 直接选中新脚本开练。
async function onSaveScript(script: Script) {
  try {
    const saved = await saveScript(script)
    await reload() // 存后列表变了，load 的缓存守卫会拦，必须 reload
    pickerOpen.value = false
    startScript(saved.id, saved.goals ?? [], saved.title)
  } catch (e) {
    // 失败时保持面板打开（ScriptPicker 内已有内联错误位；这里兜底打日志）。
    console.error('保存脚本失败', e)
  }
}

// 脚本通关记录 {id: 次数}：场景列表「已通关 ✓」徽章的数据源。进页面拉一次、通关后刷新。
const completions = ref<Record<string, number>>({})
async function loadCompletions() {
  try {
    completions.value = await fetchCompletions()
  } catch {
    /* 徽章是锦上添花，拉不到就不显示，静默忽略 */
  }
}

// 删自定义脚本 → 删库 → 重拉列表（面板留在列表视图，用户可继续挑）。
async function onDeleteScript(id: string) {
  try {
    await deleteScript(id)
    await reload()
  } catch (e) {
    console.error('删除脚本失败', e)
  }
}

// 打开弱点面板：每次打开都重新拉一遍 /errors（数据每轮对话都可能变，别用缓存）。
async function openWeakness() {
  pickerOpen.value = false // 互斥：关掉另两个面板
  vocabOpen.value = false
  weaknessOpen.value = true
  await loadWeakness()
}

// 拉错误列表（openWeakness 首次拉 + 面板内「我会了」后刷新都用它，M4.7）。
async function loadWeakness() {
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

// 打开生词本面板：同样每次打开重新拉 /vocab（加/删词后数据会变）。
async function openVocab() {
  pickerOpen.value = false // 互斥：关掉另两个面板
  weaknessOpen.value = false
  vocabOpen.value = true
  await loadVocab()
}

// 拉生词列表（openVocab 首次拉 + 面板内加/删词后刷新都用它）。
async function loadVocab() {
  vocabLoading.value = true
  vocabError.value = null
  try {
    vocabRows.value = await listVocab()
  } catch (e) {
    vocabError.value = e instanceof Error ? e.message : String(e)
  } finally {
    vocabLoading.value = false
  }
}
</script>

<template>
  <!-- M4.4 布局（design §5 + 07-04 方案A「同桌喫茶」）：
       <lg 竖排（舞台在上，可折叠）；
       ≥lg 融合——舞台变满页背景+立绘层（无框，铺满整页），聊天作为半透明纸面浮在其上靠右，
       两者共享同一片咖啡馆场景，抹掉「大盒嵌小块 + 两盒一缝」的突兀感。 -->
  <div
    class="mx-auto flex h-screen max-w-6xl flex-col gap-3 p-4 lg:relative lg:block lg:overflow-hidden lg:p-0"
  >
    <!-- 舞台：移动端 = 顶部 40vh 盒；桌面端 = 满页背景+立绘层（z-0，铺满，无框） -->
    <div class="shrink-0 lg:absolute lg:inset-0 lg:z-0">
      <StageView
        :messages="messages"
        :is-loading="isLoading"
        :active-script="activeScript"
        :beat-index="beatIndex"
      />
    </div>

    <!-- 内容列：移动端 = 舞台下方常规流；桌面端 = 浮在场景上、靠右的半透明纸面（z-10） -->
    <div
      class="flex min-h-0 min-w-0 flex-1 flex-col gap-3 lg:absolute lg:inset-y-0 lg:right-0 lg:z-10 lg:w-[46%] lg:max-w-[600px] lg:p-4"
    >
      <ChatHeader
        :active-script="activeScript"
        :loading="isLoading"
        :hsk-level="hskLevel"
        @open-picker="openPicker"
        @exit-script="onExit"
        @open-weakness="openWeakness"
        @open-vocab="openVocab"
        @update-hsk="setHskLevel"
      />

      <!-- 选择面板 / 弱点面板 / 消息区 三选一（两个面板互斥，都关着才显示对话）。
           注：这里**不能**套 <Transition mode="out-in">——MessageList 的根是 <TransitionGroup>，
           out-in 靠离场元素的 transitionend 触发进场，而这个信号被内层 TransitionGroup 吞掉，
           导致面板永远切不出来（07-04 实战 bug）。面板滑入的锦上添花不值得赔上核心切换，
           改回即时切换（M3 起一直好用的行为）；气泡/便签/舞台/音效动效不受影响。 -->
      <ScriptPicker
        v-if="pickerOpen"
        :scripts="scripts"
        :loading="scriptsLoading"
        :error="scriptsError"
        :hsk-level="hskLevel"
        :completions="completions"
        @select="onSelect"
        @cancel="pickerOpen = false"
        @save="onSaveScript"
        @delete="onDeleteScript"
      />
      <WeaknessPanel
        v-else-if="weaknessOpen"
        :rows="weaknessRows"
        :loading="weaknessLoading"
        :error="weaknessError"
        @close="weaknessOpen = false"
        @changed="loadWeakness"
      />
      <VocabPanel
        v-else-if="vocabOpen"
        :rows="vocabRows"
        :loading="vocabLoading"
        :error="vocabError"
        :hsk-level="hskLevel"
        @close="vocabOpen = false"
        @changed="loadVocab"
      />
      <!-- 对话视图（三个面板都关着）：onboarding 测评邀请（M5 Part C）浮在消息区上方 + 消息列表。
           没设过档位就邀请「让小梅测一测」；点「测一测」打开诊断浮层（AssessDialog），
           「以后再说」撤下这条邀请。诊断全程在浮层里，不进对话。 -->
      <template v-else>
        <div
          v-if="showAssessInvite"
          class="assess-invite font-hand flex items-center gap-3 px-3 py-2 text-sm"
        >
          <span class="min-w-0 flex-1">要不要让小梅花一分钟，测测你的中文水平呀？</span>
          <BaseButton variant="ghost" size="xs" @click="assessInviteDismissed = true">
            以后再说
          </BaseButton>
          <BaseButton variant="outline" size="sm" @click="startAssess">测一测</BaseButton>
        </div>
        <!-- 脚本闯关任务清单：脚本模式且有目标时浮在消息区上方，随 AI 判官逐条点亮 -->
        <ScriptGoals v-if="scriptId && goals.length" :goals="goals" :met="goalsMet" />
        <MessageList :messages="messages" :errors-by-index="errorsByIndex">
          <template #empty>
            跟小梅说点什么吧，比如「你好，我想练习中文」——或点右上角「选择场景」开始引导练习。
          </template>
        </MessageList>
      </template>

      <!-- 对话错误横幅：SSE 中途出错 / 请求失败时显示；发起下一轮会自动清掉（runStream 里重置）
           M4.4 Step 3：裸红 Tailwind 类换 --warn tokens 便签风（全局最后一处裸色值） -->
      <div v-if="error" class="error-note px-3 py-2 text-sm">⚠️ {{ error }}</div>

      <!-- disabled 只在面板打开时禁用输入；回复中（isLoading）**不禁用** textarea——
           这样发送后焦点不丢、还能继续打字（send 事件在 useChat 里有 isLoading 守卫，
           不会真的并发发送）。isLoading 只驱动「寄出」邮戳转圈。 -->
      <ChatInput
        v-model="input"
        :disabled="pickerOpen || weaknessOpen || vocabOpen"
        :loading="isLoading"
        @send="send"
      />
    </div>

    <!-- 水平测评浮层（M5 Part C）：小梅自适应诊断问答；靠 useAssess.active 自控显隐，
         浮在最上层（z-50），与三面板/对话并存，全程不进对话历史。 -->
    <AssessDialog />

    <!-- 脚本通关庆祝浮层：全目标达成时（celebration 置位）全屏强正反馈；「继续」退出场景。 -->
    <ScriptCelebration
      v-if="celebration"
      :title="celebration.title"
      :goals="celebration.goals"
      @continue="onCelebrationContinue"
    />
  </div>
</template>

<style scoped>
/* 错误横幅：--warn 色系的"出错便签"（tokens 经 color-mix 调浅，零新色值字面量） */
.error-note {
  background: color-mix(in srgb, var(--warn) 10%, var(--paper));
  border: 1.5px solid color-mix(in srgb, var(--warn) 45%, transparent);
  border-radius: var(--radius-card);
  color: var(--warn);
  box-shadow: var(--shadow-soft);
}

/* onboarding 测评邀请：抹茶淡底轻横幅（同旧 assess-banner 语汇；派生色留 CSS） */
.assess-invite {
  background: color-mix(in srgb, var(--matcha) 8%, var(--paper));
  border: 1.5px solid color-mix(in srgb, var(--matcha) 40%, transparent);
  border-radius: var(--radius-card);
  color: var(--ink);
  box-shadow: var(--shadow-soft);
}
</style>
