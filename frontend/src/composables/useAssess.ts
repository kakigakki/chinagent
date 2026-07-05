// 水平测评状态（M5 Part C 重做）——模块级单例（同 lib/prefs 的思路）。
// 「onboarding 邀请」和「⚙/☰ 里的测评入口」两处都触发同一段自适应诊断问答、共享同一
// 份状态，所以把状态与动作收进一个单例 composable，而不是层层 props/emits 传。
//
// 形态：小梅主动逐题提问，用户逐题作答；每回合把整段 Q&A 发给后端 → 出下一题或定档。
// 诊断只在浮层内部状态里流转——展示层字段绝不写进任何 messages / payload（不污染对话）。
//
// wire()：App.vue 装配时只注入 setHskLevel（结果**必须走 setHskLevel** 让下拉/请求同步）。
import { ref } from 'vue'
import { assessTurn, type QAPair } from '@/api/assessApi'

// 档位写入口（wire 之前为占位，避免未装配时崩）。
let _setHskLevel: (level: number | null) => void = () => {}

// 浮层开关（true = 诊断浮层可见）。
const active = ref(false)
// 请求进行中（禁用输入 / 按钮转圈）。
const running = ref(false)
// 最近一次的错误提示（内联展示日语错误）；null = 无错。
const error = ref<string | null>(null)
// 已问答历史（发给后端的整包；也是重试的依据）。
const qa = ref<QAPair[]>([])
// 当前待答的题（小梅的下一题）；定档后置 null。
const question = ref<string | null>(null)
// 第几题（从 1 计，进度显示用）。
const index = ref(0)
// 定档结果（HSK 档位 + 日语理由）；null = 还没出结果。
const result = ref<{ hsk_level: number; reason: string } | null>(null)
// 用户对当前题的作答回显（提交后卡上显示「你：…」，等下一题到来才清）——不然自己发的看不见、很虚。
const lastAnswer = ref('')

// 把某回合返回落进状态：done → 存 result 并清 question；否则填下一题、index++。
function applyTurn(turn: Awaited<ReturnType<typeof assessTurn>>) {
  if (turn.done && turn.hsk_level != null && turn.reason != null) {
    result.value = { hsk_level: turn.hsk_level, reason: turn.reason }
    question.value = null
  } else {
    question.value = turn.question
    index.value += 1
    lastAnswer.value = '' // 新题到来，清掉上一题的作答回显
  }
}

export function useAssess() {
  // App.vue 装配时调用一次：把真正的 setHskLevel 接上（覆盖占位）。
  function wire(setHskLevel: (level: number | null) => void) {
    _setHskLevel = setHskLevel
  }

  // 发起诊断：清空状态 → 打开浮层 → 请求开场（空 qa）→ 填首题。
  async function start() {
    qa.value = []
    question.value = null
    index.value = 0
    result.value = null
    error.value = null
    lastAnswer.value = ''
    active.value = true
    running.value = true
    try {
      applyTurn(await assessTurn([])) // 空 qa → 后端返回第 1 题，index 从 0→1
    } catch {
      error.value = 'レベル診断を開始できませんでした。少し待ってからもう一度お試しください。'
    } finally {
      running.value = false
    }
  }

  // 提交一题的答案：把 {当前 question, answer} 推进 qa → 请求下一回合。
  // 空答案不提交；running 时忽略。出错则把刚 push 的那条 pop 掉（保持 qa 与已答一致，
  // 让用户可原样重试），并保留 error。
  async function submit(answer: string) {
    if (running.value) return
    const a = answer.trim()
    if (!a || question.value === null) return
    qa.value.push({ question: question.value, answer: a })
    lastAnswer.value = a // 卡上回显「你：a」，直到下一题到来
    running.value = true
    error.value = null
    try {
      applyTurn(await assessTurn(qa.value))
    } catch {
      qa.value.pop() // 回滚这条，重试时不会重复累计
      error.value = '回答の送信に失敗しました。少し待ってからもう一度お試しください。'
    } finally {
      running.value = false
    }
  }

  // 出错后重试：用当前 qa 原样重发（qa 已回滚到出错前的一致状态）。
  async function retry() {
    if (running.value) return
    running.value = true
    error.value = null
    try {
      applyTurn(await assessTurn(qa.value))
    } catch {
      error.value = '再試行に失敗しました。少し待ってからもう一度お試しください。'
    } finally {
      running.value = false
    }
  }

  // 采纳结果：把定档写进 hskLevel（唯一写档口径，下拉与后续请求随之同步）→ 关浮层。
  function apply() {
    if (result.value) _setHskLevel(result.value.hsk_level)
    close()
  }

  // Debug：预览「定档揭晓」——先亮一张假题卡，~0.6s 后翻成结果，
  // 让 AssessView 的 watch(result) 自然触发 chime + 弹入 + 小彩带（和真实揭晓同一路径）。
  function loadDebugResult() {
    error.value = null
    result.value = null
    running.value = false
    question.value = '（调试）これは診断プレビューです'
    index.value = 1
    active.value = true
    window.setTimeout(() => {
      question.value = null
      result.value = {
        hsk_level: 4,
        reason: '（调试）自然に受け答えでき、複文も使えています。HSK4 くらいと見ました。',
      }
    }, 600)
  }

  // 关掉浮层并清状态（跳过测评 / 采纳后 / 出错关闭都走这里）。
  function close() {
    active.value = false
    error.value = null
    running.value = false
    qa.value = []
    question.value = null
    index.value = 0
    result.value = null
    lastAnswer.value = ''
  }

  return {
    active,
    running,
    error,
    qa,
    question,
    index,
    result,
    lastAnswer,
    wire,
    start,
    submit,
    retry,
    apply,
    close,
    loadDebugResult,
  }
}
