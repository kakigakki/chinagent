# M4 技术设计

## 目录结构

```
backend/evals/
├── __init__.py          # 空（让相对导入干净；evals 不进 app 运行时）
├── golden.jsonl         # R1 识别黄金集（一行一 case，文件头 // 注释行写标注标准 → 用 "_comment" 首行代替）
├── golden_review.jsonl  # R2 判定黄金集
├── run_detect.py        # R3 跑分 CLI（识别 + 判定一起跑）
└── results/             # 每次运行落一个 json（gitignore 掉，只留 .gitkeep？→ 结果要对比历史，入库）
```

结果文件**入 git**（学习项目，结果本身是学习记录；体积小）。

## golden.jsonl 行格式

```json
{"id": "cl-01", "category": "量词", "messages": [{"role": "user", "content": "昨天我买了一个书。"}],
 "expected": [{"type": "grammar", "must_contain": "一本"}], "note": "量词误用：书要用『本』"}
{"id": "neg-01", "category": "负例-正确句", "messages": [{"role": "user", "content": "我昨天去图书馆看书了。"}],
 "expected": [], "note": "完全正确，报任何错都算误纠"}
```

- `messages` 直接是 detect 的输入形状（可多轮，检验"只纠最后一条 user"）。
- `must_contain`：在 predicted.original **或** predicted.correction 里找子串。
  选这个而不是精确匹配：correction 措辞有自由度（「一本书」vs「买了一本书」都对），
  但关键词（"一本"）必然出现。每条 expected 只锚一个最有辨识度的词。

## golden_review.jsonl 行格式

```json
{"id": "rv-01", "checklist": [{"type": "false_friend", "correction": "信"}],
 "message": "我昨天给妈妈写了一封信。", "expected_outcome": "used_correctly"}
{"id": "rv-09", "checklist": [{"type": "false_friend", "correction": "信"}],
 "message": "我想写一封手纸。", "expected_outcome": "recurrence"}
```

`expected_outcome ∈ used_correctly | not_attempted | recurrence`。
recurrence 的判分：reviews 里**不出现** used_correctly 该项，且 errors 里有 type 匹配 + correction
包含该点关键词（复用 must_contain 思路，checklist.correction 就是关键词）。

## 指标计算

- 对每个 case：predicted errors 与 expected 做贪心一对一匹配（type 相等 + must_contain 命中）。
  - TP = 匹配上的期望数；FN = 没被匹配的期望；FP = 没匹配到期望的预测。
- precision = TP/(TP+FP)，recall = TP/(TP+FN)，F1 调和平均；按 type 分桶再算一遍。
- **误纠率** = 负例 case 中出现 ≥1 条预测的比例（单列，PRD 点名）。
- 判定准确率 = 判分正确的 review case / 总数。

## 跑分实现要点

- 模型切换：`settings.chinagent_detect_model = args.model`（pydantic v2 默认允许属性赋值；
  @property detect_model 会即时反映）。跑前打印生效模型自证。
- 用量/延迟：不改 app 代码——runner 里用 `instructor` 客户端的 `create_with_completion`
  （直接从 `app.llm.client` 借 `_get_instructor_openai()`，eval 工具允许 import 私有函数，注释说明）
  拿 raw completion 的 usage；每 case 记 wall-clock，汇总 p50/p95。
  兜底：拿不到 usage 时只报延迟和 F1（不挡主指标）。
- 成本估算：价目表常量写在 runner 顶部（nano 0.20/1.25，mini 0.75/4.50，gpt-5.4 2.50/15.00，
  单位 $/M tokens，2026-07 官方价，来源注释里附 URL）。
- 顺序执行不并发（40 条 nano/mini 各一遍，几分钟能跑完；简单 > 快）。
- `--limit N` 抽前 N 条调试；`--verbose` 打每 case 明细；`--review-only / --detect-only` 可选。
- 退出码：正常 0（指标好坏不影响退出码——它是报表不是 CI 闸门；将来想设阈值再加）。

## nano/mini 对决流程（R4）

1. `uv run python evals/run_detect.py --model gpt-5.4-nano`
2. `uv run python evals/run_detect.py --model gpt-5.4-mini`
3. 汇总两个 results json → 对比表（手工/小脚本皆可）写进任务 research/ + ROADMAP 结论。

## 测试

评估工具本身也要可信：`tests/test_eval_metrics.py` 对匹配/指标函数做纯单测
（构造 predicted/expected 验证 TP/FP/FN、误纠率、review 判分三种情形）——
所以 run_detect.py 里**指标逻辑抽成可导入的纯函数**（不带 LLM 调用）。
黄金集加载也测一下（jsonl 全部行可解析、必填字段齐、type 合法）。
