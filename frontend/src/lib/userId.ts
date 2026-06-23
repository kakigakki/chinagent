// 本地用户标识（M2.5）。
// 还没做正式登录，所以用一个"临时身份"：首次访问时生成一个 uuid 存进 localStorage，
// 之后每次请求都带上它，让后端按用户存取错误记录（M3 错误记忆引擎的地基）。
// 将来 M6 做正式认证时，把这个临时 id 升级成真账号即可。
const STORAGE_KEY = 'chinagent_user_id'

export function getUserId(): string {
  let id = localStorage.getItem(STORAGE_KEY)
  if (!id) {
    id = crypto.randomUUID() // 浏览器内置（localhost/HTTPS 等安全上下文可用）
    localStorage.setItem(STORAGE_KEY, id)
  }
  return id
}
