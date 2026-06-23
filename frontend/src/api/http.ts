// 传输层的统一出口。
// 后端基地址。本地开发：FastAPI 默认跑在 8000（已开启 CORS，可跨端口直连）。
// 将来部署时改成读 import.meta.env.VITE_API_BASE 即可，调用方无需改动。
import { getUserId } from '@/lib/userId'

export const API_BASE = 'http://127.0.0.1:8000'

// 所有后端请求都走这里：自动补上 API_BASE，并注入 X-User-Id 头（M2.5：后端按它区分用户）。
// 返回原始 Response，所以流式(SSE)也能用——调用方自己 .body.getReader() 即可。
// 把"加 user 头"收在一处，三个 api 文件就不用各自重复。
export function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
  return fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...init.headers,
      'X-User-Id': getUserId(),
    },
  })
}
