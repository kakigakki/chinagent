// 对话状态 composable：管理消息列表、输入框、loading/error，以及场景脚本模式。
// 传输细节（fetch + SSE 解析）下沉到 @/api/chatApi，这里只关心「状态」。
//
// M1：支持「场景脚本模式」——带 script_id，由小梅按脚本扮演角色、主动开场。
// M3.1：beat 指针由这里持有（后端无状态）——startScript 归零、detect 判定完成就 +1、
//       随两个请求往返；外加用户自报的 HSK 档位（localStorage 持久化）。
// 07-04：自动朗读的「音声同步显示」——autoRead 开着时新气泡先 hidden（显示打字指示器），
//        流式结束拉 TTS，音频真正响起的瞬间才 reveal 全文。触发点从 App.vue 的
//        watch(isLoading) 迁到这里：需要拿到具体消息对象和精确时机，watch 隔靴搔痒。

import { ref, watch } from 'vue'
import { t } from '@/lib/i18n'
import { streamChat } from '@/api/chatApi'
import { detectErrors } from '@/api/errorApi'
import { checkGoals, completeScript } from '@/api/scriptApi'
import { checkVocabUsage } from '@/api/vocabApi'
import { useAudio } from '@/composables/useAudio'
import { getHskLevel, setHskLevel as persistHskLevel } from '@/lib/hskLevel'
import { autoRead } from '@/lib/prefs'
// M4.4 音效（design §11）：beat 通过「叮」/ 场景开场「唰」。纯附加的出声副作用——
// 不改本文件既有的任何状态语义（sfxOn 关 / autoplay 拦截时 sfx 内部静默跳过）。
import { ding, fanfare, page } from '@/lib/sfx'
import type { ChatMessage, ErrorRecord } from '@/types'

// 脚本闯关庆祝的数据（通关时置位，驱动全屏庆祝浮层）。
export interface Celebration {
  scriptId: string
  title: string
  goals: string[]
}

// [DONE] 之后等 TTS 的保险丝：超过这个时长音频还没响，就先把文字亮出来
// （音频到了再响，不同步就不同步了）——文字绝不被扣成人质。
const REVEAL_FUSE_MS = 8000

