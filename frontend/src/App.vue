<script setup lang="ts">
// 根组件：只做「布局 + 状态编排」，UI 细节都拆进了 components/。
import { computed, onMounted, ref, watch } from 'vue'
import { fetchMyErrors } from '@/api/errorApi'
import { listVocab } from '@/api/vocabApi'
import BaseButton from '@/components/base/BaseButton.vue'
import AssessView from '@/components/assess/AssessView.vue'
import ChatHeader from '@/components/chat/ChatHeader.vue'
import ChatInput from '@/components/chat/ChatInput.vue'
import MessageList from '@/components/chat/MessageList.vue'
import WeaknessPanel from '@/components/error/WeaknessPanel.vue'
import ScriptPicker from '@/components/script/ScriptPicker.vue'
import ScriptGoals from '@/components/script/ScriptGoals.vue'
import ScriptCelebration from '@/components/script/ScriptCelebration.vue'
import ScriptClearedCard from '@/components/script/ScriptClearedCard.vue'
import Confetti from '@/components/effects/Confetti.vue'
import DebugMenu from '@/components/debug/DebugMenu.vue'
import ReviewView from '@/components/review/ReviewView.vue'
import StageView from '@/components/stage/StageView.vue'
import VocabPanel from '@/components/vocab/VocabPanel.vue'
import { useAssess } from '@/composables/useAssess'
import { useChat } from '@/composables/useChat'
import { useReview } from '@/composables/useReview'
import { useScripts } from '@/composables/useScripts'
import { deleteScript, fetchCompletions, saveScript } from '@/api/scriptApi'
import { debugEnabled } from '@/lib/debug'
import { dispGoals, dispTitle } from '@/lib/scriptDisplay'
import { t } from '@/lib/i18n'
import { card, chime, ding, fanfare, page, paper, stamp } from '@/lib/sfx'
import type { CharaState } from '@/characters'
import type { ChatMessage, ErrorRecord, Script, StoredErrorOut, VocabOut } from '@/types'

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
  scriptTitle,
  celebration,
  cleared,
  send,
  startScript,
  exitScript,
  dismissCelebration,
  backToMain,
  setHskLevel,
} = useChat()
const { scripts, loading: scriptsLoading, error: scriptsError, load, reload } = useScripts()

// M5 Part C / 卡牌重构：测评做成内容列面板（AssessView），作答走底部共享输入 → assessSubmit。
const {
  wire: wireAssess,
  start: startAssess,
  active: assessActive,
  question: assessQuestion,
  submit: assessSubmit,
  close: assessClose,
  loadDebugResult: loadAssessDebugResult,
} = useAssess()
wireAssess(setHskLevel)

// M4.7 二期 B / 卡牌重构：复习做成内容列面板（ReviewView），作答走底部共享输入 → reviewSubmit。
// summary 供顶栏「复习」到期徽章；关闭后（active true→false）刷新徽章。
const {
  open: openReview,
  summary: reviewSummary,
  active: reviewActive,
  stage: reviewStage,
  submit: reviewSubmit,
  close: reviewClose,
  loadSummary: loadReviewSummary,
  loadDebugDeck: loadReviewDebugDeck,
} = useReview()
watch(reviewActive, (on, was) => {
  if (was && !on) loadReviewSummary()
})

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
  loadReviewSummary() // 复习到期徽章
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

// 互斥：内容列同时只显示一个视图（三浏览面板 + 测评 + 复习 + 对话）。
// 三浏览面板用 App 的布尔 ref；测评/复习用各自 composable 的 active——打开任一个都要关掉其它全部。
function closeBrowsePanels() {
  pickerOpen.value = false
  weaknessOpen.value = false
  vocabOpen.value = false
}

function openPicker() {
  load() // 兜底：万一首次加载失败，打开时再拉一次
  weaknessOpen.value = false
  vocabOpen.value = false
  assessClose() // 互斥：关掉测评/复习
  reviewClose()
  pickerOpen.value = true
}

// 测评/复习激活时集中执行互斥（也覆盖 SettingsRows 里直接 start 的路径）：关掉其它视图。
watch(assessActive, (on) => {
  if (on) {
    closeBrowsePanels()
    reviewClose()
  }
})
watch(reviewActive, (on) => {
  if (on) {
    closeBrowsePanels()
    assessClose()
  }
})

