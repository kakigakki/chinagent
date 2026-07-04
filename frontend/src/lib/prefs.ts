// 用户偏好开关（M3.5）：拼音标注 / 自动朗读；M4.4 加音效开关。
// hskLevel.ts 的思路（localStorage 持久化）+ 一点升级：这两个开关被多个组件同时用
// （ChatHeader 里改、MessageBubble/ErrorCard/App 里读），所以直接导出**模块级 ref**
// 当全局单例状态——比层层 props/emits 传递简单得多；改动走 setter 顺带写回 localStorage。
import { ref } from 'vue'

const KEY_PINYIN = 'chinagent_pinyin_on'
const KEY_AUTO_READ = 'chinagent_auto_read'
const KEY_SFX = 'chinagent_sfx_on'

// localStorage 只能存字符串：用 '1' 表示开、'0' 表示关。
// 关键区分：「没存过（null）」用默认值；「存过」严格按存的值来——
// 用户手动关过 autoRead（存了 '0'）的选择必须被尊重，不能被新默认值覆盖。
function load(key: string, defaultValue: boolean): boolean {
  const raw = localStorage.getItem(key)
  if (raw === null) return defaultValue // 没存过 → 用默认
  return raw === '1'
}

function persist(key: string, value: boolean) {
  localStorage.setItem(key, value ? '1' : '0')
}

// 拼音标注开关：开 → 小梅消息与纠错卡"正确说法"用 <ruby> 注音显示。默认关。
export const pinyinOn = ref(load(KEY_PINYIN, false))
// 自动朗读开关：开 → 小梅回复流式结束后自动朗读，且流式期间隐藏文字、
// 音频开始的瞬间才显示（真人说话感）。默认开（07-04 起）；已存偏好者不受影响。
export const autoRead = ref(load(KEY_AUTO_READ, true))

export function setPinyinOn(value: boolean) {
  pinyinOn.value = value
  persist(KEY_PINYIN, value)
}

export function setAutoRead(value: boolean) {
  autoRead.value = value
  persist(KEY_AUTO_READ, value)
}

// 音效开关（M4.4，Q14）：开 → 便签「啵」/ beat 通过「叮」/ 场景开场「唰」三处卡通拟音。
// 默认开。检查点集中在 lib/sfx.ts 的 ensure() 里——三个触发点直接调 pop/ding/page 即可。
export const sfxOn = ref(load(KEY_SFX, true))

export function setSfxOn(value: boolean) {
  sfxOn.value = value
  persist(KEY_SFX, value)
}
