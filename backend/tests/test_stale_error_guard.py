"""detect 的"翻旧账"硬防线测试（2026-07-04 实战 bug）。

场景：带「待复现清单」时模型会把**历史消息**里犯过的错重报一遍（用户说「不方便」
却弹出上一轮的「工作里的安排」纠错卡）。防线 = original 不是最后一条用户消息的
子串就丢弃（services/errors._keep_only_last_message_errors）。
"""

from app.schemas.error import DetectOutput, ErrorRecord
from app.services import errors as errors_service


def _err(original: str) -> ErrorRecord:
    return ErrorRecord(
        type="grammar",
        original=original,
        correction="工作上的安排",
        explanation="『里』より『上』が自然です",
    )


def test_stale_error_from_history_is_dropped():
    """实战案例复刻：错误片段只在历史里、不在最后一条 →被丢弃；判定字段原样保留。"""
    messages = [
        {"role": "user", "content": "是工作里的安排"},
        {"role": "assistant", "content": "哦，明白了。那方便交换一下名片吗？"},
        {"role": "user", "content": "不方便"},
    ]
    raw = DetectOutput(errors=[_err("工作里的安排")], beat_completed=True)
    result = errors_service._keep_only_last_message_errors(raw, messages)
    assert result.errors == []  # 旧账被丢弃
    assert result.beat_completed is True  # 其它字段不受牵连


def test_error_in_last_message_is_kept_even_with_spaces():
    """片段确实在最后一条里 → 保留；模型丢/加空格也不误杀（比对前去空白）。"""
    messages = [{"role": "user", "content": "这是 工作里的安排 没错"}]
    raw = DetectOutput(errors=[_err("工作里的 安排")])
    result = errors_service._keep_only_last_message_errors(raw, messages)
    assert len(result.errors) == 1


def test_detect_errors_applies_guard(monkeypatch):
    """集成：detect_errors 的正常返回路径必须过防线（monkeypatch 掉真实 LLM 调用）。"""

    def fake_structured(messages, prompt, response_model, user_id=None):
        return DetectOutput(errors=[_err("工作里的安排"), _err("不方便")])

    monkeypatch.setattr(errors_service, "complete_structured", fake_structured)
    result = errors_service.detect_errors(
        [{"role": "user", "content": "不方便"}],
        checklist=None,
        beat=None,
    )
    # 「工作里的安排」不在最后一条 → 丢；「不方便」在 → 留。
    assert [e.original for e in result.errors] == ["不方便"]