// ── 底部共享输入框：按当前模式路由提交 + 禁用/占位（为将来「按住说话」也铺路）─────────────
// 提交去向：测评→答当前题 / 复习→答当前卡 / 否则→发聊天。
function onComposerSend() {
  const text = input.value.trim()
  if (!text) return
  if (assessActive.value) {
    assessSubmit(text)
    input.value = ''
  } else if (reviewActive.value) {
    reviewSubmit(text)
    input.value = ''
  } else {
    send() // 自由聊天：send 自己读 input.value 并清空
  }
}
// 何时禁用输入。**答题全程保持启用**（不因提交/判分中途禁用）——否则 textarea 一 disable 就失焦，
// 和自由对话"发完不 blur、可连着打"的手感不一致。防重复提交交给 submit 内部的 running/answered 守卫。
// 只在真正"无题可答"时禁用：浏览面板 / 测评没题(加载首题·出结果) / 复习非答题阶段(intro·done) / 已通关态。
const inputDisabled = computed(() => {
  if (pickerOpen.value || weaknessOpen.value || vocabOpen.value) return true
  if (assessActive.value) return !assessQuestion.value
  if (reviewActive.value) return reviewStage.value !== 'quiz'
  return cleared.value
})
const inputPlaceholder = computed(() => {
  if (assessActive.value) return t('assess.answerPlaceholder')
  if (reviewActive.value) return t('review.answerPlaceholder')
  return t('chat.placeholder')
})
function onSelect(id: string) {
  pickerOpen.value = false
  // 带上**本地化后**的目标清单 + 标题给闯关层（任务清单 / 庆祝浮层用）——按当前语言取 _ja/中文。
  const s = scripts.value.find((x) => x.id === id)
  startScript(id, s ? dispGoals(s) : [], s ? dispTitle(s) : '')
}
function onExit() {
  exitScript()
  pickerOpen.value = false
  debugStageState.value = null // 清掉可能残留的 debug 立绘覆盖
}

// 通关庆祝「继续」：只关浮层进「已通关」态（留在场景）；顺手刷新通关记录（徽章即时更新）。
async function onCelebrationContinue() {
  dismissCelebration()
  await loadCompletions()
}

// 已通关态「回到主界面」：真正退出场景回自由聊天。
function onBackToMain() {
  backToMain()
  debugStageState.value = null // 清掉可能残留的 debug 立绘覆盖
}

