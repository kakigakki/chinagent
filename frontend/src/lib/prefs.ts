// 用户偏好开关（M3.5）：拼音标注 / 自动朗读。
// hskLevel.ts 的思路（localStorage 持久化）+ 一点升级：这两个开关被多个组件同时用
// （ChatHeader 里改、MessageBubble/ErrorCard/App 里读），所以直接导出**模块级 ref**
// 当全局单例状态——比层层 props/emits 传递简单得多；改动走 setter 顺带写回 localStorage。
import { ref } from 'vue'

const KEY_PINYIN = 'chinagent_pinyin_on'
const KEY_AUTO_READ = 'chinagent_auto_read'

// localStorage 只能存字符串：用 '1' 表示开；其它值（含没存过）都当关 —— 两个开关默认都是关。
function load(key: string): boolean {
  return localStorage.getItem(key) === '1'
}

function persist(key: string, value: boolean) {
  localStorage.setItem(key, value ? '1' : '0')
}

// 拼音标注开关：开 → 小梅消息与纠错卡"正确说法"用 <ruby> 注音显示。
export const pinyinOn = ref(load(KEY_PINYIN))
// 自动朗读开关：开 → 小梅回复流式结束后自动朗读（PRD 要求默认关，别吵到人）。
export const autoRead = ref(load(KEY_AUTO_READ))

export function setPinyinOn(value: boolean) {
  pinyinOn.value = value
  persist(KEY_PINYIN, value)
}

export function setAutoRead(value: boolean) {
  autoRead.value = value
  persist(KEY_AUTO_READ, value)
}
