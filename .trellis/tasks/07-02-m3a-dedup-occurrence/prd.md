# M3-a 去重 + occurrence_count

## Goal

M2.5 是"流水账"（每犯一次插一行）。M3-a 改成**按错误点聚合**：同一错误点复犯 → 累计次数，不重复插行。这是"区分首犯 vs 复犯"的地基。

## 去重键（已拍板）

`dedup_key = f"{type}|{归一化(correction)}"`。归一化 = 去所有空白 + 去句末标点。
→ 同一个"正确说法"被反复纠正 = 同一个错误点。

## Acceptance Criteria

- [x] 同一错误点犯 N 次 → 库里 1 行、`occurrence_count = N`
- [x] 不同正确说法 → 另起一行
- [x] 同一批(detect 一次返回多条)里出现相同错误点也能正确累计（靠 SQLAlchemy autoflush）
- [x] `/detect` 路由无需改动，`save_errors` 内部自动去重

## 改动文件

- `backend/app/models/error.py` — `StoredError` 加 `dedup_key`(索引) / `occurrence_count` / `first_seen_at` / `last_seen_at`，去掉 `created_at`
- `backend/app/services/error_store.py` — 新增 `_normalize` / `_dedup_key`；`save_errors` 改 UPSERT；`list_errors` 改按 `last_seen_at` 倒序

## 验证

内存库实跑：同一说法 5 次(含标点/空格变体+同批两条) → 1 行 count=5；不同说法 → 另 1 行 count=1。

## 状态：✅ 完成（改动在工作区，未提交）
