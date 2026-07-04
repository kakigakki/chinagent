# M4.5 执行计划

> 后端零风险增量优先；detect 若被动则 run_detect.py 是硬门槛。

## Step 1：数据层（复用引擎）
- [ ] models/vocab.py（VocabItem，SRS 字段对齐 + (user_id,word) 唯一约束）；确认 init_db import 到。
- [ ] services/vocab_store.py（add/list/delete/due/mark_reviewed/_apply_srs，镜像 error_store）。
      考虑把 _apply_srs 抽成 srs 侧共用 helper（收 duck-typed），抽不干净就复制+注释同源。
- [ ] tests/test_vocab_store.py。
- [ ] 验证：uv run pytest。

## Step 2：补词/推荐 + 路由
- [ ] schemas/vocab.py；services/vocab.py（pypinyin 出词级拼音 + structured 出 meaning_ja/候选）。
- [ ] prompts 里推荐/补词的 prompt。
- [ ] routers/vocab.py（GET/POST/DELETE/suggest，落库失败隔离）+ main 挂载。
- [ ] tests（monkeypatch complete_structured：手动加落库、suggest 只返候选不落库）。
- [ ] 验证：pytest / ruff。

## Step 3：回灌 + 判定（谨慎）
- [ ] prompts/vocab_review.py（build_vocab_section）；chat.py 仅自由聊天注入。
- [ ] 判定接线按 design §6 定夺：能干净并入 detect reviews 就并入，否则本期只回灌+展示，SRS 前进留 M5。
- [ ] tests/test_vocab_review.py（注入/不注入）。
- [ ] **若动 detect prompt → run_detect.py 全量回归无退步**（硬门槛）。

## Step 4：前端
- [ ] types / api/vocabApi.ts / VocabPanel.vue（分组列表+加词+推荐候选+PinyinText+🔊+删除）。
- [ ] ChatHeader「生词本」入口；App.vue 三面板互斥（picker/weakness/vocab）。
- [ ] npm run build。

## Step 5：实测 + 收尾
- [ ] research/ 实测：手动加词→列表、推荐候选、到期词自由聊天里被带出（transcript）。
- [ ] pytest/ruff/build 全绿；对照 prd 验收；ROADMAP/README；journal；commit；archive。

## 回滚点
纯增量（新表/服务/路由/组件）。detect 若被动可单独回退判定接线、保留回灌。
