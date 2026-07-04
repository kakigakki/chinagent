"""水平测评业务（M5 Part C）：从当前对话估用户的 HSK 档位。

轻量方案（不做独立 onboarding 剧本）：把用户在当前对话里说过的中文原样喂给 LLM，
用一次 structured output 估出 hsk_level + 一句日语理由。任务窄、有 schema 约束
（档位 1~6、理由必须日语），走识别档小模型即可（complete_structured 默认 settings.detect_model）。

出错**不吞**：LLM 抽风 / 超时会抛异常，交给路由转成 502（同 /vocab 补词、/scripts/generate 的
兜底口径）——别在这里 return None 让上层猜是"没估出"还是"出错了"。

📘 本文件涉及的难语法：⑦ 列表推导式 —— 详见 PYTHON_NOTES.md
"""

from app.llm import complete_structured
from app.prompts import ASSESS_PROMPT
from app.schemas.assess import AssessResult
from app.schemas.chat import Message


def assess(messages: list[Message]) -> AssessResult:
    """对一段对话估用户的 HSK 档位，返回经校验的 AssessResult。

    把 Message 列表转成 complete_structured 要的 list[dict]（role + content），
    连同估档 prompt 交给 LLM——prompt 里明确只看 user 发言的中文水平。
    instructor 负责 schema 生成 / 解析 / Pydantic 校验（档位 1~6、reason 日语）/ 失败重试。
    """
    # 把 Pydantic Message 拍平成 complete_structured 要的 dict 形状。📘[手册:⑦]
    msgs = [{"role": m.role, "content": m.content} for m in messages]
    return complete_structured(msgs, ASSESS_PROMPT, AssessResult)
