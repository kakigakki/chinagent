"""评估指标纯函数的单测 + 黄金集完整性校验（M4）。

评估工具本身要先可信：匹配/打分逻辑错了，报表再漂亮也是误导。
这里全部不碰 LLM、不碰网络——metrics 是纯函数，黄金集是本地文件。
黄金集的"格式不烂、分布达标（负例≥12、三种 outcome 都有）"也用测试锁住：
以后往里加 case，跑一下 pytest 就知道有没有把数据写坏。

跑：在 backend/ 下 `uv run pytest tests/test_eval_metrics.py -v`。
"""

from pathlib import Path

import pytest

from evals import metrics

# 黄金集位置：tests/ 的上一级是 backend/，旁边就是 evals/。📘[手册:㊱]
EVALS_DIR = Path(__file__).resolve().parent.parent / "evals"


# ── 造数据的小工具（让下面的用例读起来短）────────────────────────────


def _err(type_: str, original: str, correction: str) -> dict:
    """一条"模型预测出的错误"（只造匹配用到的三个字段）。"""
    return {"type": type_, "original": original, "correction": correction}


def _exp(type_: str, must_contain: str) -> dict:
    """一条"黄金集期望"。"""
    return {"type": type_, "must_contain": must_contain}


# ── match_case：期望 ↔ 预测 的匹配规则 ──────────────────────────────


def test_match_hit_via_correction():
    """锚词出现在 correction 里 → 命中。"""
    m = metrics.match_case([_exp("grammar", "一本")], [_err("grammar", "一个书", "一本书")])
    assert m.tp == 1 and not m.fp and not m.fn


def test_match_hit_via_original():
    """锚词出现在 original 里也算命中（假朋友类锚原文，correction 措辞太自由）。"""
    m = metrics.match_case(
        [_exp("false_friend", "大丈夫")], [_err("false_friend", "我大丈夫", "我没事")]
    )
    assert m.tp == 1 and not m.fp and not m.fn


def test_match_requires_same_type():
    """锚词命中但 type 不同 → 不算：既漏检（FN）又误报（FP）。"""
    m = metrics.match_case([_exp("grammar", "一本")], [_err("vocab", "一个书", "一本书")])
    assert m.tp == 0
    assert len(m.fn) == 1
    assert len(m.fp) == 1


def test_match_anchor_missing_is_fn_and_fp():
    """type 相同但锚词没出现 → 同样不算命中。"""
    m = metrics.match_case([_exp("grammar", "一本")], [_err("grammar", "两个狗", "两只狗")])
    assert m.tp == 0 and len(m.fn) == 1 and len(m.fp) == 1


def test_match_is_one_to_one_prediction_not_reused():
    """一条预测不能同时满足两条期望（一对一）。"""
    m = metrics.match_case(
        [_exp("grammar", "一本"), _exp("grammar", "一本")],
        [_err("grammar", "一个书", "一本书")],
    )
    assert m.tp == 1 and len(m.fn) == 1 and not m.fp


def test_match_duplicate_prediction_counts_as_fp():
    """模型把同一个错报两遍 → 第二遍算 FP，不能白拿两个 TP。"""
    m = metrics.match_case(
        [_exp("grammar", "一本")],
        [_err("grammar", "一个书", "一本书"), _err("grammar", "一个书", "应该是一本")],
    )
    assert m.tp == 1 and not m.fn and len(m.fp) == 1


def test_match_negative_case_all_predictions_are_fp():
    """负例（期望为空）上报的任何预测都是 FP。"""
    m = metrics.match_case([], [_err("usage", "早上好", "早上好")])
    assert m.tp == 0 and not m.fn and len(m.fp) == 1


# ── precision / recall / F1 与汇总 ───────────────────────────────────


def test_prf_basic():
    s = metrics.precision_recall_f1(tp=3, fp=1, fn=1)
    assert s["precision"] == 0.75
    assert s["recall"] == 0.75
    assert s["f1"] == 0.75


