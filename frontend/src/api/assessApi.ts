// 水平测评接口封装（M5 Part C 重做，传输层）——自适应诊断问答。
// 前端持有整段 Q&A 历史，每回合把「已问答」整包发给后端；后端只看历史 →
// 出下一题 或 收尾定档。空 qa = 开场，返回第 1 题。
// user_id 由 http.ts 的 apiFetch 统一注入 X-User-Id 头（本期不落库，只为口径一致）。
import { apiFetch } from './http'

// 一问一答：小梅的题 + 用户的答。
export interface QAPair {
  question: string
  answer: string
}

// 单回合返回：既是后端 LLM 输出结构，又是 API 返回形状。
// done=false → question 有值（下一题）；done=true → hsk_level + reason 有值（定档）。
export interface AssessTurn {
  done: boolean
  question: string | null
  hsk_level: number | null
  reason: string | null
}

// POST /assess/turn {qa}：把已问答整包发去 → 得下一题或定档。
// LLM 抽风 / 超时 → 后端 502，这里抛错交调用方内联提示。
export async function assessTurn(qa: QAPair[]): Promise<AssessTurn> {
  const res = await apiFetch('/assess/turn', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ qa }),
  })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as AssessTurn
}
