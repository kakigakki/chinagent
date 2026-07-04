"""错误识别业务（M2）：对话之后追加一次结构化调用，把用户中文里的错误挑成结构化列表。

单独一层（与对话生成解耦）的好处：各用各的 prompt、可单独评估(M4)、可控成本（用便宜小模型）、
结构化结果之后能直接喂给错误记忆引擎（M2.5 落库 / M3 复现）。

M3-d 起支持带「待复现清单」（checklist）：识别之余顺带判定用户是否正确用上了清单里的点
（判定结果 → SRS 升级）。清单挂在这次调用上而不是单独再调一次 LLM——省一次调用成本。
M3.1 起还能带「当前场景节点」（beat）：顺带判定用户是否完成了节点期待（beat_completed
→ 前端推进 beat 指针）。同样搭这次调用的便车，零新增成本。

数据形状(ErrorRecord/ErrorList/DetectOutput) 在 app/schemas/error.py。

📘 本文件涉及的难语法：⑬ try/except —— 详见 PYTHON_NOTES.md
"""

from app.llm import complete_structured
from app.models.error import StoredError
from app.prompts import build_detect_prompt
from app.schemas.error import DetectOutput, ErrorList
from app.schemas.script import Beat


def detect_errors(
    messages: list[dict],
    user_id: str | None = None,
    checklist: list[StoredError] | None = None,
    beat: Beat | None = None,
) -> DetectOutput:
    """对 messages（含最近一条用户发言）做错误识别，返回经过校验的 DetectOutput。

    直接把想要的 Pydantic 类当成"输出形状"交给 complete_structured()，
    instructor 负责生成 schema、解析、Pydantic 校验、失败重试。
    user_id 仅用于把这次调用归到对应用户的 Langfuse trace（可选）。

    双路径（按 checklist / beat 有无切换，别给小模型加白工）：
    - 都没有 → 原 prompt + ErrorList：和 M2.9 完全一致，不逼模型输出 reviews/beat_completed。
    - 任一存在 → 追加对应小节的 prompt + DetectOutput：多要「答对判定」和/或「节点判定」。

    出错兜底：识别只是"锦上添花"，任何异常都不该让主流程崩，所以兜底成空结果
    （beat_completed 也兜成 None：宁可这轮不推进指针，也别乱推进）。📘[手册:⑬]
    """
    checklist = checklist or []
    prompt = build_detect_prompt(checklist, beat)
    try:
        if checklist or beat is not None:
            result = complete_structured(messages, prompt, DetectOutput, user_id=user_id)
        else:
            # 老路径返回的是 ErrorList，统一包装成 DetectOutput（reviews 默认空），调用方形状唯一。
            old = complete_structured(messages, prompt, ErrorList, user_id=user_id)
            result = DetectOutput(errors=old.errors)
        return _keep_only_last_message_errors(result, messages)
    except Exception:
        return DetectOutput(errors=[])


def _keep_only_last_message_errors(result: DetectOutput, messages: list[dict]) -> DetectOutput:
    """代码硬防线（2026-07-04 实战 bug）：只保留「片段确实出现在最后一条用户消息里」的错误。

    prompt 里"只分析最后一条"说得再狠，模型偶尔还是会翻旧账——尤其带「待复现清单」时，
    会把历史消息里犯过的错重报一遍（用户说「不方便」却弹出上一轮的「工作里的安排」卡）。
    prompt 是软约束，这里是硬校验：original 本来就要求"照抄"，照抄的片段必然是
    最后一条消息的子串——不是子串的，一律丢弃。比对前去掉空白（模型偶尔会丢/加空格）。
    """
    last_user = next((m["content"] for m in reversed(messages) if m.get("role") == "user"), "")
    haystack = "".join(last_user.split())  # 去掉所有空白后的"最后一条消息"📘[手册:⑯]
    kept = [e for e in result.errors if "".join(e.original.split()) in haystack]
    if len(kept) != len(result.errors):
        # 有被丢弃的：不打日志堆栈（不是异常），但保留痕迹方便观察模型翻旧账的频率。
        import logging

        logging.getLogger(__name__).info(
            "detect: dropped %d stale error(s) not present in last message",
            len(result.errors) - len(kept),
        )
    # model_copy(update=...)：Pydantic 的"改一个字段拷贝"，其余字段（reviews/beat_completed）原样。
    return result.model_copy(update={"errors": kept})
