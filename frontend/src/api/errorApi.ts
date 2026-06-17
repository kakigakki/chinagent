// 错误识别接口封装（M2，传输层）。
import { API_BASE } from './http'
import type { ChatMessage, ErrorRecord } from '@/types'

// POST /detect：传入对话历史，返回最后一条用户消息里识别到的错误（可能为空数组）。
export async function detectErrors(messages: ChatMessage[]): Promise<ErrorRecord[]> {
  const res = await fetch(`${API_BASE}/detect`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ messages }),
  })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  const data = (await res.json()) as { errors: ErrorRecord[] }
  return data.errors
}
