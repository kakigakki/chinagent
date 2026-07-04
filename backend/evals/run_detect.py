"""错误识别 & 复现判定的离线跑分 CLI（M4，docs/prd-evaluation-and-cost.md §4/§5）。

一条命令给出：识别的 precision / recall / F1（总体+分 type）、**误纠率**、
复现判定准确率、本次运行的 token 用量 / 估算成本 / 延迟 p50/p95，
并把完整结果落盘 results/<model>-<UTC 时间戳>.json（结果入 git——
nano vs mini 对决、prompt 改前改后的对比全靠这些历史文件）。

用法（在 backend/ 下）：
    uv run python evals/run_detect.py                        # 全量（识别 40 + 判定 12）
    uv run python evals/run_detect.py --model gpt-5.4-nano   # 指定识别模型（对决用）
    uv run python evals/run_detect.py --limit 3 --verbose    # 抽前 3 条冒烟 + 逐 case 明细
    uv run python evals/run_detect.py --detect-only          # 只跑识别（--review-only 只跑判定）

设计要点（任务 design.md）：
- **不改应用代码**就拿到 token 用量：不走 services.detect_errors（它只返回解析结果），
  而是直接借 app.llm.client 的 instructor 客户端调 create_with_completion——它比 create
  多返回一个「原始 completion」，里面带 usage。借的是私有函数（下划线开头）：离线评估
  工具和应用同库同进程，允许这种越界，但要像这样写明理由。调用参数（temperature /
  max_completion_tokens / max_retries）与 complete_structured 保持一致，保证测的就是线上行为。
- 匹配/打分逻辑全在 evals/metrics.py（纯函数，单测锁死）；本文件只管调模型和攒报表。
- 顺序执行不并发：全量 52 次调用几分钟跑完，简单 > 快。
- 退出码恒为 0：这是报表不是 CI 闸门（指标差也要看到报表；将来想设阈值再加）。

📘 本文件涉及的难语法：㉞ argparse / ㊱ pathlib.Path —— 详见 PYTHON_NOTES.md
"""

# 让 `uv run python evals/run_detect.py` 直接可跑：以脚本方式启动时 sys.path[0] 是 evals/，
# `import app` / `import evals` 都会找不到——先把 backend/ 插到模块搜索路径最前面。
# 因此下面的 import 必须晚于这两行，每行加 noqa: E402 告诉 ruff 是故意的。📘[手册:㊱]
import sys
from pathlib import Path

_BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_BACKEND_DIR))

import argparse  # noqa: E402  📘[手册:㉞]
import json  # noqa: E402
import time  # noqa: E402
from datetime import UTC, datetime  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.llm.client import _STRUCTURED_TEMPERATURE, _get_instructor_openai  # noqa: E402
from app.models.error import StoredError  # noqa: E402
from app.prompts.detect import build_detect_prompt  # noqa: E402
from app.schemas.error import DetectOutput, ErrorList  # noqa: E402
from evals import metrics  # noqa: E402

# ── 价目表（美元 / 100 万 token）：(输入价, 输出价) ─────────────────────
# 2026-07 OpenAI 官方价：https://platform.openai.com/docs/pricing
# 不在表里的模型 → 成本报 "未知"（延迟和 F1 照常算，缺价目不挡主指标）。
_PRICES_USD_PER_MTOKEN: dict[str, tuple[float, float]] = {
    "gpt-5.4-nano": (0.20, 1.25),
    "gpt-5.4-mini": (0.75, 4.50),
    "gpt-5.4": (2.50, 15.00),
}


def _estimate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float | None:
    """按价目表估算本次运行的花费（美元）。模型不在表里就返回 None（报表打 "未知"）。"""
    prices = _PRICES_USD_PER_MTOKEN.get(model)
    if prices is None:
        return None
    input_price, output_price = prices
    return (prompt_tokens * input_price + completion_tokens * output_price) / 1_000_000


def _usage_tokens(completion) -> tuple[int | None, int | None]:
    """从原始 completion 里抠 token 用量；形状不确定用 getattr 兜底。📘[手册:㉔]

    注意：instructor 校验失败重试时，只返回**最后一次**的 completion——重试烧掉的
    token 拿不到，成本会被略微低估（线上 Langfuse 记的是每次调用，那边是准的）。
    """
    usage = getattr(completion, "usage", None)
    if usage is None:
        return None, None
    return getattr(usage, "prompt_tokens", None), getattr(usage, "completion_tokens", None)


def _checklist_rows(items: list[dict]) -> list[StoredError]:
    """把黄金集里的 checklist 项造成 StoredError（build_detect_prompt 的参数类型）。

    build_detect_prompt 只用 row.correction / row.type，其余字段填占位值即可。
    SQLModel 的类不 add 进 Session 就只是个普通对象——这里不建库、不落盘。
    """
    return [
        StoredError(
            user_id="eval",
            type=item["type"],
            original="",
            correction=item["correction"],
            explanation="",
            dedup_key="",
        )
        for item in items
    ]