export function useChat() {
  const messages = ref<ChatMessage[]>([])
  const input = ref('')
  const isLoading = ref(false)
  const error = ref<string | null>(null)
  // 当前场景脚本 id：null = 自由聊天；有值 = 脚本模式（随请求发给后端）。
  const scriptId = ref<string | null>(null)
  // M3.1：场景 beat 指针（第几个节点，从 0 起）。null = 自由聊天。
  // 前端是指针的唯一持有者：后端不存会话状态，指针随每次请求发过去、按 detect 的判定推进。
  const beatIndex = ref<number | null>(null)
  // M3.1：用户自报 HSK 档位（1~6 或 null）。初值从 localStorage 恢复，改动时写回。
  const hskLevel = ref<number | null>(getHskLevel())
  // M2：每条用户消息识别到的错误，按「用户消息在 messages 里的下标」存。
  // 例：errorsByIndex[3] = 第 3 条消息（某条用户发言）的纠错卡数据。
  const errorsByIndex = ref<Record<number, ErrorRecord[]>>({})

  // ── 脚本闯关：目标清单 + 通关（beat 状态机之外的并行用户可见层）──────────
  // 当前脚本的目标清单（用户可见小目标）；自由聊天为空。
  const goals = ref<string[]>([])
  // 各目标是否已达成，与 goals 顺序对齐。**单调递增**（判官抖动不回退，见 send）。
  const goalsMet = ref<boolean[]>([])
  // 当前脚本标题（庆祝浮层展示用）。
  const scriptTitle = ref('')
  // 通关庆祝：全目标达成时置位一次（闸门），驱动 ScriptCelebration 全屏浮层；null = 无。
  const celebration = ref<Celebration | null>(null)
  // 已通关态：点「继续」关掉浮层后**留在场景复习**中（true = 输入禁用 + 显示结算卡 + 舞台 happy）。
  // 直到点「回到主界面」（backToMain）才真正退出。未通关时恒 false。
  const cleared = ref(false)

  // 朗读能力（模块级单例）：speakAwaitStart 给「音声同步显示」用，
  // speak 给「开关是流式中途才打开的」旧行为兜底，stop 给切场景清场用。
  const { speak, speakAwaitStart, stop: stopAudio } = useAudio()

  // 顶部栏的 HSK 下拉改动时调用：更新状态 + 持久化，下一次请求即生效。
  function setHskLevel(level: number | null) {
    hskLevel.value = level
    persistHskLevel(level)
  }

  // reveal 的**唯一出口**：把隐藏的气泡亮出来。幂等（已显示的再调无副作用）。
  // 收消息对象而非下标——catch 里可能 splice、切场景会整清 messages，下标会漂，
  // 对象引用不会（对旧对象 reveal 顶多空操作，绝不误伤新消息）。
  function reveal(msg: ChatMessage) {
    if (msg.hidden) msg.hidden = false
  }

  // fallback：等待期间用户把 autoRead 关掉 → 立即显示所有还藏着的气泡
  // （不管是流式中还是等 TTS 中，关开关 = 「我要看字」，马上给）。
  watch(autoRead, (on) => {
    if (!on) messages.value.forEach(reveal)
  })

  // 音声同步显示的收尾：拉 TTS → 音频真正开始播放的瞬间 reveal。
  // 不 await（调用方 fire-and-forget）：等待期不阻塞 isLoading / 输入框。
  // 保险丝：REVEAL_FUSE_MS 内音频没响就先亮文字；正常路径 reveal 时把保险丝拆掉。
  function autoSpeakThenReveal(msg: ChatMessage) {
    const fuse = setTimeout(() => reveal(msg), REVEAL_FUSE_MS)
    // speakAwaitStart 三种收尾（播放开始 / TTS 失败转浏览器兜底 / autoplay 被拒静默放弃）
    // 都 resolve，统一走 reveal；finally 双保险，确保保险丝一定被清。
    speakAwaitStart(msg.content).finally(() => {
      clearTimeout(fuse)
      reveal(msg)
    })
  }

  // 核心：把一组 payload 发给后端，并把流式回复逐字填进新的助手气泡。
  // payload 不一定等于界面上的 messages（开场种子消息只进 payload、不显示）。
  async function runStream(payload: ChatMessage[]) {
    // autoRead 开着 → 气泡先藏着（渲染打字指示器），content 照常累积；关着 → 打字机流式照旧。
    messages.value.push({ role: 'assistant', content: '', hidden: autoRead.value })
    const idx = messages.value.length - 1
    // ★ 必须从数组里**取回**这条消息再用：push 进响应式数组后，数组里存的是原对象，
    // 但只有通过 messages.value[idx] 读出来的**代理**上的修改才会触发重渲染。
    // 拿 push 前的原对象去 reveal（msg.hidden = false）= 改了数据、Vue 却收不到通知
    // → 三点动画永远不消失（07-04 实战 bug：声音响了文字不出，就是这一行的锅）。
    const msg = messages.value[idx]
    isLoading.value = true
    error.value = null

    try {
      await streamChat({
        messages: payload,
        scriptId: scriptId.value,
        beatIndex: beatIndex.value,
        hskLevel: hskLevel.value,
        onText: (chunk) => {
          messages.value[idx].content += chunk
        },
        // 流中途出错（后端 SSE error 事件 / 流被截断没收到 [DONE]）：只设置独立的
        // error 状态驱动 UI 提示，**不写进 assistant 气泡**——否则错误文案会作为
        // 对话历史回灌给 LLM，污染后续上下文。
        onError: (message) => {
          error.value = message
          reveal(msg) // fallback：出错了就别藏了，已收到的部分文字立即显示
        },
      })
      // 流式收尾（正常收到 [DONE]，onError 没触发）：自动朗读在这里接手。
      if (!error.value && msg.content) {
        if (msg.hidden && autoRead.value) {
          // 主路径：藏着 + 开关还开着 → 拉 TTS，音频响起瞬间 reveal（带 8 秒保险丝）。
          autoSpeakThenReveal(msg)
        } else if (!msg.hidden && autoRead.value) {
          // 开关是流式中途才打开的（气泡没藏、文字已可见）：维持旧行为直接朗读，无同步可言。
          speak(msg.content)
        } else {
          // 开关中途被关（watch 已 reveal，这里是幂等兜底）。
          reveal(msg)
        }
      } else {
        reveal(msg) // 空内容等边角：不管怎样都不许藏着
      }
    } catch (e) {
      // 请求整体失败（后端没起、网络断等）：同样只进独立 error 状态（App.vue 的错误横幅），
      // **不写进 assistant 气泡**——以前写进气泡的报错文案会随下一轮历史回灌给 LLM。
      error.value = `${e instanceof Error ? e.message : String(e)}${t('msg.backendDown')}`
      // 一个字都没收到的空气泡没有存在意义，删掉（只删末尾这条，前面消息下标不受影响）。
      if (messages.value[idx].content === '') messages.value.splice(idx, 1)
      // 收到一半的（比如流中途网络断了 read() 抛错）：立即显示已有部分，文字不当人质。
      else reveal(msg)
    } finally {
      isLoading.value = false
    }
  }

  // 用户手动发一句话。
  async function send() {
    const text = input.value.trim()
    if (!text || isLoading.value) return

    input.value = ''
    messages.value.push({ role: 'user', content: text })
    const userIdx = messages.value.length - 1 // 这条用户消息的下标，纠错卡挂到它名下
    // 请求体含「已完成」的会话历史，不含下面那条即将流式填充的空助手消息。
    const payload = messages.value.map((m) => ({ role: m.role, content: m.content }))

    // M2：错误识别和流式回复**并行**跑——不 await，不阻塞对话。识别完了再把卡片填进去。
    // M3.1：同一次调用顺带判定「当前节点完成了吗」——完成就把指针 +1。
    // 判定天然滞后一轮（本轮判定 → 下轮 prompt 才用到新指针），这是并行架构的代价与简单性来源。
    detectErrors({
      messages: payload,
      scriptId: scriptId.value,
      beatIndex: beatIndex.value,
      hskLevel: hskLevel.value,
    })
      .then(({ errors, beatCompleted }) => {
        if (errors.length) errorsByIndex.value[userIdx] = errors
        // 只认明确的 true（null = 无场景没判定）。不 clamp：指针越过最后一个节点
        // 就是「收尾模式」，语义由后端处理。响应回来时若已退出场景（beatIndex 变 null）则不动。
        if (beatCompleted === true && beatIndex.value !== null) {
          beatIndex.value += 1
          ding() // 「叮～」：一个 beat 通过的小庆祝（音效关/autoplay 拦截时静默）
        }
      })
      .catch(() => {
        /* 识别失败不影响对话，静默忽略 */
      })

    // 脚本闯关：与 detect 并排跑一个**独立 AI 判官**，判定各目标是否达成（不碰 detect）。
    // 单调 OR 进 goalsMet：已点亮的目标不因判官抖动回退。全达成首次 → 触发通关庆祝（闸门）。
    // 任何失败静默忽略——判定是锦上添花，绝不打断对话。
    if (scriptId.value && goals.value.length) {
      const sid = scriptId.value
      checkGoals(sid, payload)
        .then((met) => {
          // 切了场景 / 已通关就别再动了（响应回来时状态可能已变）。
          if (scriptId.value !== sid || celebration.value) return
          goalsMet.value = goals.value.map((_, i) => goalsMet.value[i] || met[i] === true)
          if (goalsMet.value.every(Boolean)) onScriptCleared(sid)
        })
        .catch(() => {
          /* 判定失败不影响对话，静默忽略 */
        })
    }

    // M4.7 二期 A：生词自动判定。**仅自由聊天**（生词注入本就只在自由聊天）与 detect 并排跑一个
    // 独立判官（不碰 detect）：判「这句自然且正确用上了哪些在学生词」→ 命中的词后端自动推进 SRS。
    // fire-and-forget、静默：推进在后端，前端无需反应（生词面板下次打开自然刷新）。无生词后端 cheap-exit。
    if (!scriptId.value) {
      checkVocabUsage(payload).catch(() => {
        /* 生词判定失败不影响对话，静默忽略 */
      })
    }

    await runStream(payload)
  }

  // 全目标达成：置庆祝闸门（驱动全屏庆祝浮层）+ 记一次通关（fire-and-forget）+ 大庆祝音效。
  // 只在 goalsMet 首次全 true 时被调一次（celebration 置位后 send 里的守卫挡住重复）。
  function onScriptCleared(sid: string) {
    celebration.value = { scriptId: sid, title: scriptTitle.value, goals: [...goals.value] }
    fanfare() // 通关的上行琶音（比 beat 的 ding 更隆重；音效关 / autoplay 拦截时静默）
    completeScript(sid).catch(() => {
      /* 记录失败不影响庆祝体验，静默忽略 */
    })
  }

  // 开始一个场景脚本：清空会话、记下 script_id、beat 指针归零，再发一条「不显示的
  // 开场种子消息」触发小梅按脚本第 1 个节点主动开场
  // （否则没有 user 消息，模型不知道该不该先说话）。
  async function startScript(id: string, scriptGoals: string[] = [], title = '') {
    if (isLoading.value) return
    scriptId.value = id
    beatIndex.value = 0 // M3.1：从第 1 个节点（下标 0）开始
    // 闯关目标清单归零：记下目标、全部未达成、清掉上一场的庆祝闸门（重玩可再次通关）。
    goals.value = scriptGoals
    goalsMet.value = scriptGoals.map(() => false)
    scriptTitle.value = title
    celebration.value = null
    cleared.value = false
    page() // 「唰」：翻开新场景的一页（点击触发的用户手势里——AudioContext 正好能唤醒）
    // 清场即 reveal 的等价操作：messages 整个清空，藏着的气泡（连同在途的 TTS 等待）
    // 一并消失，没有「文字被扣着」的残留。stopAudio 把 speaking 置空——旧场景在途的
    // TTS fetch 回来后会发现自己被顶掉（speaking !== 自己），放弃播放，不会串到新场景出声。
    stopAudio()
    messages.value = []
    errorsByIndex.value = {} // 换场景清空旧的纠错卡
    const seed: ChatMessage[] = [{ role: 'user', content: '（请开始这个场景，按你的角色主动开场。）' }]
    await runStream(seed)
  }

  // 退出场景，回到自由聊天。
  function exitScript() {
    scriptId.value = null
    beatIndex.value = null // 指针一并清掉，自由聊天不带
    // 闯关状态一并清空（庆祝浮层若还开着也关掉）。
    goals.value = []
    goalsMet.value = []
    scriptTitle.value = ''
    celebration.value = null
    cleared.value = false
    stopAudio() // 同 startScript：停掉声音 + 让在途的自动朗读自弃，不在自由聊天里突然出声
    messages.value = [] // 藏着的气泡随整表清空消失——切场景 = 立即「显示」的等价物
    errorsByIndex.value = {}
    error.value = null
  }

  // 通关庆祝「继续」：**只关庆祝浮层**，进入「已通关」态——留在场景（消息/舞台都不清），
  // 输入禁用、显示结算卡、舞台 happy。真正退出走「回到主界面」（backToMain）。
  function dismissCelebration() {
    celebration.value = null
    cleared.value = true
  }

  // 已通关态「回到主界面」：真正退出场景，清空回自由聊天。
  function backToMain() {
    exitScript()
  }

  return {
    messages,
    input,
    isLoading,
    error,
    scriptId,
    beatIndex,
    hskLevel,
    errorsByIndex,
    goals,
    goalsMet,
    scriptTitle,
    celebration,
    cleared,
    send,
    startScript,
    exitScript,
    dismissCelebration,
    backToMain,
    setHskLevel,
  }
}
