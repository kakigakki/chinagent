// 错误识别接口封装（M2，传输层）。
import { apiFetch } from './http'
import type { ChatMessage, ErrorRecord, StoredErrorOut } from '@/types'

// POST /detect：传入对话历史，返回最后一条用户消息里识别到的错误（可能为空数组）。
// M2.5 起后端会顺手把这些错误按 user_id 落库（user_id 由 apiFetch 注入的 X-User-Id 头决定）。
export async function detectErrors(messages: ChatMessage[]): Promise<ErrorRecord[]> {
  const res = await apiFetch('/detect', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ messages }),
  })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  const data = (await res.json()) as { errors: ErrorRecord[] }
  return data.errors
}

// GET /errors：取出当前用户存过的所有错误 + SRS 进度（M3 弱点面板的数据源）。
// M3 起后端直接返回数组（带 occurrence_count / mastery_state / next_review_at 等字段）。
export async function fetchMyErrors(): Promise<StoredErrorOut[]> {
  const res = await apiFetch('/errors')
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as StoredErrorOut[]
}
