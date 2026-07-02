# M3-b SRS 调度器 + 单测

## Goal

给每个错误点加 SRS（间隔重复）状态，并写一个**纯函数**调度器决定"下次什么时候再考"。纯函数=不碰 DB/真实时钟，极易单测。

## 算法

简化版 SM-2：对话场景只有"这次又犯没犯"二元信号（correct: bool），不用 0–5 打分。
- 答对：间隔 ×ease（首次从 1 天起），ease +bonus，间隔≥21 天判 mastered
- 答错：间隔重置半天，ease −penalty（下限 1.3），退回 to_review
参数集中在 `srs.py` 顶部，将来按 M4 评估调。

## Acceptance Criteria

- [x] `srs.py` 提供 `SrsState`(dataclass) + `initial_state(now)` + `schedule(state, correct, now)`
- [x] `StoredError` 加 `mastery_state / ease_factor / interval_days / next_review_at`(索引)
- [x] pytest 单测覆盖：初始态立刻到期 / 首答对起步 1 天 / 连对间隔递增到 mastered / 答错重置退回 / 系数不破下限
- [x] `uv run pytest` 全绿（5 passed）

## 改动文件

- `backend/app/services/srs.py`（新）
- `backend/app/models/error.py` — 加 4 个 SRS 字段
- `backend/pyproject.toml` — pytest dev 依赖 + `[tool.pytest.ini_options]`（pythonpath="."）
- `backend/tests/test_srs.py`（新）
- `backend/PYTHON_NOTES.md` — 补 ㉘ @dataclass、㉙ datetime+timedelta

## ⚠️ 遗留

`srs.schedule` 目前**还没人调用**——接进对话闭环是 M3-d 的事。

## 状态：✅ 完成（改动在工作区，未提交）
