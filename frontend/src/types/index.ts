// 全局共享类型。与后端的 Pydantic 模型（app/scripts.py、app/main.py）一一对应。
// 放在这里集中维护，组件/composable/api 都从 '@/types' 引用，避免到处重复定义。

// ── 对话 ──────────────────────────────────────────────────────────
export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
  // 自动朗读的「音声同步显示」：true = 内容暂不渲染（气泡显示打字指示器），
  // 等 TTS 音频真正开始播放的瞬间才翻成 false 亮出全文。content 照常累积，数据不丢。
  // 纯前端展示状态：发请求前会被剥掉（payload 只取 role/content），不会传给后端。
  hidden?: boolean
}

// ── 拼音标注（M3.5，对应后端 schemas/speech.py 的 PinyinToken）────
// 逐字对齐：t = 原文的一个字符；p = 拼音（带声调符号）；非汉字 p=null。
export interface PinyinToken {
  t: string
  p: string | null
}

// ── 场景脚本 ──────────────────────────────────────────────────────
export type ScriptCategory = 'business' | 'daily' | 'travel' | 'social' | 'interest' | 'custom'

// 一个对话节点（对应后端 Beat）。
export interface Beat {
  intent: string
  ai_prompt: string
  expect: string
  intent_ja?: string // 场景日语化：intent 的日语版（草稿预览显示用），缺则回退中文
}

// ── 错误识别（M2，对应后端 errors.py）────────────────────────────
export type ErrorType = 'tone' | 'vocab' | 'false_friend' | 'grammar' | 'usage'

export interface ErrorRecord {
  type: ErrorType
  original: string // 用户原话里出错的片段
  correction: string // 正确说法
  explanation: string // 为什么错（日语解释）
}

// POST /detect 的解析结果（对应后端 DetectResponse，errorApi 已转成 camelCase）。
// beatCompleted：场景模式下「当前节点完成了吗」的判定；无场景时是 null。
export interface DetectResult {
  errors: ErrorRecord[]
  beatCompleted: boolean | null
}

// ── 错误记忆（M3，对应后端 schemas/error.py 的 StoredErrorOut）────────
// SRS 掌握度三态：待复习 → 巩固中 → 已掌握。
export type MasteryState = 'to_review' | 'learning' | 'mastered'

// 落库的一条错误记录（GET /errors 的行）：错误内容 + 复犯次数 + SRS 进度。
export interface StoredErrorOut extends ErrorRecord {
  id: number // M4.7：手动「我会了」按 id 调 POST /errors/{id}/reviewed
  occurrence_count: number // 犯了几次
  mastery_state: MasteryState
  interval_days: number // 当前复习间隔（天）
  next_review_at: string // 下次该复习的时间（ISO 字符串，naive UTC）
  last_seen_at: string // 最近一次犯错时间（同上）
}

// ── 生词本（M4.5，对应后端 schemas/vocab.py）──────────────────────
// 一条落库的生词（GET /vocab 的行）：词 + 拼音 + 日语释义 + 来源 + SRS 进度。
// SRS 字段（mastery_state / interval_days / next_review_at）与 StoredErrorOut 同构，
// 复用 srs.py 的调度器——生词本是「错误记忆」的兄弟，从「改错」扩展到「学新」。
export interface VocabOut {
  id: number
  word: string
  pinyin: string
  meaning_ja: string // 日语释义
  source: 'clicked' | 'manual' | 'suggested' // 来源：点词加(M4.6预留) / 手动 / 小梅推荐
  mastery_state: MasteryState
  interval_days: number // 当前复习间隔（天）
  next_review_at: string // 下次该复习的时间（ISO 字符串，naive UTC）
  added_at: string // 加入生词本的时间（同上）
}

// POST /vocab/suggest 返回的一个候选词（小梅按目标/水平推荐，**不落库**，用户勾选才加）。
export interface VocabCandidate {
  word: string
  pinyin: string
  meaning_ja: string
  reason: string // 为什么推荐这个词（日语）
}

// ── 翻卡复习模式（M4.7 二期 B，对应后端 schemas/review.py）──────────────────
export type ReviewSize = 'small' | 'medium' | 'large'

// 一张复习卡：弱点或生词。揭示字段按 kind 填（错误卡填 original/correction/…，生词卡填 word/…）。
export interface ReviewCard {
  kind: 'error' | 'vocab'
  ref: string // 错误=dedup_key / 生词=word（判分时回传）
  question: string // 小梅的题
  original?: string
  correction?: string
  explanation?: string
  error_type?: string
  word?: string
  pinyin?: string
  meaning_ja?: string
}

// POST /review/grade 的判分结果。
export interface GradeResult {
  correct: boolean
  feedback: string // 面向用户的日语反馈
}

// GET /review/summary：到期数（顶栏「复习」徽章用）。
export interface ReviewSummary {
  due_errors: number
  due_vocab: number
  total: number
}

// ── 翻译辅助·理解侧（M4.6，对应后端 schemas/translate.py）──────────
// 分词单元：t = 词（词/标点/外文片段），py = 词级带调拼音（如「银行」→「yín háng」）或 null。
// py=null 的（标点/外文/空白）不可点、原样输出；有拼音的可点查义 + 套 ruby 注音。
export interface SegmentToken {
  t: string
  py: string | null
}

// POST /define 的结果：词 + 拼音 + 语境日语义（"在这句里的意思"，非词典义）。
// 加入生词本时把这三样一起传给 /vocab，免后端二次 LLM 补义。
export interface WordDef {
  word: string
  pinyin: string
  meaning_ja: string
}

// 一个完整脚本（对应后端 Script）。
export interface Script {
  id: string
  title: string
  category: ScriptCategory
  hsk_level: number // HSK 等级 1~6（M5：ScriptPicker 按此分组）
  level_range: string
  goal: string
  goals: string[] // 用户可见的小目标清单（1~3 个）——对话中 AI 判官逐条判定达成 → 任务清单点亮
  roles: string
  target_points: string[]
  interference_notes: string
  beats: Beat[]
  branches: string
  success: string
  adapt_rules: string | null
  // 场景日语化：用户可见字段的日语版（跟随 UI 语言显示，缺则回退中文）。LLM 侧不用这些。
  title_ja?: string
  goal_ja?: string
  roles_ja?: string
  goals_ja?: string[]
}
