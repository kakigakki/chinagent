// Debug 开关：仅当 URL 带 ?debug=1 时为 true（加载时读一次，**不持久化**）。
// 用途：门控左下角的 DebugMenu 设计元素预览面板（生产 / 普通访问下按钮与逻辑完全不挂载）。
// 纯本地开发工具——没有权限、不写 storage，带参数就有、不带就没。
export const debugEnabled = new URLSearchParams(location.search).get('debug') === '1'
