import type { ScriptCategory } from '@/types'

// 脚本分类的中文显示名（场景选择面板分组用）。
export const CATEGORY_LABELS: Record<ScriptCategory, string> = {
  business: '💼 商务',
  daily: '☕ 日常',
  travel: '🧳 旅游',
  social: '🗣️ 社交',
  interest: '💡 兴趣',
  custom: '✏️ 自定义',
}

// 分类的绘本图标（M4.4 Step 3：场景卡片左侧的大号 emoji——立绘同款的"可爱兜底"思路）。
export const CATEGORY_EMOJI: Record<ScriptCategory, string> = {
  business: '💼',
  daily: '☕',
  travel: '🧳',
  social: '🗣️',
  interest: '💡',
  custom: '✏️',
}
