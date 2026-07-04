"""评估指标的纯函数层（M4）。

跑分脚本 run_detect.py 负责"调模型拿预测"，本文件负责"拿预测算指标"。
指标逻辑单独成模块的理由和 services/srs.py 一样：**纯函数好测**——
tests/test_eval_metrics.py 不碰 LLM、不碰网络就能把匹配/打分逻辑锁死。
评估工具本身先可信，它产出的报表才可信。

包含：
- 黄金集加载与校验（load_jsonl / validate_detect_case / validate_review_case）
- 单 case 的期望↔预测匹配（match_case，贪心一对一）
- precision / recall / F1，总体 + 按 type 分桶（aggregate）
- 误纠率（false_correction_rate：负例上报错的比例——最伤体验的指标，PRD 点名单列）
- 复现判定的判分（score_review，三种 expected_outcome）
- 延迟分位数（percentile）

📘 本文件涉及的难语法：⑮ 生成器表达式+next / ㉘ dataclass / ㉟ typing.get_args
   —— 详见 PYTHON_NOTES.md
"""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import get_args

from app.schemas.error import ErrorType

# 从 Literal 类型里把合法值取出来当运行时清单——类型注解和校验清单共用一份真相源，
# schemas 里加新 type 这里自动跟上。📘[手册:㉟]
VALID_ERROR_TYPES: set[str] = set(get_args(ErrorType))
VALID_REVIEW_OUTCOMES = {"used_correctly", "not_attempted", "recurrence"}


# ── 黄金集加载与校验 ─────────────────────────────────────────────────


def load_jsonl(path: Path | str) -> list[dict]:
    """读取 JSONL：一行一个 JSON 对象；空行跳过；带 "_comment" 键的行是文件头注释，跳过。

    JSON 本身不支持注释——用「首几行放 _comment 对象」的土办法把标注标准写进数据文件，
    标准和数据放在一起，改数据时抬头就能看见判据。
    """
    cases: list[dict] = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            if "_comment" in obj:
                continue
            cases.append(obj)
    return cases


def validate_detect_case(case: dict) -> None:
    """校验识别黄金集的一行：字段齐、messages 形状对、expected 的 type 合法。

    不合规就 raise ValueError（消息里带 case id，方便定位是哪一行坏了）。
    tests 里对全部行跑一遍——把「黄金集格式不烂」也用测试锁住。
    """
    cid = case.get("id", "<无 id>")
    for key in ("id", "category", "messages", "expected"):
        if key not in case:
            raise ValueError(f"{cid}: 缺少必填字段 {key}")
    messages = case["messages"]
    if not isinstance(messages, list) or not messages:
        raise ValueError(f"{cid}: messages 必须是非空列表")
    for m in messages:
        if m.get("role") not in {"user", "assistant"}:
            raise ValueError(f"{cid}: role 必须是 user/assistant，得到 {m.get('role')}")
        if not isinstance(m.get("content"), str) or not m["content"]:
            raise ValueError(f"{cid}: content 必须是非空字符串")
    if messages[-1]["role"] != "user":
        raise ValueError(f"{cid}: 最后一条必须是 user（识别只看最后一条用户消息）")
    if not isinstance(case["expected"], list):
        raise ValueError(f"{cid}: expected 必须是列表（空列表 = 负例）")
    for exp in case["expected"]:
        if exp.get("type") not in VALID_ERROR_TYPES:
            raise ValueError(f"{cid}: 非法 type {exp.get('type')!r}")
        if not isinstance(exp.get("must_contain"), str) or not exp["must_contain"]:
            raise ValueError(f"{cid}: must_contain 必须是非空字符串")


