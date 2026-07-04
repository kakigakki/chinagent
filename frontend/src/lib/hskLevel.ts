// 用户自报的 HSK 档位（M3.1）。
// 升降档的第一个真实信号：用户在顶部栏自选 HSK 1~6，存 localStorage（同 userId.ts 的思路），
// 随 /chat/stream 和 /detect 两个请求发给后端，注入「用户自报水平」小节当升降档基准。
// null = 未设置（后端不注入，行为和以前一致）。
const STORAGE_KEY = 'chinagent_hsk_level'

export function getHskLevel(): number | null {
  const raw = localStorage.getItem(STORAGE_KEY)
  if (!raw) return null
  const n = Number(raw)
  // 防御：localStorage 被手改成非法值时当作未设置，别把脏数据发给后端（会 422）。
  return Number.isInteger(n) && n >= 1 && n <= 6 ? n : null
}

export function setHskLevel(level: number | null): void {
  if (level === null) {
    localStorage.removeItem(STORAGE_KEY)
  } else {
    localStorage.setItem(STORAGE_KEY, String(level))
  }
}
