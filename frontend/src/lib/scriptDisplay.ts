// 场景显示 helper：把脚本的用户可见字段按当前 UI 语言取值——日语界面且有日语版就显示日语，
// 否则回退中文（缺 _ja 的老自定义脚本也稳）。读 i18n 的 locale，在 computed/模板里用即随切换响应。
// LLM 侧字段（ai_prompt/expect/branches/success 等）不经过这里——那些永远用中文喂小梅。
import { locale } from '@/lib/i18n'
import type { Beat, Script } from '@/types'

const jaOn = () => locale.value === 'ja'

export const dispTitle = (s: Script): string => (jaOn() && s.title_ja ? s.title_ja : s.title)
export const dispGoal = (s: Script): string => (jaOn() && s.goal_ja ? s.goal_ja : s.goal)
export const dispRoles = (s: Script): string => (jaOn() && s.roles_ja ? s.roles_ja : s.roles)
export const dispGoals = (s: Script): string[] =>
  jaOn() && s.goals_ja?.length ? s.goals_ja : s.goals
export const dispIntent = (b: Beat): string => (jaOn() && b.intent_ja ? b.intent_ja : b.intent)
