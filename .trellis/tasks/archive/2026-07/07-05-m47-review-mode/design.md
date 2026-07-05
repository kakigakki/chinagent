# 技术设计：翻卡复习模式（翻卡 + 盖章）

独立浮层 + 3 个后端端点。复用现有 SRS / store（mark_reviewed / due_* / record_surfaced），
另起 review 专属 prompt + service，**不碰 detect / beat / 目标判官 / 生词判官**。

## 后端

### schema（`app/schemas/review.py` 新）
- `ReviewCard`：`kind: Literal['error','vocab']`；`ref: str`（错误=dedup_key / 生词=word）；
  `question: str`（小梅的题）；+ 揭示用可选字段——错误：`original/correction/explanation/error_type`；
  生词：`word/pinyin/meaning_ja`（都 Optional，按 kind 填）。
- `ReviewStartRequest { size: Literal['small','medium','large'] }`
- `ReviewDeck { cards: list[ReviewCard] }`
- `GradeRequest { kind, ref, question, answer }` → `GradeResult { correct: bool, feedback: str }`
- `ReviewSummary { due_errors: int, due_vocab: int, total: int }`

### prompt（`app/prompts/review_quiz.py` 新）
- `REVIEW_QUIZ_PROMPT`（批量出题）：给一组待复习项（错误点：original/correction/说明；生词：word/义），
  为每项产出**小梅口吻的一道中文题**——错误卡:造个新小情境诱导用户**重新正确产出那个点**;
  生词卡:让用户**用这个词造句/答用法**。structured 输出对齐顺序的 questions。
- `REVIEW_GRADE_PROMPT`（判分）：给「考的点(正确说法/目标词) + 小梅的题 + 用户答案」→ 判 correct
  + 一句面向用户的**日语**反馈（对:夸一句;错:给正确说法/提示)。**从严**(同其它判官)。

### service（`app/services/review.py` 新）
- `SIZE_MAP = {'small':5,'medium':10,'large':30}`
- `summary(session, user_id, now) -> ReviewSummary`：due_errors/due_vocab(respect_cooldown=False,
  limit 取大, 如 99) 计数返回。
- `build_deck(session, user_id, size, now) -> list[ReviewCard]`：
  - 捞 due_errors + due_vocab（respect_cooldown=False，各取到 cap）→ 合并按 next_review_at 升序 → 取 SIZE_MAP[size]。
  - **一次批量** complete_structured(REVIEW_QUIZ_PROMPT, QuizBatch{questions}) 出题（默认识别档;长度不齐兜底）。
  - `error_store.record_surfaced(dedup_keys)` + `vocab_store.record_surfaced(words)`。
  - 组装 ReviewCard[]（带揭示字段）。
- `grade(session, user_id, req, now) -> GradeResult`：按 kind+ref 载入项（error: `_find_error` / vocab:
  `_find_vocab`；载不到 → correct=False+提示）→ complete_structured(REVIEW_GRADE_PROMPT, {correct,feedback})
  → correct 则 `mark_reviewed([ref])`（error 按 key / vocab 按 word）→ 返回。

### 路由（`app/routers/review.py` 新，注册进 main.py）
- `GET  /review/summary` → ReviewSummary（出错 → 全 0，徽章隐；不 500）。
- `POST /review/start` → ReviewDeck（出题失败 → 502，前端可重试/退出）。
- `POST /review/grade` → GradeResult（失败 → 502，前端可重试）。
- 均 user_id=Depends、session=Depends。

## 前端

### api（`api/reviewApi.ts` 新）
`fetchReviewSummary()` / `startReview(size)` / `gradeReview({kind,ref,question}, answer)`。

### composable（`composables/useReview.ts` 新，单例）
状态：`active`、`stage: 'intro'|'quiz'|'done'`、`loading`、`error`、`deck: ReviewCard[]`、`index`、
`running`、`lastResult: GradeResult|null`、`summary`（到期数）、`correctCount`（集章数）。
方法：`loadSummary()`、`open()`(→active+intro+loadSummary)、`start(size)`(→startReview→quiz)、
`submit(answer)`(→gradeReview→lastResult；对则 correctCount++；置卡片"已判"态)、`next()`(index++；
末张→stage='done')、`close()`(清空)。celebration 在 done 阶段由 ReviewDialog 渲染。

### 组件（`components/review/ReviewDialog.vue` 新）—— 翻卡+盖章浮层
`v-if active` 全屏浮层（z-50）。三阶段：
- **intro**：小梅 + 「今日の復習」+ 到期数 + 少/中/大三个按钮（标注张数）。0 张 → 空状态。
- **quiz**：一叠手写便签卡（背朝上，CSS 叠层 + 轻微歪斜），顶卡**翻面**动画露出小梅的题；
  下方便签作答框 + 提交。判分回来：**对**→红印章「啪」盖上(stamp 动效 + 音效)+卡飞走→next;
  **错**→卡上显示正确说法/反馈 + 「跳过」→next。进度：牌堆厚度 / 「n / N」。
- **done**：集章卡满 + Confetti + fanfare +「太好了，复习完成！」+ 关闭。
  样式走喫茶店 tokens、手写体、手绘描边、便签/胶带语汇；翻卡/盖章/飞卡 scoped @keyframes；reduced-motion 降级。

### 入口 + 徽章（`ChatHeader.vue` + burger + `App.vue`）
ChatHeader 加「复习」按钮（桌面 + 手机菜单），带到期数徽章（App 传 summary.total；0 时无徽章）。
点击 emit open-review → App `openReview()` → `useReview.open()`。App 挂 `<ReviewDialog/>`（根层，靠 active 自控）。
App onMounted / 每次复习结束后 `loadSummary()` 刷新徽章。i18n：入口/浮层文案进 ja/zh 表（`review.*`）。

### 音效 + Debug（沿用标准）
- 新增 `stamp()` 盖章「啪」音效（sfx.ts：synth 实现 + 文件层已自动支持 assets/sfx/stamp.*；
  加进公开分发器）。
- DebugMenu 加：🎴 预览复习（假 deck 直接进 quiz）、🩹 盖章动效、🔔 stamp 音效试听。

## 兼容 / 回滚
- 纯附加：新 review 端点/prompt/service/组件 + 入口。SRS/store 只复用不改。被动注入不变。
- 复习流独立浮层，不进 messages。detect/beat/判官零改动。
- 回滚 = 还原这批文件 + main.py 去掉 review 路由注册。

## 验证
- 后端：起服务/TestClient——summary 计数对；start 出题（mock 或真 LLM）返回 deck + record_surfaced；
  grade 对→mark_reviewed 推进 SRS、错→不动。全量 pytest 绿（detect 未动）。
- 前端 build；手测：入口徽章显到期数 → 开复习选量 → 翻卡答题 → 对盖章飞卡/错给正确说法 →
  清完集章庆祝 → 复习过的项 next_review_at 后推（被动那边不再马上冒）。Debug 预览动效。
