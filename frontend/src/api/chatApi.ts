// 对话相关的后端接口封装（传输层）：负责发请求 + 解析 SSE 流，
// 把每一小段文本通过 onText 回调吐给调用方。UI 状态（消息列表/loading）
// 不在这里管，由 useChat 这个 composable 负责——传输与状态分离。
import { API_BASE } from './http'
import type { ChatMessage } from '@/types'

export interface StreamChatParams {
  messages: ChatMessage[] // 发给后端的会话历史
  scriptId: string | null // 场景脚本 id；null = 自由聊天
  onText: (chunk: string) => void // 每收到一小段文本就回调一次
  signal?: AbortSignal // 可选：用于中断请求
}

// POST /chat/stream，逐段解析 SSE（data: {"text": "..."}，结尾 data: [DONE]）。
export async function streamChat({ messages, scriptId, onText, signal }: StreamChatParams): Promise<void> {
  const res = await fetch(`${API_BASE}/chat/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ messages, script_id: scriptId }),
    signal,
  })
  if (!res.ok || !res.body) throw new Error(`HTTP ${res.status}`)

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
        if (parsed.text) onText(parsed.text)
      } catch {
        // 解析不了的行先忽略（理论上不会发生）
      }
    }
  }
}
