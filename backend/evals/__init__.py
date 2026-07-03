"""离线评估工具（M4）。放在 app/ 包外：它不进应用运行时，只是"拿数据给应用打分"的旁路工具。

- golden.jsonl / golden_review.jsonl：人工标注的黄金集（错误识别 / 复现判定）
- metrics.py：指标纯函数（匹配、P/R/F1、误纠率、判定打分）——单测锁死，见 tests/test_eval_metrics.py
- run_detect.py：跑分 CLI（真正调 LLM 的只有它）
- results/：每次跑分落一个 JSON，入 git 当学习记录（nano vs mini、prompt 改前改后全靠它对比）
"""
