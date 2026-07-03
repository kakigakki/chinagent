import type { ErrorType, MasteryState } from '@/types'

// 错误类型的中文显示名（纠错卡上的标签）。
export const ERROR_TYPE_LABELS: Record<ErrorType, string> = {
  tone: '声调',
  vocab: '词汇',
  false_friend: '同形異義語',
  grammar: '语法',
  usage: '语用',
}

// 每种错误类型对应的 daisyUI 徽章配色。
export const ERROR_TYPE_BADGE: Record<ErrorType, string> = {
  tone: 'badge-info',
  vocab: 'badge-secondary',
  false_friend: 'badge-error',
  grammar: 'badge-warning',
  usage: 'badge-accent',
}

// ── SRS 掌握度（M3 弱点面板）────────────────────────────────────────
// 分组展示的顺序：越"欠火候"的越靠前。
export const MASTERY_ORDER: MasteryState[] = ['to_review', 'learning', 'mastered']

export const MASTERY_LABELS: Record<MasteryState, string> = {
  to_review: '待复习',
  learning: '巩固中',
  mastered: '已掌握',
}

// 掌握度对应的徽章配色：待复习最醒目（警示）、已掌握最平静（成功）。
export const MASTERY_BADGE: Record<MasteryState, string> = {
  to_review: 'badge-warning',
  learning: 'badge-info',
  mastered: 'badge-success',
}
