// 前端的「对话核心」composable。
// 负责：把消息 POST 给后端，并「流式」读取 SSE 回复，逐字填进界面。
//
// 学到的 AI 应用工程技能（前端侧）：消费 streaming 响应、解析 SSE、
// 用响应式状态驱动打字机效果。

import { ref } from 'vue'

export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
}

// 后端地址（FastAPI 默认跑在 8000；后端已开启 CORS，所以可直接跨端口调）
const API_URL = 'http://127.0.0.1:8000/chat/stream'

export function useChat() {
  const messages = ref<ChatMessage[]>([])
  const input = ref('')
  const isLoading = ref(false)
  const error = ref<string | null>(null)

  async function send() {
    const text = input.value.trim()
    if (!text || isLoading.value) return

    error.value = null
    input.value = ''
    messages.value.push({ role: 'user', content: text })

    // 请求体只含「已完成」的消息，不含下面这条即将流式填充的空助手消息。
    const payload = messages.value.map((m) => ({ role: m.role, content: m.content }))

    // 先放一条空的助手消息占位，流式回复逐字往里填。
    messages.value.push({ role: 'assistant', content: '' })
    const idx = messages.value.length - 1
    isLoading.value = true

    try {
      const res = await fetch(API_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ messages: payload }),
      })
      if (!res.ok || !res.body) throw new Error(`HTTP ${res.status}`)

      // 流式读取：后端用 SSE 逐段吐字（data: {"text": "..."}），结尾是 data: [DONE]
      const reader = res.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })

        // SSE 按行分隔；保留最后一行（可能还没收完整）下次再拼。
        const lines = buffer.split('\n')
        buffer = lines.pop() ?? ''

        for (const line of lines) {
          const trimmed = line.trim()
          if (!trimmed.startsWith('data:')) continue
          const data = trimmed.slice(5).trim()
          if (data === '[DONE]') continue
          try {
            const parsed = JSON.parse(data) as { text?: string }
            if (parsed.text) messages.value[idx].content += parsed.text
          } catch {
            // 解析不了的行先忽略（理论上不会发生）
          }
        }
      }
    } catch (e) {
      error.value = e instanceof Error ? e.message : String(e)
      messages.value[idx].content = `⚠️ 出错了：${error.value}\n（检查：后端起了吗？.env 里填 API Key 了吗？）`
    } finally {
      isLoading.value = false
    }
  }

  return { messages, input, isLoading, error, send }
}
