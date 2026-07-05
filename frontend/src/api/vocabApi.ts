// 生词本接口封装（M4.5，传输层）。仿 errorApi：薄薄一层，只管拼请求 + 解析，
// 落库/SRS 全在后端。user_id 由 http.ts 的 apiFetch 统一注入 X-User-Id 头。
import { apiFetch } from './http'
import type { ChatMessage, VocabCandidate, VocabOut } from '@/types'

// GET /vocab：取当前用户的所有生词（后端按 added_at 倒序）。生词本面板的数据源。
export async function listVocab(): Promise<VocabOut[]> {
  const res = await apiFetch('/vocab')
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as VocabOut[]
}

// POST /vocab {word, source?, pinyin?, meaning_ja?}：加一个词。
// - 只给 word（手动/推荐加词）：后端用 pypinyin + LLM 补拼音/日语释义再落库。
// - M4.6 点词加词：把 /define 已算好的 pinyin+meaning_ja 一起传、source='clicked'，
//   后端跳过 LLM 直接用（免二次 LLM）。缺省 source 仍是 'manual'。
// 同词已存在 → 后端原样返回（不覆盖已学进度）；需要补义而 LLM 失败 → 502。
export async function addVocab(
  word: string,
  opts?: { source?: VocabOut['source']; pinyin?: string; meaning_ja?: string },
): Promise<VocabOut> {
  const res = await apiFetch('/vocab', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ word, ...opts }),
  })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as VocabOut
}

// DELETE /vocab/{id}：删一个词（后端带 user_id 校验，越权/不存在 → 404）。
export async function deleteVocab(id: number): Promise<void> {
  const res = await apiFetch(`/vocab/${id}`, { method: 'DELETE' })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
}

// POST /vocab/{id}/reviewed：手动「记住了」（M4.5 B 兜底）→ 后端推进该词 SRS，返回更新后的行。
export async function reviewVocab(id: number): Promise<VocabOut> {
  const res = await apiFetch(`/vocab/${id}/reviewed`, { method: 'POST' })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as VocabOut
}

// POST /vocab/suggest {count, hsk_level?}：让小梅推荐 N 个候选词。
// **只返候选、不落库**——用户在前端勾选后，再对每个词各调一次 addVocab(word)。
export async function suggestVocab(
  count = 5,
  hskLevel?: number | null,
): Promise<VocabCandidate[]> {
  const res = await apiFetch('/vocab/suggest', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ count, hsk_level: hskLevel ?? null }),
  })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  const data = (await res.json()) as { candidates: VocabCandidate[] }
  return data.candidates
}

// POST /vocab/check {messages}：生词自动判定（M4.7 二期 A）。自由聊天每轮并排调（同 detect）。
// 后端判「这句自然且正确用上了哪些在学生词」→ 命中的词自动推进 SRS，返回被推进的词。
// 只发 role+content（同 chat/detect 惯例）。判定是锦上添花——调用方 fire-and-forget、失败静默。
export async function checkVocabUsage(messages: ChatMessage[]): Promise<string[]> {
  const res = await apiFetch('/vocab/check', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ messages: messages.map((m) => ({ role: m.role, content: m.content })) }),
  })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return ((await res.json()) as { reviewed: string[] }).reviewed
}
