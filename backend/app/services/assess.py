"""水平测评业务（M5 Part C 重做：自适应诊断问答）。

无状态回合式：前端持有整段问答历史，每回合把「已问答」（QAPair 列表）整包发来；
本层把历史编成一段可读文本喂给 LLM，用一次 structured output 得出下一步——
出下一题（done=false）或收尾定档（done=true）。schema 约束（两分支必填项、reason 日语）
由 instructor + Pydantic 校验保证，校验不过自动重试。

自适应的「问什么、升还是降、够不够收尾」全交给 prompt 里的小梅判断；代码只兜一件事：
问到 MAX_QUESTIONS 上限时，在 system 后追加 FORCE_FINISH_SUFFIX 强制收尾，防 LLM 不肯定档。

出错**不吞**：LLM 抽风 / 超时会抛异常，交给路由转成 502（同 /vocab 补词、/scripts/generate 的
兜底口径）——别在这里 return None 让上层猜是"没估出"还是"出错了"。

📘 本文件涉及的难语法：⑦ 列表推导式 —— 详见 PYTHON_NOTES.md
"""

from app.llm import complete_structured
from app.prompts.assess import ASSESS_TURN_PROMPT, FORCE_FINISH_SUFFIX
from app.schemas.assess import AssessTurn, QAPair

# 硬上限：最多问 6 题。到这个数就强制收尾（prompt 里也写「最多 6 题」，代码再兜一层防 LLM 赖着不收）。
MAX_QUESTIONS = 6


def _format_qa(qa: list[QAPair]) -> str:
    """把问答历史编成一段可读文本，作为单条 user message 喂给 LLM。

    空列表 = 开场，直接提示模型出第 1 题；否则编成「第 n 题：<题> / 用户：<答>」多行文本。
    """
    if not qa:
        return "现在是开场，还没问过任何问题。请出第 1 题（从最简单的自我介绍 / 日常开始）。"
    # 逐题编号编成可读多行文本（enumerate 从 1 起）。📘[手册:⑦]
    lines = [f"第{i}题：{pair.question}\n用户：{pair.answer}" for i, pair in enumerate(qa, start=1)]
    return "目前为止的问答历史如下：\n\n" + "\n\n".join(lines)


def assess_turn(qa: list[QAPair]) -> AssessTurn:
    """诊断的一个回合：看已问答历史 → 出下一题 或 收尾定档，返回经校验的 AssessTurn。

    force_finish：已问满 MAX_QUESTIONS 题时，在 system 末尾追加 FORCE_FINISH_SUFFIX，
    要求模型这一步必须 done=true（否则可能一直问下去）。
    complete_structured 默认走识别档小模型（不传 model），instructor 负责 schema / 校验 / 重试。
    """
    msgs = [{"role": "user", "content": _format_qa(qa)}]
    force_finish = len(qa) >= MAX_QUESTIONS
    system = ASSESS_TURN_PROMPT + (FORCE_FINISH_SUFFIX if force_finish else "")
    return complete_structured(msgs, system, AssessTurn)
