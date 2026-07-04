// 脚本相关的后端接口封装（传输层，不含任何 UI 状态）。
import { apiFetch } from './http'
import type { Script } from '@/types'

// 拉取脚本库：GET /scripts（内置 + 该用户自定义；自定义的 category==='custom'、id 以 custom- 开头）。
export async function fetchScripts(): Promise<Script[]> {
  const res = await apiFetch('/scripts')
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as Script[]
}

// M5 Part B：自定义脚本。
// 生成草稿：POST /scripts/generate {description, hsk_level} → LLM structured output 出 Script 草稿
// （id="draft"，**不落库**，供用户预览确认）。后端生成失败返回 502。
export async function generateScript(description: string, hskLevel: number): Promise<Script> {
  const res = await apiFetch('/scripts/generate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ description, hsk_level: hskLevel }),
  })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as Script
}

// 保存确认后的脚本：POST /scripts body=完整 Script → 返回带真 id（custom-<uuid>）的落库 Script。
export async function saveScript(script: Script): Promise<Script> {
  const res = await apiFetch('/scripts', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(script),
  })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as Script
}

// 删自定义脚本：DELETE /scripts/{id} → 204。删内置/别人的脚本后端返回 404。
export async function deleteScript(id: string): Promise<void> {
  const res = await apiFetch(`/scripts/${id}`, { method: 'DELETE' })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
}
