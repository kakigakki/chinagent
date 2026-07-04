# 技术设计：轻量 i18n + UI 本地化

## i18n 核心（`src/lib/i18n.ts` + `src/i18n/`）

```
// lib/i18n.ts
import { ref } from 'vue'
import ja from '@/i18n/ja'
import zh from '@/i18n/zh'

const MESSAGES = { ja, zh }
const KEY = 'chinagent_locale'
const saved = localStorage.getItem(KEY)
export const locale = ref<'ja' | 'zh'>(saved === 'zh' ? 'zh' : 'ja') // 默认 ja
export function setLocale(l: 'ja' | 'zh') {
  locale.value = l
  localStorage.setItem(KEY, l)
  document.documentElement.lang = l   // <html lang> 跟随
}
// 点路径查表 + {param} 插值；查不到返回 key（缺漏信号）。
export function t(key: string, params?: Record<string, string | number>): string {
  const raw = key.split('.').reduce<any>((o, k) => o?.[k], MESSAGES[locale.value]) ?? key
  return typeof raw === 'string' && params
    ? raw.replace(/\{(\w+)\}/g, (_, p) => String(params[p] ?? `{${p}}`))
    : raw
}
```

- **响应式**：`t()` 读 `locale.value`，在模板 render 中调用 → Vue 追踪 locale 依赖 → 切语言即时重渲染。
  用法：组件 `import { t } from '@/lib/i18n'`，模板 `{{ t('chat.placeholder') }}`。
- `locale` 也可直接 import 用于 `:lang` 等。初始化时调一次 `document.documentElement.lang = locale.value`（main.ts 或 i18n.ts 顶层）。

## message 表结构（`i18n/ja.ts` / `i18n/zh.ts`，同构）

命名空间分区（键名英文、语义化）：
```
export default {
  common: { cancel, save, back, close, retry, loading, ... },
  chat: { placeholder, empty, ... },
  header: { selectScene, weakness, vocab, exitScene, ... },
  settings: { pinyin, autoRead, sfx, language, assessLevel, changeTeacher, ... },
  script: { pickerTitle, create, ...; goalsTitle, ... },
  celebration: { cleared, allDone, continue, backToMain, ... },
  assess: { invite, later, start, questionN, submit, skip, setLevel, ... },
  weakness: {...}, vocab: {...}, error: {...},
  errorType: { tone, vocab, false_friend, grammar, usage },  // ← 迁 errorTypes.ts 的 LABELS
  category: { business, daily, travel, social, interest, custom },
  msg: { backendDown, assessFailed, ... },  // 面向用户的错误提示
}
```
- 现有 `constants/errorTypes.ts` 的 `ERROR_TYPE_LABELS`、`constants/categories.ts` 的分类名（若有文本）
  迁进 message 表（或改成用 `t('errorType.'+type)`）。
- ja 是"真相源"（默认语言）；zh 用现有中文回填（大多数中文串本就是现成的 zh 值）。

## 抽取范围（用户可见文本 + 面向用户的错误串）

逐组件把**模板里渲染的中文**、**面向用户的 throw/error 文案**换成 `t(key)`：
- App.vue（onboarding 邀请、空状态、错误横幅文案）
- chat：ChatHeader（菜单项/按钮）、ChatInput（placeholder）、SettingsRows（开关标签 + 语言切换）、
  MessageBubble（訳 按钮 title、空占位）、MessageList（empty 插槽默认）、AssessDialog（三态文案）
- script：ScriptPicker（列表/创建表单/草稿预览标签）、ScriptCard、ScriptGoals（「任务」）、
  ScriptCelebration、ScriptClearedCard
- error：ErrorCard / ErrorCardList（「小梅的点评」等）、WeaknessPanel
- vocab：VocabPanel
- stage：StageView（tagline/名牌？角色 tagline 来自 characters/index.ts——见下）、PlaceholderChara（无文本则免）
- 面向用户错误：useChat（「后端起了吗」等）、useAssess（已日语）、api 层 throw 的用户可见文案

**不碰**：小梅台词、拼音、错题日语解释、译文、代码注释、Debug 菜单。

### 角色 tagline（characters/index.ts）
`activeCharacter.tagline`（「一起学中文的小伙伴」）在名牌/更换老师处显示——本任务可将其取值
改为 `t('character.xiaomei.tagline')`（角色名「小梅」是专名，保留）。若改动面大，退一步：
tagline 存 key、渲染处 `t()`。设计倾向后者（最小侵入）。

## 语言切换 UI（SettingsRows）

在开关组里加一行「语言 / 言語」：两个小按钮或一个 select（JA / 中文），`@change` → `setLocale`。
`locale` 响应式，切换即时生效。

## 落地策略

- 先做 i18n 核心 + 建立 ja/zh 骨架 + 在 SettingsRows 接切换（能跑通「切了就变」的最小闭环）。
- 再逐区域抽字符串（可分组件批量）。key 命名先定好规范，避免多人/多轮漂移。
- ja 文案我来译（面向日本学习者，自然日语）；zh 用现成中文。

## 兼容 / 回滚

- 纯前端、无后端/API 改动。旧 localStorage 无 locale → 默认 ja。
- 抽取是等价替换（同一文案换 key），不改行为。
- 回滚 = 还原前端文件。

## 验证

- `npm run build` 过。
- 默认进来是日语；设置切 ZH → 全 UI 回中文、切回 JA；刷新后保持（localStorage）。
- 小梅对话仍中文、拼音在、错题日语解释在（边界未被误伤）。
- `rg` 抽查主要组件模板无遗留硬编码中文（Debug 菜单除外）。
