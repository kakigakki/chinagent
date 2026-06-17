// markdown 渲染：把 AI 回复的 markdown 文本转成 HTML。
// 单独抽出来，组件只调 renderMarkdown()，配置集中在这里维护。
import MarkdownIt from 'markdown-it'

const md = new MarkdownIt({
  // html: false —— 不解析源文本里的原始 HTML 标签（按纯文本转义）。
  //   这是安全关键：AI 万一吐出 <script> 之类，不会被当成 HTML 执行。
  html: false,
  // linkify: true —— 自动把 https://... 这样的裸链接变成可点的 <a>。
  linkify: true,
  // breaks: true —— 单个换行也转成 <br>（聊天里更符合直觉）。
  breaks: true,
})

// 让 markdown-it 生成的链接在新标签页打开（覆盖默认渲染规则）。
const defaultLinkOpen =
  md.renderer.rules.link_open ??
  ((tokens, idx, options, _env, self) => self.renderToken(tokens, idx, options))
md.renderer.rules.link_open = (tokens, idx, options, env, self) => {
  tokens[idx].attrSet('target', '_blank')
  tokens[idx].attrSet('rel', 'noopener noreferrer')
  return defaultLinkOpen(tokens, idx, options, env, self)
}

export function renderMarkdown(text: string): string {
  return md.render(text)
}