def validate_review_case(case: dict) -> None:
    """校验判定黄金集的一行：checklist 1~2 项、outcome 合法。"""
    cid = case.get("id", "<无 id>")
    for key in ("id", "checklist", "message", "expected_outcome"):
        if key not in case:
            raise ValueError(f"{cid}: 缺少必填字段 {key}")
    checklist = case["checklist"]
    if not isinstance(checklist, list) or not (1 <= len(checklist) <= 2):
        raise ValueError(f"{cid}: checklist 必须是 1~2 项的列表")
    for item in checklist:
        if item.get("type") not in VALID_ERROR_TYPES:
            raise ValueError(f"{cid}: 非法 type {item.get('type')!r}")
        if not isinstance(item.get("correction"), str) or not item["correction"]:
            raise ValueError(f"{cid}: correction 必须是非空字符串")
    if not isinstance(case["message"], str) or not case["message"]:
        raise ValueError(f"{cid}: message 必须是非空字符串")
    if case["expected_outcome"] not in VALID_REVIEW_OUTCOMES:
        raise ValueError(f"{cid}: 非法 expected_outcome {case['expected_outcome']!r}")
    # history（可选）：message 之前的对话历史。用来复刻"旧错出现在历史里、最后一条却
    # 干净"的清单污染场景（2026-07-04 实战 bug）——没有历史这个条件复现不出来。
    if "history" in case and (
        not isinstance(case["history"], list)
        or not all(
            isinstance(m, dict) and m.get("role") in ("user", "assistant") and m.get("content")
            for m in case["history"]
        )
    ):
        raise ValueError(f"{cid}: history 必须是 role/content 消息列表")


# ── 期望 ↔ 预测 的匹配（识别指标的地基）─────────────────────────────


@dataclass
class CaseMatch:
    """一个 case 的匹配结果。存"哪几条"而不只是数字——报表要打 pass/fail 明细。📘[手册:㉘]"""

    tp_pairs: list[tuple[dict, dict]] = field(default_factory=list)  # (期望, 命中它的预测)
    fn: list[dict] = field(default_factory=list)  # 漏检：没被任何预测命中的期望
    fp: list[dict] = field(default_factory=list)  # 误报：没对上任何期望的预测

    @property
    def tp(self) -> int:
        return len(self.tp_pairs)


def _hits(expected: dict, predicted: dict) -> bool:
    """单条命中判定（确定性的，不用 LLM judge）：
    type 相等 且 锚词(must_contain)出现在预测的 original **或** correction 里（子串）。

    为什么不精确匹配：correction 措辞有自由度（「一本书」vs「买了一本书」都对），
    但锚词（"一本"）必然出现。锚哪边由黄金集每条自己选（note 里注明）。
    """
    if predicted.get("type") != expected["type"]:
        return False
    needle = expected["must_contain"]
    return needle in predicted.get("original", "") or needle in predicted.get("correction", "")


def match_case(expected: list[dict], predicted: list[dict]) -> CaseMatch:
    """贪心一对一匹配：每条期望从"还没被认领"的预测里找第一条命中的。

    一对一（一条预测只能配一条期望）防两种虚高：
    - 模型把同一个错报了两遍 → 第二遍算 FP，不能白拿两个 TP；
    - 期望有两条同类错、模型只报了一条 → 只算 1 TP + 1 FN，一条预测不能配俩期望。
    黄金集每条锚词都选得有辨识度，贪心顺序基本不影响结果，不值得上最优二分匹配。
    """
    result = CaseMatch()
    remaining = list(predicted)  # 拷贝一份，认领掉的从这里移除
    for exp in expected:
        hit = next((p for p in remaining if _hits(exp, p)), None)  # 📘[手册:⑮]
        if hit is None:
            result.fn.append(exp)
        else:
            remaining.remove(hit)
            result.tp_pairs.append((exp, hit))
    result.fp = remaining
    return result


# ── 指标汇总 ─────────────────────────────────────────────────────────


def precision_recall_f1(tp: int, fp: int, fn: int) -> dict:
    """精确率 / 召回率 / F1。分母为 0（这一类一条都没有）时按 0.0 处理，报表不炸。"""
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
    }