def test_prf_zero_division_is_zero():
    """一条都没有时分母为 0 → 全部按 0.0 处理（报表不炸）。"""
    s = metrics.precision_recall_f1(tp=0, fp=0, fn=0)
    assert s["precision"] == 0.0 and s["recall"] == 0.0 and s["f1"] == 0.0


def test_aggregate_buckets_fp_by_predicted_type():
    """FP 按预测的 type 归桶（误报视角），TP/FN 按期望的 type 归桶（召回视角）。"""
    m1 = metrics.match_case(
        [_exp("grammar", "一本")],
        [_err("grammar", "一个书", "一本书"), _err("usage", "对不起", "不好意思")],
    )
    m2 = metrics.match_case([_exp("vocab", "听音乐")], [])  # 漏检一条 vocab
    agg = metrics.aggregate([m1, m2])
    assert agg["overall"]["tp"] == 1 and agg["overall"]["fp"] == 1 and agg["overall"]["fn"] == 1
    assert agg["by_type"]["grammar"]["tp"] == 1
    assert agg["by_type"]["usage"]["fp"] == 1
    assert agg["by_type"]["vocab"]["fn"] == 1


def test_false_correction_rate_counts_flagged_negatives():
    """误纠率：只看负例；报几条都算"这句被误纠"，正例不进分母。"""
    pairs = [
        ([], []),  # 负例，干净 → 不计
        ([], [_err("usage", "早上好", "您好")]),  # 负例，被误纠 → 计 1
        ([_exp("grammar", "一本")], [_err("grammar", "一个书", "一本书")]),  # 正例，不进分母
    ]
    fc = metrics.false_correction_rate(pairs)
    assert fc["negatives"] == 2
    assert fc["flagged"] == 1
    assert fc["rate"] == 0.5


def test_percentile_nearest_rank():
    assert metrics.percentile([3.0, 1.0, 2.0], 0.5) == 2.0
    assert metrics.percentile([3.0, 1.0, 2.0], 0.95) == 3.0
    assert metrics.percentile([], 0.5) == 0.0


# ── score_review：三种 expected_outcome + 干扰项 ────────────────────

_CHECK = [{"type": "false_friend", "correction": "信"}]
_USED = [{"item": 1, "outcome": "used_correctly"}]
_RECUR_ERR = [_err("false_friend", "手纸", "信")]


def test_review_used_correctly_passes():
    ok, _ = metrics.score_review(_CHECK, "used_correctly", errors=[], reviews=_USED)
    assert ok


def test_review_used_correctly_contradiction_fails():
    """又判 used_correctly 又在 errors 里报同一点 → 自相矛盾，算错。"""
    ok, _ = metrics.score_review(_CHECK, "used_correctly", errors=_RECUR_ERR, reviews=_USED)
    assert not ok


def test_review_not_attempted_passes_whether_explicit_or_omitted():
    """not_attempted：模型明写 or 干脆没写，对 SRS 效果一样 → 都算对。"""
    explicit = [{"item": 1, "outcome": "not_attempted"}]
    ok1, _ = metrics.score_review(_CHECK, "not_attempted", errors=[], reviews=explicit)
    ok2, _ = metrics.score_review(_CHECK, "not_attempted", errors=[], reviews=[])
    assert ok1 and ok2


def test_review_not_attempted_fails_if_marked_used():
    ok, _ = metrics.score_review(_CHECK, "not_attempted", errors=[], reviews=_USED)
    assert not ok


def test_review_recurrence_passes_when_error_reported():
    """再犯：errors 里有 type 匹配 + 关键词命中的错，且没被判 used_correctly。"""
    ok, _ = metrics.score_review(_CHECK, "recurrence", errors=_RECUR_ERR, reviews=[])
    assert ok


def test_review_recurrence_fails_when_model_misses_it():
    ok, _ = metrics.score_review(_CHECK, "recurrence", errors=[], reviews=[])
    assert not ok


