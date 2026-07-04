// 语音/拼音接口封装（M3.5，传输层）。
import { apiFetch } from './http'
import type { PinyinToken } from '@/types'

// 拼音结果的模块级缓存：同一段文本只请求一次（拼音是纯函数，结果永远不变，放心缓存）。
// Map 放在模块作用域 = 所有组件实例共享，消息列表重渲染也不会重复打后端。
const pinyinCache = new Map<string, PinyinToken[]>()

// POST /pinyin：文本 → 逐字对齐的 token 列表（非汉字 p=null）。
export async function fetchPinyin(text: string): Promise<PinyinToken[]> {
  const hit = pinyinCache.get(text)
  if (hit) return hit
  const res = await apiFetch('/pinyin', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text }),
  })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  const data = (await res.json()) as { tokens: PinyinToken[] }
  pinyinCache.set(text, data.tokens)
  return data.tokens
}

// POST /tts：文本 → mp3 音频 blob。失败（后端没起 / 合成 502）由调用方（useAudio）
// 决定兜底策略（浏览器 speechSynthesis），这里只如实抛错。
export async function fetchTtsBlob(text: string): Promise<Blob> {
  const res = await apiFetch('/tts', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text }),
  })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return res.blob()
}
