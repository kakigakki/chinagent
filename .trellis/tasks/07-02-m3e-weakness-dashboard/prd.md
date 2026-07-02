# M3-e 弱点仪表盘（MVP 文字版）

## Goal

让用户**感知到**"它记得我的错 + 我在进步"（FR11）。MVP 不做花哨可视化，先出文字概览 + 错题本。

## 计划（草案）

1. 后端 `GET /errors/summary`：聚合查询 — 各 `mastery_state` 计数、top 复犯点（按 `occurrence_count` 排序）、本周复习了 N 个点。
2. 前端错题本页/侧栏：展示错误点列表（原话/正确说法/解释/`occurrence_count`/掌握度），以及 summary 概览。
3. 复用现有 `/errors` 或扩展它把 `occurrence_count` / `mastery_state` 吐给前端（M3-a/b 已存这些字段，只是还没暴露）。

## Acceptance Criteria

- [ ] 能看到"本周复习 N 个点"、各掌握度计数、top 复犯点
- [ ] 前端错题本能看到每个点的犯错次数与掌握进度

## 依赖

M3-a（`occurrence_count`）+ M3-b（`mastery_state`）字段（✅ 已就位）。

## 状态：⬜ 待做（P2）
