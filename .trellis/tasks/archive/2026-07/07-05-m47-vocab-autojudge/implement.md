# 执行计划：生词自动判定

## 后端
1. `app/prompts/vocab_judge.py`：`VOCAB_JUDGE_PROMPT`（独立于 detect，从严/宁漏勿误，中文）。`prompts/__init__.py` 按需登记。
2. `app/services/vocab_judge.py`：`VocabUsage{used_indices}` + `judge_vocab_usage(messages, candidates)->list[str]`（镜像 goal_judge：无候选→[]，编号候选词，complete_structured 默认档，越界过滤，返回命中原词）。
3. `app/schemas/vocab.py`：`VocabCheckRequest{messages}` + `VocabCheckResult{reviewed}`。
4. `app/routers/vocab.py`：`POST /vocab/check` —— 候选=未掌握 word（上限30）；无候选→空；judge→mark_reviewed→返回 reviewed；try/except→空（不打断对话）。
5. 冒烟：import 调 judge_vocab_usage（构造"正确用了某词"的对话）→ 返回该词；无候选→[]。mark_reviewed 后 SRS 前进。

## 前端
6. `api/vocabApi.ts`：`checkVocabUsage(messages)->string[]`（POST /vocab/check）。
7. `composables/useChat.ts`：`send()` 里自由聊天（scriptId===null）与 detect 并排 `checkVocabUsage(payload).catch(()=>{})`（fire-and-forget、静默）。
8. build 过。

## 验证
9. 全量 pytest 绿（detect 未动）；前端 build。手测:自由聊天用对一个在学生词 → 后端该词 SRS 前进（生词面板「掌握度」下次打开变化）；脚本模式不发 /vocab/check。

## 回滚点
- 后端 1-4 先行、冒烟过；前端 6-7 独立可回滚。
