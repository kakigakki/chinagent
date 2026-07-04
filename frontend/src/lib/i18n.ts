// 轻量 i18n（零依赖，自造）：面向日本用户，默认日语，可切中文。
//
// - locale：响应式当前语言（'ja' | 'zh'），初值读 localStorage、缺省 'ja'。
// - t(key, params?)：按点路径查 message 表 + 简单 {param} 插值；查不到返回 key 本身（开发期缺漏信号）。
//   在模板 render 中调用会读 locale.value → Vue 追踪依赖 → 切语言即时重渲染（无需额外订阅）。
// - setLocale：切换 + 持久化 + 同步 <html lang>。
//
// 边界：只本地化 UI 外壳。小梅的中文对话 / 拼音 / 错题日语解释 / 译文都不经过这里。
import { ref } from 'vue'
import ja from '@/i18n/ja'
import zh from '@/i18n/zh'

export type Locale = 'ja' | 'zh'

const MESSAGES: Record<Locale, Record<string, unknown>> = { ja, zh }
const STORAGE_KEY = 'chinagent_locale'

const saved = localStorage.getItem(STORAGE_KEY)
// 默认日语：只有显式存过 'zh' 才用中文，其余（含首次访问）一律 ja。
export const locale = ref<Locale>(saved === 'zh' ? 'zh' : 'ja')

// 初始化 <html lang>（顶层执行一次；setLocale 之后每次切换也会同步）。
document.documentElement.lang = locale.value

export function setLocale(l: Locale) {
  locale.value = l
  localStorage.setItem(STORAGE_KEY, l)
  document.documentElement.lang = l
}

// 点路径查表：'script.pickerTitle' → MESSAGES[locale].script.pickerTitle。
// 查不到（拼错 / 未补）返回 key 原样，界面上一眼看出缺哪条。
export function t(key: string, params?: Record<string, string | number>): string {
  const raw = key
    .split('.')
    .reduce<unknown>((o, k) => (o as Record<string, unknown> | undefined)?.[k], MESSAGES[locale.value])
  if (typeof raw !== 'string') return key
  if (!params) return raw
  return raw.replace(/\{(\w+)\}/g, (_, p: string) => String(params[p] ?? `{${p}}`))
}
