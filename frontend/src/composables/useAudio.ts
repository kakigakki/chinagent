// 朗读 composable（M3.5）：speak(text) 播放一句中文，全局同一时刻只播一个。
//
// 播放策略（按优先级）：
// 1. POST /tts 拿 mp3 blob → new Audio() 播放（音质好，服务端还有 LRU 缓存）。
//    blob 的 objectURL 按文本缓存在模块级 Map——同一句话第二次点连后端都不用打。
// 2. /tts 失败（后端没起 / 无 key / 合成 502）→ 浏览器内置 speechSynthesis 兜底
//    （zh-CN 音色；机器味重但不会"点了没反应"）。
//
// 状态（speaking / currentAudio / 缓存）全放**模块作用域** = 全局单例：
// 任何组件调 speak() 都会先停掉别处正在播的——不会出现两条消息同时出声。
import { ref } from 'vue'
import { fetchTtsBlob } from '@/api/speechApi'

// 文本 → objectURL 的缓存。objectURL 一直持有（不 revoke）：条数 = 会话里点过的句子数，
// 单页面应用生命周期内可控，换来"重复播放零请求"。
const urlCache = new Map<string, string>()
// 当前正在播的 <audio> 元素（模块级 = 全局唯一），播新的先停它。
let currentAudio: HTMLAudioElement | null = null
// 正在朗读的文本（null = 没在播）。按钮用它显示"播放中"状态：speaking === 自己的文本。
const speaking = ref<string | null>(null)

// 停掉当前一切声音（audio 元素 + speechSynthesis 队列）。
function stop() {
  if (currentAudio) {
    currentAudio.pause()
    currentAudio = null
  }
  // speechSynthesis 未必存在（老浏览器/SSR），防御一下。
  if ('speechSynthesis' in window) window.speechSynthesis.cancel()
  speaking.value = null
}

async function speak(text: string) {
  const t = text.trim()
  if (!t) return
  stop() // 单播：播新的先停旧的
  speaking.value = t
  try {
    let url = urlCache.get(t)
    if (!url) {
      const blob = await fetchTtsBlob(t)
      url = URL.createObjectURL(blob)
      urlCache.set(t, url)
    }
    // fetch 是异步的：等待期间用户可能又点了别的（speaking 已被改）→ 放弃本次播放。
    if (speaking.value !== t) return
    const audio = new Audio(url)
    currentAudio = audio
    // 播完把状态清掉（仅当没被后来者顶掉时——顶掉的话 speaking 已是别人的文本）。
    audio.onended = () => {
      if (speaking.value === t) speaking.value = null
    }
    await audio.play()
  } catch {
    // /tts 不可用（后端没起 / 502）或播放失败 → 浏览器 TTS 兜底。
    // 同样要防"等待期间被顶掉"：只有自己还是当前朗读对象时才兜底出声。
    if (speaking.value === t) speakWithBrowser(t)
  }
}

// 兜底：浏览器内置 speechSynthesis。
function speakWithBrowser(text: string) {
  if (!('speechSynthesis' in window)) {
    speaking.value = null // 连兜底都没有：静默放弃，别抛错打断界面
    return
  }
  const utterance = new SpeechSynthesisUtterance(text)
  utterance.lang = 'zh-CN' // 提示浏览器按中文选音色/断句
  // 尽力挑一个中文音色；没有 zh 音色就不指定（浏览器用默认音色念，聊胜于无，不抛错）。
  const zhVoice = window.speechSynthesis.getVoices().find((v) => v.lang.startsWith('zh'))
  if (zhVoice) utterance.voice = zhVoice
  utterance.onend = () => {
    if (speaking.value === text) speaking.value = null
  }
  window.speechSynthesis.speak(utterance)
}

export function useAudio() {
  return { speaking, speak, stop }
}
