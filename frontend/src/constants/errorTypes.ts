import type { BadgeTone } from '@/components/base/BaseBadge.vue'
import type { ErrorType, MasteryState } from '@/types'

// 错误类型的中文显示名（纠错卡上的标签）。
export const ERROR_TYPE_LABELS: Record<ErrorType, string> = {
  tone: '声调',
  vocab: '词汇',
  false_friend: '同形異義語',
  grammar: '语法',
  usage: '语用',
}

// 每种错误类型对应的纸标签色调（M4.4 Step 5：daisyUI badge 类退役，改 BaseBadge 的 tone）。
// 配色语义沿用旧 kissaten 主题：声调=信息蓝、词汇=砖红、同形異義語=警示、语法/语用=蜂蜜黄。
export const ERROR_TYPE_TONE: Record<ErrorType, BadgeTone> = {
  tone: 'info',
  vocab: 'brick',
  false_friend: 'warn',
  grammar: 'honey',
  usage: 'honey',
}

// ── SRS 掌握度（M3 弱点面板）────────────────────────────────────────
// 分组展示的顺序：越"欠火候"的越靠前。
export const MASTERY_ORDER: MasteryState[] = ['to_review', 'learning', 'mastered']

export const MASTERY_LABELS: Record<MasteryState, string> = {
  to_review: '待复习',
  learning: '巩固中',
  mastered: '已掌握',
}

// 掌握度对应的纸标签色调：待复习最醒目（蜂蜜黄警示）、已掌握最平静（柔和绿）。
export const MASTERY_TONE: Record<MasteryState, BadgeTone> = {
  to_review: 'honey',
  learning: 'info',
  mastered: 'ok',
}
