// 对话状态 composable：管理消息列表、输入框、loading/error，以及场景脚本模式。
// 传输细节（fetch + SSE 解析）下沉到 @/api/chatApi，这里只关心「状态」。
//
// M1：支持「场景脚本模式」——带 script_id，由小梅按脚本扮演角色、主动开场。
// M3.1：beat 指针由这里持有（后端无状态）——startScript 归零、detect 判定完成就 +1、
//       随两个请求往返；外加用户自报的 HSK 档位（localStorage 持久化）。

import { ref } from 'vue'
import { streamChat } from '@/api/chatApi'
import { detectErrors } from '@/api/errorApi'
import { getHskLevel, setHskLevel as persistHskLevel } from '@/lib/hskLevel'
import type { ChatMessage, ErrorRecord } from '@/types'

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

  // 顶部栏的 HSK 下拉改动时调用：更新状态 + 持久化，下一次请求即生效。
  function setHskLevel(level: number | null) {
    hskLevel.value = level
    persistHskLevel(level)
  }

  // 核心：把一组 payload 发给后端，并把流式回复逐字填进新的助手气泡。
  // payload 不一定等于界面上的 messages（开场种子消息只进 payload、不显示）。
  async function runStream(payload: ChatMessage[]) {
    messages.value.push({ role: 'assistant', content: '' })
    const idx = messages.value.length - 1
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
        },
      })
    } catch (e) {
      // 请求整体失败（后端没起、网络断等）：同样只进独立 error 状态（App.vue 的错误横幅），
      // **不写进 assistant 气泡**——以前写进气泡的报错文案会随下一轮历史回灌给 LLM。
      error.value = `${e instanceof Error ? e.message : String(e)}（检查：后端起了吗？.env 里填 API Key 了吗？）`
      // 一个字都没收到的空气泡没有存在意义，删掉（只删末尾这条，前面消息下标不受影响）。
      if (messages.value[idx].content === '') messages.value.splice(idx, 1)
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
        if (beatCompleted === true && beatIndex.value !== null) beatIndex.value += 1
      })
      .catch(() => {
        /* 识别失败不影响对话，静默忽略 */
      })

    await runStream(payload)
  }

  // 开始一个场景脚本：清空会话、记下 script_id、beat 指针归零，再发一条「不显示的
  // 开场种子消息」触发小梅按脚本第 1 个节点主动开场
  // （否则没有 user 消息，模型不知道该不该先说话）。
  async function startScript(id: string) {
    if (isLoading.value) return
    scriptId.value = id
    beatIndex.value = 0 // M3.1：从第 1 个节点（下标 0）开始
    messages.value = []
    errorsByIndex.value = {} // 换场景清空旧的纠错卡
    const seed: ChatMessage[] = [{ role: 'user', content: '（请开始这个场景，按你的角色主动开场。）' }]
    await runStream(seed)
  }

  // 退出场景，回到自由聊天。
  function exitScript() {
    scriptId.value = null
    beatIndex.value = null // 指针一并清掉，自由聊天不带
    messages.value = []
    errorsByIndex.value = {}
    error.value = null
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
    send,
    startScript,
    exitScript,
    setHskLevel,
  }
}
