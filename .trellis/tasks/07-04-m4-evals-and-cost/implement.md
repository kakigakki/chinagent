# M4 执行计划

## Step 1：黄金集（本任务的核心资产）
- [ ] 1.1 `backend/evals/golden.jsonl`：~40 条识别 case（分布见 prd R1；负例 ≥10）。
- [ ] 1.2 `backend/evals/golden_review.jsonl`：~12 条判定 case（三种 outcome 均衡）。
- [ ] 1.3 **人工复核**：主会话逐条过一遍中文对错与 must_contain 锚词的辨识度。

## Step 2：跑分 CLI
- [ ] 2.1 指标纯函数（match/precision/recall/F1/误纠率/review 判分）+ `tests/test_eval_metrics.py`。
- [ ] 2.2 `run_detect.py`：加载 → 逐 case 调 detect → 指标 → 用量/成本/延迟汇总 → 控制台报表 + results/*.json。
- [ ] 2.3 验证：`--limit 3` 冒烟（真实调用）；pytest/ruff 全绿。

## Step 3：nano vs mini 对决
- [ ] 3.1 两个模型各全量跑一遍，结果存 results/。
- [ ] 3.2 对比表写进任务 research/model-comparison.md。
- [ ] 3.3 若发现系统性 prompt 问题 → 最多一轮修正后复跑（记录前后）。

## Step 4：定稿与收尾
- [ ] 4.1 模型分工结论：ROADMAP M4 节 + config.py 注释更新（维持 mini or 撤回 nano，写明数据依据）。
- [ ] 4.2 ROADMAP M4 → ✅（含 R5 的 Langfuse 裁剪说明）；README 表同步；prd 勾验收；journal。
- [ ] 4.3 commit（评估工具 / 黄金集+结果 分开或合并均可，小任务不强求）。

## 回滚点
纯增量（新目录 + 数据文件），不碰应用运行时代码——回滚 = 删目录。
