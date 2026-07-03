"""错误识别业务（M2）：对话之后追加一次结构化调用，把用户中文里的错误挑成结构化列表。

单独一层（与对话生成解耦）的好处：各用各的 prompt、可单独评估(M4)、可控成本（用便宜小模型）、
结构化结果之后能直接喂给错误记忆引擎（M2.5 落库 / M3 复现）。

M3-d 起支持带「待复现清单」（checklist）：识别之余顺带判定用户是否正确用上了清单里的点
（判定结果 → SRS 升级）。清单挂在这次调用上而不是单独再调一次 LLM——省一次调用成本。

数据形状(ErrorRecord/ErrorList/DetectOutput) 在 app/schemas/error.py。

📘 本文件涉及的难语法：⑬ try/except —— 详见 PYTHON_NOTES.md
"""

from app.llm import complete_structured
from app.models.error import StoredError
from app.prompts import build_detect_prompt
from app.schemas.error import DetectOutput, ErrorList


def detect_errors(
    messages: list[dict],
    user_id: str | None = None,
    checklist: list[StoredError] | None = None,
) -> DetectOutput:
    """对 messages（含最近一条用户发言）做错误识别，返回经过校验的 DetectOutput。

    直接把想要的 Pydantic 类当成"输出形状"交给 complete_structured()，
    instructor 负责生成 schema、解析、Pydantic 校验、失败重试。
    user_id 仅用于把这次调用归到对应用户的 Langfuse trace（可选）。

    双路径（按 checklist 有无切换，别给 nano 加白工）：
    - 清单为空 → 原 prompt + ErrorList：和 M2.9 完全一致，不逼模型输出 reviews 字段。
    - 清单非空 → 追加清单的 prompt + DetectOutput：多要一份「答对判定」。

    出错兜底：识别只是"锦上添花"，任何异常都不该让主流程崩，所以兜底成空结果。📘[手册:⑬]
    """
    checklist = checklist or []
    prompt = build_detect_prompt(checklist)
    try:
        if checklist:
            return complete_structured(messages, prompt, DetectOutput, user_id=user_id)
        # 老路径返回的是 ErrorList，统一包装成 DetectOutput（reviews 默认空），调用方形状唯一。
        result = complete_structured(messages, prompt, ErrorList, user_id=user_id)
        return DetectOutput(errors=result.errors)
    except Exception:
        return DetectOutput(errors=[])
