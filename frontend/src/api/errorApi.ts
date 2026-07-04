// 错误识别接口封装（M2，传输层）。
import { apiFetch } from './http'
import type { ChatMessage, DetectResult, ErrorRecord, StoredErrorOut } from '@/types'

export interface DetectErrorsParams {
  messages: ChatMessage[] // 对话历史（识别对象是最后一条用户消息）
  scriptId: string | null // 场景脚本 id；null = 自由聊天（不做节点判定）
  beatIndex: number | null // M3.1：beat 指针，后端据此找到「当前节点」做完成判定
  hskLevel: number | null // M3.1：用户自报 HSK 档位（请求体形状与 /chat/stream 一致）
}

// POST /detect：传入对话历史，返回最后一条用户消息里识别到的错误（可能为空数组）
// + 场景节点判定 beatCompleted（M3.1，无场景时 null）。
// M2.5 起后端会顺手把这些错误按 user_id 落库（user_id 由 apiFetch 注入的 X-User-Id 头决定）。
export async function detectErrors({
  messages,
  scriptId,
  beatIndex,
  hskLevel,
}: DetectErrorsParams): Promise<DetectResult> {
  const res = await apiFetch('/detect', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      messages,
      script_id: scriptId,
      beat_index: beatIndex,
      hsk_level: hskLevel,
    }),
  })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  const data = (await res.json()) as { errors: ErrorRecord[]; beat_completed: boolean | null }
  return { errors: data.errors, beatCompleted: data.beat_completed }
}

// GET /errors：取出当前用户存过的所有错误 + SRS 进度（M3 弱点面板的数据源）。
// M3 起后端直接返回数组（带 occurrence_count / mastery_state / next_review_at 等字段）。
export async function fetchMyErrors(): Promise<StoredErrorOut[]> {
  const res = await apiFetch('/errors')
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as StoredErrorOut[]
}

// POST /errors/{id}/reviewed：手动「✓ 我会了」（M4.7 R3 逃生阀）→ 后端推进该错误点 SRS，
// 返回更新后的行。仿 vocabApi.reviewVocab；用户自评掌握，下次不再天天冒同一个点。
export async function reviewError(id: number): Promise<StoredErrorOut> {
  const res = await apiFetch(`/errors/${id}/reviewed`, { method: 'POST' })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as StoredErrorOut
}
