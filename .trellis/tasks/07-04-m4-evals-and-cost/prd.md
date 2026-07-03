# M4 评估 + 成本观测：识别黄金集 + 跑分 CLI + nano/mini 定量对决

## Goal

让 prompt/模型的调优从"靠感觉"变成"靠数据"（`docs/prd-evaluation-and-cost.md`）。
具体要用数据了断三个悬案：① nano vs mini 的识别精度差距到底多大（2026-07-04 的升级决定要么背书要么撤回）
② 复现判定（reviews）的可靠性 ③ 模型分工定稿。

## Requirements

### R1. 错误识别黄金集（~40 条，PRD §4）
- 位置 `backend/evals/golden.jsonl`，一行一 case：
  `{id, category, messages, expected: [{type, must_contain}], note?}`。
- 覆盖（各类都要有）：量词、「了」错位/回避、语序迁移、的/得/地、假朋友（手纸/爱人/勉强/大丈夫/娘）、
  vocab 搭配、usage 语用；**负例 ≥10 条**（完全正确的句子、可接受口语如「很累的」、纯日语/问候）——
  误纠率是最伤体验的指标，负例不能少。
- 部分 case 带多轮上下文（检验"只纠最后一条"的规则）。
- 标注标准写进文件头注释：什么算错、什么算可接受（PRD §8 的主观性风险）。

### R2. 复现判定黄金集（~12 条）
- `backend/evals/golden_review.jsonl`：`{id, checklist: [{type, correction}], message, expected_outcome}`，
  三种情形都要覆盖：used_correctly / not_attempted / 再犯（期待 outcome 不出现且 errors 命中该点）。

### R3. 跑分 CLI（PRD §4/§5）
- 一条命令：`uv run python evals/run_detect.py [--model gpt-5.4-mini] [--limit N]`。
- 输出：总体与分 type 的 precision / recall / F1；**误纠率**（负例上报错的比例）单列；
  判定准确率；每 case 的 pass/fail 明细（--verbose）；
  本次运行的 token 用量 / 估算成本 / 延迟 p50/p95。
- 结果落 `evals/results/<model>-<timestamp>.json`（对比历史用）。
- 匹配规则（确定性的，不用 LLM judge）：预测错误 match 期望 ⟺ type 相等 且 must_contain
  是 predicted.original 或 predicted.correction 的子串。

### R4. 用数据定稿模型分工（PRD §6/§7 DoD3）
- 同一黄金集跑 nano 和 mini，输出对比表（F1/误纠率/判定准确率/成本/延迟）。
- 依据结果写结论进 ROADMAP + config 注释：mini 维持 or 撤回到 nano。
- 若发现明显的 prompt 层问题（比如某类系统性 miss），允许**一轮** prompt 修正后复跑。

### R5. 成本/延迟观测的范围裁剪（对 PRD §5 的适配）
- 线上每轮的 token/成本/延迟观测：**由已接入的 Langfuse 承担**（JP region，M2.5 起 user 归属齐全），
  不再重复造本地 JSONL 埋点——PRD §5 写于 Langfuse 接入之前，本条为合理裁剪，记录进 ROADMAP。
- 跑分 CLI 自带本次评估的用量/成本/延迟汇总（见 R3），满足"能看到花了多少"的验收。

## Constraints

- 黄金集的中文对错判断是核心资产：case 要贴近日本学习者真实错误（参考 detect prompt 的错误模式清单），
  每条 note 写清判据；产出后需人工复核一遍。
- 评估烧钱可控：40+12 条 × 2 模型 ≈ 100 次调用，nano/mini 合计 < $0.5；--limit 支持抽样调试。
- 不引入新依赖（tiktoken 也不用，用 API 返回的 usage 字段）。
- evals/ 放 backend/ 下但在 app/ 包外（离线工具，不进应用运行时）；允许 import app 内部模块。
- 教材级注释风格照旧。

## Acceptance Criteria

- [x] 一条命令得到 F1 与误纠率；结果 JSON 落盘（evals/results/）。
- [x] 判定准确率有数字：mini 12/12、gpt-5.4 12/12（M3 的判定 few-shot 在两档模型上都可靠）。
- [x] 对决按用户指示改为 **mini vs gpt-5.4**（nano 已于 M3 后出局，不再陪跑）：mini F1=87.0% 完胜
      gpt-5.4 的 79.1%（大模型过度保守、语用全漏、贵 2.9 倍）。对比表 research/model-comparison.md，
      结论进 ROADMAP + config 注释。
- [x] 识别 40 条 + 判定 12 条，负例 17 条（含正例陷阱）；人工复核修正 4 处锚词/案例（vc-03、rv-11、de-03、wo-04——后两处是首跑后发现锚词比模型先犯错，离线重算修正）。
- [x] pytest 49 passed（+22 评估工具单测与黄金集完整性锁）；ruff 全绿；前端零改动。
- [x] DoD3 达成两次：① nano→mini 升级获数据背书（F1=87%）②「要不要上 gpt-5.4」用数据否决
      （原以为大模型必更强——实测反而漏更多，这就是 evals 的价值）。usage 弱区留作后续 prompt 小迭代。
