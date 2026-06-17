// 脚本相关的后端接口封装（传输层，不含任何 UI 状态）。
import { API_BASE } from './http'
import type { Script } from '@/types'

// 拉取内置脚本库：GET /scripts。
export async function fetchScripts(): Promise<Script[]> {
  const res = await fetch(`${API_BASE}/scripts`)
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as Script[]
}
