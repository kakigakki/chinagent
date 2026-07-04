// 水平测评状态（M5 Part C）——模块级单例（同 lib/prefs 的思路）。
// 「onboarding 横幅」和「⚙/☰ 里的测评入口」两处都要触发同一套估档流程、共享同一份状态，
// 所以把状态与动作收进一个单例 composable，而不是层层 props/emits 传。
//
// wire()：App.vue 在装配时把「当前对话 messages」和 useChat 的 setHskLevel 注入进来——
//   估档只读 messages（不改对话语义）、结果**必须走 setHskLevel** 让下拉/请求都同步。
// runAssess()：拿当前对话调 /assess → 成功 setHskLevel + 存下 result 供展示；失败存 error。
//
// 展示层字段（result / error / running）只驱动横幅与菜单里的提示，绝不写进 messages/payload。
import { computed, ref, type Ref } from 'vue'
import { assess, type AssessResult } from '@/api/assessApi'
import type { ChatMessage } from '@/types'

// 触发估档要求的最少用户发言数：太少估不准（后端也会往保守估），前端先拦，给个友好提示。
const MIN_USER_MESSAGES = 3

// 注入进来的对话与档位写入口（wire 之前为占位，避免未装配时崩）。
let _messages: Ref<ChatMessage[]> = ref([])
let _setHskLevel: (level: number | null) => void = () => {}

// 估档进行中（转圈 / 禁用按钮）。
const running = ref(false)
// 最近一次成功的估档结果（横幅/菜单展示「你大概是 HSK n（理由）」）；null = 还没估过。
const result = ref<AssessResult | null>(null)
// 最近一次估档的错误提示（内联展示）；null = 无错。
const error = ref<string | null>(null)

// 用户发言条数（横幅显示条件、以及「聊够没」的判断都看它）。
const userMessageCount = computed(() => _messages.value.filter((m) => m.role === 'user').length)

// 是否聊够了可以测（少于 MIN 条时菜单里提示「先聊几句」、横幅根本不出现）。
const canAssess = computed(() => userMessageCount.value >= MIN_USER_MESSAGES)

export function useAssess() {
  // App.vue 装配时调用一次：把真正的对话与 setHskLevel 接上（覆盖占位）。
  function wire(messages: Ref<ChatMessage[]>, setHskLevel: (level: number | null) => void) {
    _messages = messages
    _setHskLevel = setHskLevel
  }

  // 触发一次估档：读当前对话 → /assess → 成功写档位（走 setHskLevel 同步）+ 记 result。
  // 发言不够时不调后端，直接给提示。返回 boolean 方便调用方（横幅）据此收起自己。
  async function runAssess(): Promise<boolean> {
    if (running.value) return false
    if (!canAssess.value) {
      error.value = '先跟小梅聊几句（3 句以上）再测哦'
      return false
    }
    running.value = true
    error.value = null
    try {
      const r = await assess(_messages.value)
      _setHskLevel(r.hsk_level) // ★ 唯一写档口径：下拉与后续请求都随之同步
      result.value = r
      return true
    } catch {
      error.value = 'レベル判定に失敗しました。少し待ってからもう一度お試しください。'
      return false
    } finally {
      running.value = false
    }
  }

  // 关掉/清掉当前提示（用户点「知道了」或重新触发前）。
  function dismiss() {
    error.value = null
  }

  return { running, result, error, userMessageCount, canAssess, wire, runAssess, dismiss }
}
