# M3-d 答对/答错 → 回写 SRS

## Goal

把 `srs.schedule`（M3-b 写好但还没人调用）接进对话闭环：判断用户这轮针对"被复现的错误点"答对没，回写 SRS 状态。

## 计划（草案）

1. 记住"本轮在复现哪些点"（M3-c 注入的到期项）。
2. 用 detection 结果判定：被复习的点这轮**没再犯** = 答对 → `schedule(correct=True)`（升级掌握度、拉长间隔）；**又犯了** = 答错 → `occurrence_count += 1` + `schedule(correct=False)`（缩短间隔、退回 to_review）。
3. 回写 `StoredError` 的 SRS 字段 + `next_review_at`。

## 开放问题

- 怎么可靠地把"这轮 detection 出的错"对应到"正在复习的某个点"？（可用 dedup_key 匹配）
- 没被复习到、但这轮新犯的点，是否也顺带更新？（倾向：新点走 M3-a 的首次入库即可）

## Acceptance Criteria

- [ ] 答对后该点 `mastery_state` 前进、`interval_days` 变长、`next_review_at` 推后
- [ ] 答错后该点计复犯、间隔缩短、退回 to_review

## 依赖

M3-b（`srs.schedule`）+ M3-c（知道"本轮在考哪些点"）。

## 状态：⬜ 待做
