"""「生词判官」业务（M4.7 二期 A）——镜像 goal_judge。

自由聊天每轮用户发言后，前端并排调一次（同 detect 的位置，互不阻塞对话）：把当前对话 +
该用户**正在学的生词**（候选词）喂给一个**独立 LLM 判官**，判定「用户本人在这句里自然且正确
用上了哪些词」，返回命中的原词。命中的词由路由 `mark_reviewed` 推进 SRS（用对一次 = 前进一档）。

**和 detect 完全解耦**：另起的 prompt（prompts/vocab_judge.py）+ schema（VocabUsage）+ 调用——
detect 的 prompt / schema / 逻辑一字不动（evals 免跑铁律）。

判定是锦上添花：本层出错**不吞**（让异常上抛），由路由层 catch 成「空」——判官抽风绝不打断对话。

📘 本文件涉及的难语法：⑦ 列表推导式 / ⑰ enumerate / ㉒ set 去重 —— 详见 PYTHON_NOTES.md
"""

from pydantic import BaseModel

from app.llm import complete_structured
from app.prompts import VOCAB_JUDGE_PROMPT
from app.schemas.chat import Message


class VocabUsage(BaseModel):
    """判官的 LLM 输出结构：用户用对了的生词**编号**列表（1-based，模型好数）。

    只要这一个字段：任务窄、schema 收紧，识别档小模型也稳。越界 / 重复 / 负数由服务层安全过滤。
    """

    used_indices: list[int]


def judge_vocab_usage(messages: list[Message], candidates: list[str]) -> list[str]:
    """判定用户在最近发言里自然且正确用上了 candidates 里的哪些词，返回命中的**原词**子集。

    - candidates 为空 → 直接返回 []（无候选，连 LLM 都不调，省一次成本）。
    - 否则把候选词编号（1..n）拼进一段 user 文本、连同对话历史交给判官，
      complete_structured(response_model=VocabUsage)。**不传 model**——沿用默认识别档（便宜档）。
    - used_indices（1-based）→ 0-based 下标集合，过滤越界 / 重复 / 负数 → 映射回原词、按序返回。

    出错**不吞**：LLM 抽风 / 超时会抛异常，交给路由层 catch 成「空」（判定不打断对话）。
    """
    if not candidates:
        return []  # 无候选 → 空，不调 LLM

    # 候选词编号成清单文本（1-based，和 VOCAB_JUDGE_PROMPT 里「用编号」的说法对齐）。📘[手册:⑰]
    numbered = "\n".join(f"{i}. {w}" for i, w in enumerate(candidates, start=1))

    # 对话历史 Message → dict（同 detect 的口径），末尾追加一条 user 把「生词清单」交给判官。
    convo = [{"role": m.role, "content": m.content} for m in messages]  # 📘[手册:⑦]
    convo.append(
        {
            "role": "user",
            "content": f"下面是用户正在学的生词（已编号）：\n{numbered}\n\n"
            "请根据上面的对话，判断用户本人在最近的发言里自然且正确用上了哪些词，返回这些词的编号列表。",
        }
    )

    usage = complete_structured(convo, VOCAB_JUDGE_PROMPT, VocabUsage)

    # 编号（1-based）→ 0-based 下标集合，过滤越界 / 重复 / 负数。📘[手册:㉒]
    hit = {i - 1 for i in usage.used_indices if 1 <= i <= len(candidates)}
    return [candidates[i] for i in sorted(hit)]  # 命中原词，按候选顺序 📘[手册:⑦]
