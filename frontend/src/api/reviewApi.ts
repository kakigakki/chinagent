// 翻卡复习模式接口封装（M4.7 二期 B，传输层）。薄薄一层，只管拼请求 + 解析。
// user_id 由 http.ts 的 apiFetch 统一注入 X-User-Id 头。
import { apiFetch } from './http'
import type { GradeResult, ReviewCard, ReviewSize, ReviewSummary } from '@/types'

// GET /review/summary：到期数量（顶栏「复习」徽章）。后端出错会返回全 0（不 500）。
export async function fetchReviewSummary(): Promise<ReviewSummary> {
  const res = await apiFetch('/review/summary')
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as ReviewSummary
}

// POST /review/start {size}：发牌——捞到期项（弱点+生词合并、最过期优先）批量出题，返回整叠。
// 后端出题失败 → 502，这里抛错交调用方（浮层给重试/退出）。
export async function startReview(size: ReviewSize): Promise<ReviewCard[]> {
  const res = await apiFetch('/review/start', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ size }),
  })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return ((await res.json()) as { cards: ReviewCard[] }).cards
}

// POST /review/grade：判一张卡的作答。对 → 后端 mark_reviewed 推进 SRS；错 → SRS 不动。
export async function gradeReview(
  card: Pick<ReviewCard, 'kind' | 'ref' | 'question'>,
  answer: string,
): Promise<GradeResult> {
  const res = await apiFetch('/review/grade', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ kind: card.kind, ref: card.ref, question: card.question, answer }),
  })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as GradeResult
}
