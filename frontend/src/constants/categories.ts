import type { ScriptCategory } from '@/types'

// 脚本分类的中文显示名（场景选择面板分组用）。
export const CATEGORY_LABELS: Record<ScriptCategory, string> = {
  business: '🟦 商务',
  daily: '🟩 日常',
  travel: '🟧 旅游',
  custom: '⚙️ 自定义',
}
