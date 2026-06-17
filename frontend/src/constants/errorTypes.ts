import type { ErrorType } from '@/types'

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
