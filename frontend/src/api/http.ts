// 后端基地址。本地开发：FastAPI 默认跑在 8000（已开启 CORS，可跨端口直连）。
// 将来部署时改成读 import.meta.env.VITE_API_BASE 即可，调用方无需改动。
export const API_BASE = 'http://127.0.0.1:8000'
