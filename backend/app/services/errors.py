"""错误识别业务（M2）：对话之后追加一次结构化调用，把用户中文里的错误挑成 ErrorList。

单独一层（与对话生成解耦）的好处：各用各的 prompt、可单独评估(M4)、可控成本（用便宜小模型）、
结构化结果之后能直接喂给错误记忆引擎（M2.5 落库 / M3 复现）。

数据形状(ErrorRecord/ErrorList) 在 app/schemas/error.py。

📘 本文件涉及的难语法：⑬ try/except —— 详见 PYTHON_NOTES.md
"""

from app.llm import complete_structured
from app.prompts import ERROR_DETECT_PROMPT
from app.schemas.error import ErrorList


def detect_errors(messages: list[dict], user_id: str | None = None) -> ErrorList:
    """对 messages（含最近一条用户发言）做错误识别，返回经过校验的 ErrorList。

    直接把 ErrorList 这个 Pydantic 类当成"想要的输出形状"交给 complete_structured()，
    instructor 负责生成 schema、解析、Pydantic 校验、失败重试。
    user_id 仅用于把这次调用归到对应用户的 Langfuse trace（可选）。

    出错兜底：识别只是"锦上添花"，任何异常都不该让主流程崩，所以兜底成空列表。📘[手册:⑬]
    """
    try:
        return complete_structured(messages, ERROR_DETECT_PROMPT, ErrorList, user_id=user_id)
    except Exception:
        return ErrorList(errors=[])
