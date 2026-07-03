# detect prompt 語用 few-shot 迭代（evals 駆動の初実戦）

## Goal

M4 evals が暴いた弱区（usage 語用 1/3）を few-shot 追加で改善する 20 分迭代。黄金集全量で前後対比、誤糾率の悪化がないことを確認。

## Requirements

- detect prompt（`prompts/detect.py`）示例区补 1~2 个 usage 正面 few-shot。
- **示例严禁使用黄金集里的案例**（对不起呼店员/没关系答谢/用餐完毕）——考例题会污染评估，
  用别的日语迁移语用错误（如 你/您 敬称、过度书面语「前往」）。
- 可微调 usage 的定义行，但不得放松「可接受口语不算错」的总规则。
- 改后跑全量 `evals/run_detect.py --model gpt-5.4-mini`，与 baseline（usage 召回 1/3、
  误纠率 5.9%、F1 87.0%——修锚后离线重算值）对比。
- 最多迭代两轮，不达标就记录现状收工（M2.9 立的规矩）。

## Acceptance Criteria

- [ ] ✗ **未达成**：usage 最终 1/3 持平（迭代1 曾 2/3，迭代2 回落——跷跷板效应+每类仅3样本噪声大，按两轮上限停手）。深层改善路径记录在 research/before-after.md 遗留节。
- [x] 超额达成：误纠率 5.9%→**0%**；F1 87.0%→**93.0%**，精确率 **100%**（FP 清零，type 分类稳定化保护了 dedup_key）。
- [x] 三次运行对比 research/before-after.md；黄金集第5处锚词修正（us-03）；pytest 49 passed / ruff 全绿。

## Notes

- Keep `prd.md` focused on requirements, constraints, and acceptance criteria.
- Lightweight tasks can remain PRD-only.
- For complex tasks, add `design.md` for technical design and `implement.md` for execution planning before `task.py start`.
