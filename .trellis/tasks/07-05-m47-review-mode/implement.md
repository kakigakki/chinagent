# 执行计划：翻卡复习模式

## 后端（先做，冒烟过再动前端）
1. `app/schemas/review.py`：ReviewCard / ReviewStartRequest / ReviewDeck / GradeRequest / GradeResult / ReviewSummary。
2. `app/prompts/review_quiz.py`：`REVIEW_QUIZ_PROMPT`（批量出题）+ `REVIEW_GRADE_PROMPT`（判分，反馈日语，从严）。`prompts/__init__` 登记。
3. `app/services/review.py`：SIZE_MAP + `summary` + `build_deck`（捞到期合并→批量出题→record_surfaced→组卡）+ `grade`（载项→判官→对则 mark_reviewed）。QuizBatch/GradeVerdict 结构模型。
4. `app/routers/review.py`：GET /review/summary、POST /review/start、POST /review/grade；main.py 注册。
5. 冒烟：TestClient——summary 计数；start（真 LLM 或 mock）出 deck 且 record_surfaced 生效；grade 对→SRS 进、错→不动。全量 pytest 绿。

## 前端
6. `api/reviewApi.ts`：fetchReviewSummary / startReview / gradeReview。types 加 ReviewCard/GradeResult/ReviewSummary。
7. `lib/sfx.ts`：加 `stamp()`（盖章「啪」synth，文件层自动支持）+ 公开分发器。
8. `composables/useReview.ts`：单例状态机（active/stage/deck/index/running/lastResult/summary/correctCount）+ open/start/submit/next/close/loadSummary。
9. `components/review/ReviewDialog.vue`：翻卡+盖章浮层（intro 选量 / quiz 翻卡答题+盖章飞卡或错误反馈 / done 集章庆祝）。tokens/手写/便签风，翻卡·盖章·飞卡动效 + reduced-motion。
10. i18n：`review.*` 文案进 ja/zh。
11. `ChatHeader.vue`（+burger）加「复习」入口 + 到期徽章；`App.vue` 挂 ReviewDialog + openReview + loadSummary + 传 summary。
12. DebugMenu：🎴 预览复习 / 🩹 盖章动效 / 🔔 stamp 试听（+ App onDebugAction 分派）。
13. build 过。

## 验证
14. 全量 pytest 绿（detect 未动）；前端 build。手测入口徽章→选量→翻卡→对盖章飞卡/错给正确说法→集章庆祝→复习项 next_review_at 后推。Debug 预览动效。

## 回滚点
- 后端 1-5 先行、冒烟过；前端 6-12 分组可回滚。stamp 音效/Debug 独立。