def test_review_recurrence_requires_matching_type_and_keyword():
    """报了个别的错（type 或关键词不匹配）不算抓到再犯。"""
    wrong_type = [_err("grammar", "手纸", "信")]
    ok, _ = metrics.score_review(_CHECK, "recurrence", errors=wrong_type, reviews=[])
    assert not ok


def test_review_distractor_marked_used_fails():
    """干扰项（第 2 项）被判 used_correctly → 会错误升级没复习的点，直接 fail。"""
    checklist = _CHECK + [{"type": "vocab", "correction": "听音乐"}]
    reviews = [{"item": 1, "outcome": "used_correctly"}, {"item": 2, "outcome": "used_correctly"}]
    ok, reason = metrics.score_review(checklist, "used_correctly", errors=[], reviews=reviews)
    assert not ok
    assert "干扰项" in reason


def test_review_invalid_outcome_raises():
    with pytest.raises(ValueError):
        metrics.score_review(_CHECK, "wrong_again", errors=[], reviews=[])


# ── 黄金集完整性：格式 + 分布达标 ────────────────────────────────────


def test_golden_detect_set_integrity():
    cases = metrics.load_jsonl(EVALS_DIR / "golden.jsonl")
    assert len(cases) >= 40, "识别黄金集要 ≥40 条"
    ids = [c["id"] for c in cases]
    assert len(ids) == len(set(ids)), "case id 不能重复"
    for case in cases:
        metrics.validate_detect_case(case)  # 不合规会 raise，pytest 直接红
    negatives = [c for c in cases if c["expected"] == []]
    assert len(negatives) >= 12, "负例（expected 为空）要 ≥12 条——误纠率的分母不能太小"
    # 多轮上下文 case 至少 2 条（检验"只纠最后一条"的规则）。
    multi_turn = [c for c in cases if len(c["messages"]) > 1]
    assert len(multi_turn) >= 2


def test_golden_review_set_integrity():
    cases = metrics.load_jsonl(EVALS_DIR / "golden_review.jsonl")
    assert len(cases) >= 12, "判定黄金集要 ≥12 条"
    ids = [c["id"] for c in cases]
    assert len(ids) == len(set(ids))
    for case in cases:
        metrics.validate_review_case(case)
    # 三种情形都要覆盖（PRD R2），且大致均衡（每种 ≥3）。
    outcomes = [c["expected_outcome"] for c in cases]
    assert set(outcomes) == metrics.VALID_REVIEW_OUTCOMES
    for outcome in metrics.VALID_REVIEW_OUTCOMES:
        assert outcomes.count(outcome) >= 3, f"{outcome} 至少要 3 条"


def test_validate_detect_case_rejects_bad_rows():
    """校验器本身也要测：坏行必须被拦下（否则黄金集烂了测试还绿）。"""
    good = {
        "id": "x",
        "category": "测试",
        "messages": [{"role": "user", "content": "你好"}],
        "expected": [],
    }
    metrics.validate_detect_case(good)  # 不该 raise
    with pytest.raises(ValueError):
        metrics.validate_detect_case({**good, "expected": [{"type": "typo", "must_contain": "x"}]})
    with pytest.raises(ValueError):
        metrics.validate_detect_case(
            {**good, "messages": [{"role": "assistant", "content": "你好"}]}
        )  # 最后一条必须是 user
    with pytest.raises(ValueError):
        metrics.validate_detect_case({**good, "messages": []})


def test_validate_review_case_rejects_bad_rows():
    good = {
        "id": "x",
        "checklist": [{"type": "vocab", "correction": "听音乐"}],
        "message": "你好",
        "expected_outcome": "not_attempted",
    }
    metrics.validate_review_case(good)  # 不该 raise
    with pytest.raises(ValueError):
        metrics.validate_review_case({**good, "expected_outcome": "wrong_again"})
    with pytest.raises(ValueError):
        metrics.validate_review_case({**good, "checklist": []})