// M5 Part B：保存自定义脚本 → 落库 → 强制重拉列表（reload 绕缓存守卫）→ 直接选中新脚本开练。
async function onSaveScript(script: Script) {
  try {
    const saved = await saveScript(script)
    await reload() // 存后列表变了，load 的缓存守卫会拦，必须 reload
    pickerOpen.value = false
    startScript(saved.id, dispGoals(saved), dispTitle(saved))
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

// ── Debug 菜单（仅 ?debug=1）：设计元素预览/触发的集中分派 ──────────────────
// DebugMenu 是哑按钮列，动作 id 上抛到这里统一实现（这里持 useChat 全部状态、也能调 sfx）。
// debugStageState 强制舞台立绘某态（传给 StageView 的 debug-state，优先级最高）。
const debugStageState = ref<CharaState | null>(null)

// 造一份假脚本状态（庆祝 / 已通关预览共用）。
function debugDummyScript() {
  scriptTitle.value = '调试场景'
  goals.value = ['目标一', '目标二', '目标三']
  goalsMet.value = [true, true, true]
  scriptId.value = 'debug'
}
// 造一对假消息 + 挂 n 张示例错题便签（预览便签落下/胶带/音效/排版）。
function debugInsertErrors(n: number) {
  const samples: ChatMessage[] = [
    { role: 'user', content: '（调试）我昨天去公园玩了。' },
    { role: 'assistant', content: '（调试）真不错呀～那你玩得开心吗？' },
  ]
  const userIdx = messages.value.length
  messages.value.push(...samples)
  const all: ErrorRecord[] = [
    { type: 'grammar', original: '我昨天去公园玩了', correction: '我昨天去公园玩了（示例）', explanation: '（示例）語順の説明がここに入ります。' },
    { type: 'vocab', original: '玩', correction: '游玩', explanation: '（示例）より自然な語彙の説明。' },
    { type: 'false_friend', original: '公园', correction: '公园', explanation: '（示例）日中同形異義語の注意点。' },
  ]
  errorsByIndex.value[userIdx] = all.slice(0, n)
}

function onDebugAction(id: string) {
  switch (id) {
    case 'celebrate':
      debugDummyScript()
      celebration.value = { scriptId: 'debug', title: scriptTitle.value, goals: [...goals.value] }
      fanfare()
      break
    case 'preview-cleared':
      debugDummyScript()
      messages.value = [
        { role: 'user', content: '（调试）你好，我想买瓶水。' },
        { role: 'assistant', content: '（调试）好呀～这瓶水三块钱哦！' },
      ]
      cleared.value = true
      break
    case 'happy-toggle':
      debugStageState.value = debugStageState.value === 'happy' ? null : 'happy'
      break
    case 'error-1':
      debugInsertErrors(1)
      break
    case 'error-3':
      debugInsertErrors(3)
      break
    case 'sfx-fanfare':
      fanfare()
      break
    case 'sfx-ding':
      ding()
      break
    case 'sfx-paper':
      paper()
      break
    case 'sfx-stamp':
      stamp()
      break
    case 'sfx-card':
      card()
      break
    case 'sfx-chime':
      chime()
      break
    case 'review-preview-2':
      loadReviewDebugDeck(2)
      break
    case 'review-preview-5':
      loadReviewDebugDeck(5)
      break
    case 'review-preview-10':
      loadReviewDebugDeck(10)
      break
    case 'assess-result-preview':
      loadAssessDebugResult()
      break
    case 'sfx-page':
      page()
      break
    case 'chara-cycle': {
      // 循环切 idle → thinking → speaking → happy → 关（null）。
      const order: (CharaState | null)[] = ['idle', 'thinking', 'speaking', 'happy', null]
      const i = order.indexOf(debugStageState.value)
      debugStageState.value = order[(i + 1) % order.length]
      break
    }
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
  assessClose() // 互斥：关掉测评/复习
  reviewClose()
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
  assessClose() // 互斥：关掉测评/复习
  reviewClose()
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
        :happy="!!celebration || cleared"
        :debug-state="debugStageState"
        :force-collapse="assessActive || reviewActive"
      />
    </div>

    <!-- 内容列：移动端 = 舞台下方常规流；桌面端 = 浮在场景上、靠右的半透明纸面（z-10） -->
    <div
      class="relative flex min-h-0 min-w-0 flex-1 flex-col gap-3 lg:absolute lg:inset-y-0 lg:right-0 lg:z-10 lg:w-[46%] lg:max-w-[600px] lg:p-4"
    >
      <!-- 已通关态聊天区一次性轻彩带：进入时落一遍（~2s）就散，pointer-events:none 不挡交互，不常驻 -->
      <Confetti v-if="cleared" :pieces="10" :waves="1" :duration-ms="2000" class="z-20" />
      <ChatHeader
        :active-script="activeScript"
        :loading="isLoading"
        :hsk-level="hskLevel"
        :review-due="reviewSummary?.total ?? 0"
        @open-picker="openPicker"
        @exit-script="onExit"
        @open-weakness="openWeakness"
        @open-vocab="openVocab"
        @open-review="openReview"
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
      <!-- 测评 / 复习：内容列独立视图（卡牌重构，不再是浮层）；作答走底部共享输入框。 -->
      <AssessView v-else-if="assessActive" />
      <ReviewView v-else-if="reviewActive" />
      <!-- 对话视图（面板/测评/复习都关着）：onboarding 测评邀请浮在消息区上方 + 消息列表。
           没设过档位就邀请「让小梅测一测」；点「测一测」打开测评视图。 -->
      <template v-else>
        <div
          v-if="showAssessInvite"
          class="assess-invite font-hand flex items-center gap-3 px-3 py-2 text-sm"
        >
          <span class="min-w-0 flex-1">{{ t('app.assessInvite') }}</span>
          <BaseButton variant="ghost" size="xs" @click="assessInviteDismissed = true">
            {{ t('app.assessLater') }}
          </BaseButton>
          <BaseButton variant="outline" size="sm" @click="startAssess">{{ t('app.assessStart') }}</BaseButton>
        </div>
        <!-- 脚本闯关任务清单：脚本模式且有目标时浮在消息区上方，随 AI 判官逐条点亮 -->
        <ScriptGoals v-if="scriptId && goals.length" :goals="goals" :met="goalsMet" />
        <MessageList :messages="messages" :errors-by-index="errorsByIndex" :cleared="cleared">
          <template #empty>
            {{ t('app.chatEmpty') }}
          </template>
          <!-- 已通关：底部结算卡（滚动区内）——🎉+达成目标+回到主界面 -->
          <template #footer>
            <ScriptClearedCard
              v-if="cleared"
              :title="scriptTitle"
              :goals="goals"
              @back="onBackToMain"
            />
          </template>
        </MessageList>
      </template>

      <!-- 对话错误横幅：SSE 中途出错 / 请求失败时显示；发起下一轮会自动清掉（runStream 里重置）
           M4.4 Step 3：裸红 Tailwind 类换 --warn tokens 便签风（全局最后一处裸色值） -->
      <div v-if="error" class="error-note px-3 py-2 text-sm">⚠️ {{ error }}</div>

      <!-- disabled 只在面板打开时禁用输入；回复中（isLoading）**不禁用** textarea——
           这样发送后焦点不丢、还能继续打字（send 事件在 useChat 里有 isLoading 守卫，
           不会真的并发发送）。isLoading 只驱动「寄出」邮戳转圈。 -->
      <!-- 底部共享输入框：自由聊天 / 测评作答 / 复习作答 三模式共用，按模式路由提交（onComposerSend）。
           浏览面板 / 测评转圈或出结果 / 复习已答等场景禁用（inputDisabled）；占位随模式变。
           以后改「按住说话」语音输入，三模式一起获得。 -->
      <ChatInput
        v-model="input"
        :disabled="inputDisabled"
        :loading="isLoading"
        :placeholder="inputPlaceholder"
        @send="onComposerSend"
      />
    </div>

    <!-- 脚本通关庆祝浮层：全目标达成时（celebration 置位）全屏强正反馈；「继续」进已通关态。 -->
    <ScriptCelebration
      v-if="celebration"
      :title="celebration.title"
      :goals="celebration.goals"
      @continue="onCelebrationContinue"
    />

    <!-- Debug 菜单（仅 ?debug=1 挂载）：左下 ⚙ 设计元素预览面板 -->
    <DebugMenu v-if="debugEnabled" @action="onDebugAction" />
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