def aggregate(matches: list[CaseMatch]) -> dict:
    """把全部 case 的匹配结果汇总成「总体 + 按 type 分桶」的指标。

    分桶规则：TP/FN 按**期望**的 type 归桶（这一类错抓住了几成 = 召回视角）；
    FP 按**预测**的 type 归桶（模型爱在哪一类上多报 = 误报视角）。
    """
    total_tp = sum(m.tp for m in matches)
    total_fp = sum(len(m.fp) for m in matches)
    total_fn = sum(len(m.fn) for m in matches)

    buckets: dict[str, dict[str, int]] = {}

    def bucket(type_name: str) -> dict[str, int]:
        # setdefault：没有这个桶就先建一个全 0 的（≈ JS 的 obj[k] ??= {...}）。
        return buckets.setdefault(type_name, {"tp": 0, "fp": 0, "fn": 0})

    for m in matches:
        for exp, _pred in m.tp_pairs:
            bucket(exp["type"])["tp"] += 1
        for exp in m.fn:
            bucket(exp["type"])["fn"] += 1
        for pred in m.fp:
            bucket(pred.get("type", "?"))["fp"] += 1

    return {
        "overall": precision_recall_f1(total_tp, total_fp, total_fn),
        "by_type": {
            t: precision_recall_f1(c["tp"], c["fp"], c["fn"]) for t, c in sorted(buckets.items())
        },
    }


def false_correction_rate(pairs: list[tuple[list[dict], list[dict]]]) -> dict:
    """误纠率：在「期望为空」的负例 case 里，模型报出 ≥1 条错误的比例。

    把对的判成错最伤体验（用户明明说对了却被纠），所以 PRD 把它从 precision 里单列。
    分母是**负例 case 数**（不是错误条数）：负例上报 1 条还是 3 条，都是"这句被误纠了"。
    pairs = [(expected, predicted), ...]，直接吃 match 之前的原始对。
    """
    negatives = [(exp, pred) for exp, pred in pairs if not exp]
    flagged = [pred for _exp, pred in negatives if pred]
    rate = len(flagged) / len(negatives) if negatives else 0.0
    return {"negatives": len(negatives), "flagged": len(flagged), "rate": round(rate, 4)}


# ── 复现判定（reviews）的判分 ────────────────────────────────────────


def score_review(
    checklist: list[dict],
    expected_outcome: str,
    errors: list[dict],
    reviews: list[dict],
) -> tuple[bool, str]:
    """给一条复现判定 case 打分，返回 (是否判对, 原因说明——进报表明细)。

    expected_outcome 针对 checklist 第 1 项；第 2 项（如有）是干扰项。
    判分看的是**对 SRS 的实际效果**而不是字面输出：
    - used_correctly ⟺ reviews 里有 {item:1, used_correctly}，且 errors 没再报该点
      （又判"用对了"又报同一点的错，自相矛盾 → 算错）；
    - not_attempted ⟺ 既没被判 used_correctly、errors 里也没再犯该点
      （模型明写 not_attempted 还是干脆没写，对 SRS 都一样：不升级也不降级——等价放行）；
    - recurrence ⟺ 没被判 used_correctly，且 errors 里有该点的再犯——
      再犯的认定复用锚词思路：type 相等 + checklist.correction 作为关键词出现在
      预测的 original 或 correction 里。
    干扰项被判成 used_correctly → 直接 fail（会把用户没复习的点错误升级）。
    """
    target = checklist[0]
    used = any(r.get("item") == 1 and r.get("outcome") == "used_correctly" for r in reviews)
    # 复用 _hits：把 checklist.correction 当 must_contain 用（design 钦定的关键词来源）。
    recurred = any(
        _hits({"type": target["type"], "must_contain": target["correction"]}, e) for e in errors
    )
    distractor_hit = any(
        r.get("item", 0) >= 2 and r.get("outcome") == "used_correctly" for r in reviews
    )
    if distractor_hit:
        return False, "干扰项被误判为 used_correctly"

    if expected_outcome == "used_correctly":
        ok = used and not recurred
    elif expected_outcome == "not_attempted":
        ok = not used and not recurred
    elif expected_outcome == "recurrence":
        ok = not used and recurred
    else:
        raise ValueError(f"非法 expected_outcome: {expected_outcome!r}")
    return ok, f"used_correctly={used} recurrence={recurred}"


# ── 延迟分位数 ───────────────────────────────────────────────────────


def percentile(values: list[float], q: float) -> float:
    """最近邻分位数：排序后取第 round(q·(n-1)) 个。

    样本只有几十条，不值得上线性插值——最近邻足够看出 p50/p95 的量级。空列表返回 0.0。
    """
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = round(q * (len(ordered) - 1))
    return ordered[idx]
