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

// 朗读前剥掉"非语音字符"（07-04）：emoji 会被 TTS 念出来（"笑脸"之类），很出戏。
// \p{Extended_Pictographic} 是 Unicode 属性=所有象形表情；再补变体选择符/零宽连接符
// （组合 emoji 的胶水字符）和区域指示符（国旗对）。顺带把剥完留下的连续空格收拢。
// 额外收益：缓存键归一——「你好😄」和「你好✨」都变成「你好」，命中同一条缓存。
const NON_SPEECH = /[\p{Extended_Pictographic}\u{FE00}-\u{FE0F}\u{200D}\u{1F1E6}-\u{1F1FF}]/gu
function stripNonSpeech(text: string): string {
  return text.replace(NON_SPEECH, '').replace(/ {2,}/g, ' ').trim()
}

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

// 取某句话的 mp3 objectURL（带模块级缓存）。/tts 失败会抛错，兜底策略由调用方决定
// ——speak 和 speakAwaitStart 对失败的处理不同，所以这层只管取、不管兜。
async function getAudioUrl(t: string): Promise<string> {
  let url = urlCache.get(t)
  if (!url) {
    const blob = await fetchTtsBlob(t)
    url = URL.createObjectURL(blob)
    urlCache.set(t, url)
  }
  return url
}

async function speak(text: string) {
  const t = stripNonSpeech(text)
  if (!t) return // 剥完全是表情（纯 emoji 消息）→ 没有可念的，静默跳过
  stop() // 单播：播新的先停旧的
  speaking.value = t
  try {
    const url = await getAudioUrl(t)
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

// 自动朗读专用入口（07-04「音声同步显示」）：返回的 Promise resolve 的时机
// = 「文字可以显示了」——调用方（useChat）await 它之后再 reveal 隐藏的气泡。
// 与 speak() 的差异在两处 fallback 决策：
// - /tts 请求失败 → 立刻 resolve（文字不当人质），随后走浏览器 speechSynthesis
//   兜底出声（utterance 的开始时机不苛求与文字同步）；
// - audio.play() 被浏览器 autoplay 策略拒绝（用户尚未与页面交互）→ resolve 并
//   **静默放弃**本次朗读——speechSynthesis 多半同样被策略拦住，且此时文字已
//   显示，用户可手动点 🔊，不弹错误。
// 所有路径都 resolve、绝不 reject：调用方无需分支，await 完统一 reveal 即可。
async function speakAwaitStart(text: string): Promise<void> {
  const t = stripNonSpeech(text)
  if (!t) return // 纯表情消息：没有可念的，立刻 resolve（文字直接显示）
  stop() // 单播：与 speak 同规则
  speaking.value = t
  let url: string
  try {
    url = await getAudioUrl(t)
  } catch {
    // /tts 不可用：resolve 让文字先出来；还轮到自己播的话（没被顶掉）浏览器兜底。
    if (speaking.value === t) speakWithBrowser(t)
    return
  }
  // fetch 等待期间被顶掉/停掉（用户点了别的 🔊、切场景时 stop()）→ 放弃播放，直接 resolve。
  if (speaking.value !== t) return
  const audio = new Audio(url)
  currentAudio = audio
  audio.onended = () => {
    if (speaking.value === t) speaking.value = null
  }
  try {
    // play() resolve 的瞬间 = 音频真正开始出声 = 文字该亮出来的那一刻。
    await audio.play()
  } catch {
    // autoplay 被拒：静默放弃这次自动朗读，清掉播放状态（防御性：别让 stop() 去 pause 死对象）。
    if (currentAudio === audio) currentAudio = null
    if (speaking.value === t) speaking.value = null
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
  return { speaking, speak, speakAwaitStart, stop }
}
