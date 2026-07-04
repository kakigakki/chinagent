# 対話 eval 第一樁：HSK 合規の決定論的チェック

## Goal

対話側 evals の第一歩（機検可能な部分のみ）。固定質問×档位で実応答を取得し、HSK1-2=句数≤2/平均句長≤閾値/ラテン文字ゼロ、HSK5-6=長さ下限等を決定論的に判定。run_level.py 一発で合規率。LLM-judge 型の対話 evals 二期は M5 前と規約。

## Requirements

- `evals/run_level.py`：固定 6 问 × {HSK1, HSK6}，真实调用后跑确定性检查
  （初级=句数≤3/均长≤14字/零拉丁词/零片假名；高级=总长≥40 防敷衍）。阈值刻意比 prompt
  约束宽（eval 别比 prompt 死板）。结果落 results/。
- 检查函数纯化 + 单测（评估器自身可信，M4 教训）。
- **规约**：LLM-judge 型对话 evals（自然度/人设）= 评估二期，M5 开工前建设；
  usage 黄金集扩充同批。提前触发条件=再次出现"对话变傻"反馈。

## Acceptance Criteria

- [x] 首跑合规率 **12/12 = 100%**（今天的 HSK 修复在 6 个话题上全部站住）。
- [x] 检查器单测 7 个；91 passed / ruff 绿。
- [x] 一条命令可回归：`uv run python evals/run_level.py`（12 次调用 ≈ $0.03）。

## Notes

- Keep `prd.md` focused on requirements, constraints, and acceptance criteria.
- Lightweight tasks can remain PRD-only.
- For complex tasks, add `design.md` for technical design and `implement.md` for execution planning before `task.py start`.
