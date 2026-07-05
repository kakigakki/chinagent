// 翻卡复习模式状态（M4.7 二期 B）——模块级单例（同 useAssess 的思路）。
// 一场复习是一段聚焦的独立流程：intro 选量 → quiz 逐张翻卡答题 → done 集章庆祝。
// 全程只在本单例状态里流转，绝不写进 messages（不污染对话）。
import { computed, ref } from 'vue'
import { fetchReviewSummary, gradeReview, startReview } from '@/api/reviewApi'
import { fanfare, stamp } from '@/lib/sfx'
import type { GradeResult, ReviewCard, ReviewSize, ReviewSummary } from '@/types'

// 浮层开关 + 阶段。
const active = ref(false)
const stage = ref<'intro' | 'quiz' | 'done'>('intro')
// 发牌中（intro → quiz 之间转圈）。
const loading = ref(false)
// 判分中（禁用作答框 / 提交按钮转圈）。
const running = ref(false)
// 错误提示（发牌 / 判分失败，可重试）。
const error = ref<string | null>(null)
// 整叠卡 + 当前下标。
const deck = ref<ReviewCard[]>([])
const index = ref(0)
// 当前卡的判分结果（null = 还没答）；答完置位，驱动盖章 / 反馈显示。
const lastResult = ref<GradeResult | null>(null)
// 用户对当前卡的作答回显（卡上显示「你：…」，答完连同判分一起看，下一张清）。
const lastAnswer = ref('')
// 到期数（intro 展示 + 顶栏徽章）。
const summary = ref<ReviewSummary | null>(null)
// 本场答对张数（集章数）。
const correctCount = ref(0)

// 当前卡；答没答；进度。
const current = computed<ReviewCard | null>(() => deck.value[index.value] ?? null)
const answered = computed(() => lastResult.value !== null)
const total = computed(() => deck.value.length)

function reset() {
  stage.value = 'intro'
  loading.value = false
  running.value = false
  error.value = null
  deck.value = []
  index.value = 0
  lastResult.value = null
  lastAnswer.value = ''
  correctCount.value = 0
}

export function useReview() {
  // 拉到期数（进页面 / 每场复习后刷新，供顶栏徽章 + intro 展示）。失败静默（徽章隐）。
  async function loadSummary() {
    try {
      summary.value = await fetchReviewSummary()
    } catch {
      summary.value = null
    }
  }

  // 打开复习浮层（→ intro）。同时刷新一次到期数。
  function open() {
    reset()
    active.value = true
    loadSummary()
  }

  // 选定复习量 → 发牌 → 进 quiz。空叠（到期项恰好清空）→ 直接 done。
  async function start(size: ReviewSize) {
    if (loading.value) return
    loading.value = true
    error.value = null
    try {
      const cards = await startReview(size)
      deck.value = cards
      index.value = 0
      correctCount.value = 0
      lastResult.value = null
      stage.value = cards.length ? 'quiz' : 'done'
    } catch {
      error.value = '復習問題の生成に失敗しました。少し待ってからもう一度お試しください。'
    } finally {
      loading.value = false
    }
  }

  // 提交当前卡的作答 → 判分。对 → 盖章音效 + 集章 +1；错 → 显示反馈。失败可重试（lastResult 不置）。
  async function submit(answer: string) {
    const a = answer.trim()
    if (running.value || answered.value || !current.value || !a) return
    lastAnswer.value = a // 卡上回显「你：a」，和判分一起看
    running.value = true
    error.value = null
    try {
      const result = await gradeReview(current.value, a)
      lastResult.value = result
      if (result.correct) {
        correctCount.value += 1
        stamp() // 盖章「啪」（音效关 / autoplay 拦截时静默）
      }
    } catch {
      error.value = '判定に失敗しました。もう一度お試しください。'
    } finally {
      running.value = false
    }
  }

  // 下一张（或收尾）：清当前判分/回显 → 末张则进 done（放通关音效），否则 index++。
  function next() {
    lastResult.value = null
    lastAnswer.value = ''
    if (index.value + 1 >= deck.value.length) {
      stage.value = 'done'
      fanfare() // 集章完成的胜利音
    } else {
      index.value += 1
    }
  }

  // 关闭浮层并清空。
  function close() {
    active.value = false
    reset()
  }

  // Debug：塞 count 张假牌直接进 quiz（供 Debug 菜单预览不同牌叠厚度/翻卡/盖章/飞卡，不打后端）。
  function loadDebugDeck(count = 2) {
    reset()
    deck.value = Array.from({ length: Math.max(1, count) }, (_, i) =>
      i % 2 === 0
        ? {
            kind: 'error' as const,
            ref: `debug-e${i}`,
            question: `（调试 ${i + 1}）用「了」说一句你昨天做的事吧～`,
            original: '我昨天去公园',
            correction: '我昨天去了公园',
            explanation: '（调试）過去の完了は「了」を動詞の後ろに。',
            error_type: 'grammar',
          }
        : {
            kind: 'vocab' as const,
            ref: `散步${i}`,
            question: `（调试 ${i + 1}）用「散步」造一个句子吧～`,
            word: '散步',
            pinyin: 'sàn bù',
            meaning_ja: '散歩する',
          },
    )
    index.value = 0
    stage.value = 'quiz'
    active.value = true
  }

  return {
    active,
    stage,
    loading,
    running,
    error,
    deck,
    index,
    lastResult,
    lastAnswer,
    summary,
    correctCount,
    current,
    answered,
    total,
    loadSummary,
    open,
    start,
    submit,
    next,
    close,
    loadDebugDeck,
  }
}
