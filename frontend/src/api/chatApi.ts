// 对话相关的后端接口封装（传输层）：负责发请求 + 解析 SSE 流，
// 把每一小段文本通过 onText 回调吐给调用方。UI 状态（消息列表/loading）
// 不在这里管，由 useChat 这个 composable 负责——传输与状态分离。
import { apiFetch } from './http'
import type { ChatMessage } from '@/types'

export interface StreamChatParams {
  messages: ChatMessage[] // 发给后端的会话历史
  scriptId: string | null // 场景脚本 id；null = 自由聊天
  beatIndex: number | null // M3.1：场景 beat 指针（前端持有）；null = 无场景 / 旧行为
  hskLevel: number | null // M3.1：用户自报 HSK 档位（1~6）；null = 未设置
  onText: (chunk: string) => void // 每收到一小段文本就回调一次
  onError?: (message: string) => void // 流中途出错（后端 SSE error 事件 / 未正常收尾）时回调
  signal?: AbortSignal // 可选：用于中断请求
}

// POST /chat/stream，逐段解析 SSE。三种事件：
//   data: {"text": "..."}   → 正文增量，回调 onText
//   data: {"error": "..."}  → 后端流中途出错（LLM 异常等），回调 onError
//   data: [DONE]            → 正常结束标记；流关闭却没收到它 = 被异常截断，也按错误处理
export async function streamChat({
  messages,
  scriptId,
  beatIndex,
  hskLevel,
  onText,
  onError,
  signal,
}: StreamChatParams): Promise<void> {
  const res = await apiFetch('/chat/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      messages,
      script_id: scriptId,
      beat_index: beatIndex,
      hsk_level: hskLevel,
    }),
    signal,
  })
  if (!res.ok || !res.body) throw new Error(`HTTP ${res.status}`)

  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let doneReceived = false // 是否收到了 [DONE]（判断「正常结束」的唯一依据）
  let streamError: string | null = null // 收到的 error 事件内容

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
      if (data === '[DONE]') {
        doneReceived = true
        continue
      }
      try {
        const parsed = JSON.parse(data) as { text?: string; error?: string }
        if (parsed.error) {
          streamError = parsed.error
          break // 错误事件后后端不会再发正文，停止解析
        }
        if (parsed.text) onText(parsed.text)
      } catch {
        // 解析不了的行先忽略（理论上不会发生）
      }
    }
    if (streamError) break
  }

  // 收尾判定：错误事件 > 缺 [DONE] > 正常。错误只走 onError 回调（不 throw），
  // 让调用方(useChat)把它放进独立的错误状态，而不是混进 assistant 消息内容。
  if (streamError) {
    onError?.(streamError)
  } else if (!doneReceived) {
    onError?.('连接中断：回复不完整（后端可能已停止）')
  }
}