def _call_detect(client, model: str, messages: list[dict], checklist: list[StoredError]):
    """调一次识别（复刻 complete_structured 的 OpenAI 路径 + create_with_completion 拿 usage）。

    返回 (解析结果, 耗时秒, prompt_tokens, completion_tokens)。
    checklist 为空 → ErrorList（和线上零清单路径一致）；非空 → DetectOutput（多要 reviews）。
    """
    prompt = build_detect_prompt(checklist)
    full_messages = [{"role": "system", "content": prompt}, *messages]  # 📘[手册:⑧]
    response_model = DetectOutput if checklist else ErrorList
    started = time.perf_counter()  # 单调时钟，量间隔专用（不受系统改时间影响）
    result, completion = client.chat.completions.create_with_completion(
        model=model,
        messages=full_messages,
        response_model=response_model,
        max_retries=2,
        temperature=_STRUCTURED_TEMPERATURE,
        max_completion_tokens=2048,
    )
    elapsed = time.perf_counter() - started
    prompt_tokens, completion_tokens = _usage_tokens(completion)
    return result, elapsed, prompt_tokens, completion_tokens


def _parse_args() -> argparse.Namespace:
    """命令行参数。argparse 是标准库的 CLI 解析器（自动生成 --help）。📘[手册:㉞]"""
    parser = argparse.ArgumentParser(description="错误识别/复现判定 跑分（M4 evals）")
    parser.add_argument("--model", help="识别模型（默认用 settings.detect_model，如 gpt-5.4-mini）")
    parser.add_argument("--limit", type=int, help="每个集只抽前 N 条（冒烟/省钱用）")
    parser.add_argument("--verbose", action="store_true", help="打印每 case 的明细")
    parser.add_argument("--detect-only", action="store_true", help="只跑识别集")
    parser.add_argument("--review-only", action="store_true", help="只跑判定集")
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    if settings.provider != "openai":
        # 评估的对决双方是 gpt-5.4-nano / mini；Anthropic 路径拿 usage 的姿势不同，暂不支持。
        sys.exit("run_detect 目前只支持 openai 供应商（LLM_PROVIDER=openai）")
    if args.model:
        # pydantic v2 模型默认允许属性赋值；@property detect_model 会即时反映新值。
        settings.chinagent_detect_model = args.model
    model = settings.detect_model
    # 跑前自证生效模型——避免"以为在测 nano 其实在测 mini"的乌龙。
    print(
        f"[eval] 识别模型: {model}（provider={settings.provider}，tracing={'开' if settings.tracing_enabled else '关'}）"
    )

    client = _get_instructor_openai()
    evals_dir = Path(__file__).resolve().parent

    # 全场共用的用量/延迟累加器（识别 + 判定加一起——都是这次评估花的钱）。
    latencies: list[float] = []
    total_prompt_tokens = 0
    total_completion_tokens = 0
    calls = 0
    usage_missing = 0

    def record_usage(elapsed: float, ptok: int | None, ctok: int | None) -> None:
        nonlocal total_prompt_tokens, total_completion_tokens, calls, usage_missing
        calls += 1
        latencies.append(elapsed)
        if ptok is None or ctok is None:
            usage_missing += 1  # 兜底：拿不到 usage 只影响成本，不挡 F1/延迟
        else:
            total_prompt_tokens += ptok
            total_completion_tokens += ctok

    # ── 识别集 ───────────────────────────────────────────────────────
    detect_report: dict | None = None
    if not args.review_only:
        cases = metrics.load_jsonl(evals_dir / "golden.jsonl")
        if args.limit:
            cases = cases[: args.limit]
        print(f"\n== 错误识别（golden.jsonl，{len(cases)} 条）==")
        matches: list[metrics.CaseMatch] = []
        pairs: list[tuple[list[dict], list[dict]]] = []
        case_rows: list[dict] = []
        failures = 0
        for case in cases:
            try:
                result, elapsed, ptok, ctok = _call_detect(client, model, case["messages"], [])
            except Exception as exc:  # 一条挂了别拖垮整场（前面的钱已经花了）——记下、继续
                print(f"  !! {case['id']} 调用失败: {exc}")
                case_rows.append({"id": case["id"], "call_error": str(exc)})
                failures += 1
                continue
            record_usage(elapsed, ptok, ctok)
            predicted = [e.model_dump() for e in result.errors]
            m = metrics.match_case(case["expected"], predicted)
            matches.append(m)
            pairs.append((case["expected"], predicted))
            passed = not m.fn and not m.fp
            case_rows.append(
                {
                    "id": case["id"],
                    "category": case["category"],
                    "passed": passed,
                    "predicted": predicted,
                    "missed": m.fn,  # 漏检的期望
                    "extra": m.fp,  # 多报的预测
                    "elapsed_s": round(elapsed, 3),
                }
            )
            mark = "PASS" if passed else "FAIL"
            print(f"  {case['id']:<8} {mark}  ({elapsed:.1f}s)")
            if args.verbose and not passed:
                if m.fn:
                    print(f"       漏检: {m.fn}")
                if m.fp:
                    print(
                        f"       误报: {[{'type': p['type'], 'original': p['original'], 'correction': p['correction']} for p in m.fp]}"
                    )
        agg = metrics.aggregate(matches)
        fc = metrics.false_correction_rate(pairs)
        detect_report = {
            "n": len(cases),
            "call_failures": failures,
            **agg,
            "false_correction": fc,
            "cases": case_rows,
        }
        o = agg["overall"]
        print(
            f"  ─ 总体: P={o['precision']:.1%} R={o['recall']:.1%} F1={o['f1']:.1%} (TP={o['tp']} FP={o['fp']} FN={o['fn']})"
        )
        for t, s in agg["by_type"].items():
            print(
                f"    {t:<13} P={s['precision']:.1%} R={s['recall']:.1%} F1={s['f1']:.1%} (TP={s['tp']} FP={s['fp']} FN={s['fn']})"
            )
        print(
            f"  ─ 误纠率: {fc['flagged']}/{fc['negatives']} = {fc['rate']:.1%}（负例上报了错的比例）"
        )

    # ── 判定集 ───────────────────────────────────────────────────────
    review_report: dict | None = None
    if not args.detect_only:
        cases = metrics.load_jsonl(evals_dir / "golden_review.jsonl")
        if args.limit:
            cases = cases[: args.limit]
        print(f"\n== 复现判定（golden_review.jsonl，{len(cases)} 条）==")
        case_rows = []
        passed_count = 0
        failures = 0
        for case in cases:
            checklist = _checklist_rows(case["checklist"])
            # history（可选）在前、message 是最后一条——复刻"旧错在历史里"的污染场景。
            messages = [*case.get("history", []), {"role": "user", "content": case["message"]}]
            try:
                result, elapsed, ptok, ctok = _call_detect(client, model, messages, checklist)
            except Exception as exc:
                print(f"  !! {case['id']} 调用失败: {exc}")
                case_rows.append({"id": case["id"], "call_error": str(exc)})
                failures += 1
                continue
            record_usage(elapsed, ptok, ctok)
            errors = [e.model_dump() for e in result.errors]
            # 零清单路径返回 ErrorList（没有 reviews 字段），getattr 兜底成空列表。📘[手册:㉔]
            reviews = [r.model_dump() for r in getattr(result, "reviews", [])]
            ok, reason = metrics.score_review(
                case["checklist"], case["expected_outcome"], errors, reviews
            )
            passed_count += ok
            case_rows.append(
                {
                    "id": case["id"],
                    "expected_outcome": case["expected_outcome"],
                    "passed": ok,
                    "reason": reason,
                    "errors": errors,
                    "reviews": reviews,
                    "elapsed_s": round(elapsed, 3),
                }
            )
            mark = "PASS" if ok else "FAIL"
            print(
                f"  {case['id']:<8} {mark}  期望={case['expected_outcome']:<15} {reason}  ({elapsed:.1f}s)"
            )
            if args.verbose and not ok:
                print(f"       errors={errors} reviews={reviews}")
        scored = len(cases) - failures
        accuracy = passed_count / scored if scored else 0.0
        review_report = {
            "n": len(cases),
            "call_failures": failures,
            "passed": passed_count,
            "accuracy": round(accuracy, 4),
            "cases": case_rows,
        }
        print(f"  ─ 判定准确率: {passed_count}/{scored} = {accuracy:.1%}")

    # ── 用量 / 成本 / 延迟 ───────────────────────────────────────────
    cost = _estimate_cost(model, total_prompt_tokens, total_completion_tokens)
    cost_text = f"${cost:.4f}" if cost is not None else "未知（模型不在价目表）"
    p50 = metrics.percentile(latencies, 0.50)
    p95 = metrics.percentile(latencies, 0.95)
    print("\n== 用量 / 成本 / 延迟 ==")
    print(f"  调用数 {calls}（usage 缺失 {usage_missing}）")
    print(f"  prompt_tokens Σ{total_prompt_tokens}  completion_tokens Σ{total_completion_tokens}")
    print(f"  估算成本 {cost_text}   延迟 p50={p50:.2f}s p95={p95:.2f}s")

    # ── 结果落盘（对比历史用；文件入 git）────────────────────────────
    payload = {
        "ran_at": datetime.now(UTC).isoformat(),
        "model": model,
        "args": {
            "limit": args.limit,
            "detect_only": args.detect_only,
            "review_only": args.review_only,
        },
        "detect": detect_report,
        "review": review_report,
        "usage": {
            "calls": calls,
            "usage_missing": usage_missing,
            "prompt_tokens": total_prompt_tokens,
            "completion_tokens": total_completion_tokens,
            "estimated_cost_usd": cost,
            "latency_p50_s": round(p50, 3),
            "latency_p95_s": round(p95, 3),
        },
    }
    results_dir = evals_dir / "results"
    results_dir.mkdir(exist_ok=True)  # 📘[手册:㊱]
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out_path = results_dir / f"{model}-{stamp}.json"
    # ensure_ascii=False：中文按原样写进文件（默认会转成 \uXXXX，肉眼没法读）。
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n结果已写入 {out_path.relative_to(_BACKEND_DIR)}")


if __name__ == "__main__":  # 📘[手册:⑫]
    main()
