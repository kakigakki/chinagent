// 水平测评接口封装（M5 Part C，传输层）。仿 vocabApi：薄薄一层，只管拼请求 + 解析。
// 把当前对话历史传给后端 → 后端用 LLM 从用户发言估出 HSK 档位 + 一句日语理由。
// user_id 由 http.ts 的 apiFetch 统一注入 X-User-Id 头（估档本期不落库，只为口径一致）。
import { apiFetch } from './http'
import type { ChatMessage } from '@/types'

// 估档结果：HSK 档位（1~6）+ 一句面向用户的日语理由。和后端 AssessResult 对齐。
export interface AssessResult {
  hsk_level: number
  reason: string
}

// POST /assess {messages}：从当前对话估用户的 HSK 档位。
// 只发 role + content（不带 hidden 等展示层字段）——同 chat 的 payload 惯例。
// LLM 抽风 / 超时 → 后端 502，这里抛错交调用方内联提示。
export async function assess(messages: ChatMessage[]): Promise<AssessResult> {
  const res = await apiFetch('/assess', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      messages: messages.map((m) => ({ role: m.role, content: m.content })),
    }),
  })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as AssessResult
}
