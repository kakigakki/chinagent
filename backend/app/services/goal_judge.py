"""「目标判官」业务（脚本目标清单——本任务新增）。

每轮用户发言后，前端并排调一次（同 detect 的位置，互不阻塞对话）：把当前对话 + 脚本的
用户可见目标清单（goals）喂给一个**独立 LLM 判官**，判定「用户本人真的做到了哪几个目标」，
返回对齐 goals 顺序的 bool[]。前端据此把任务条逐条点亮，全亮即通关。

**和 detect 完全解耦**：另起的 prompt（prompts/goal_judge.py）、另起的 schema（GoalProgress）、
另起的调用——detect 的 prompt / schema / 逻辑一字不动（evals 免跑铁律）。

判定是锦上添花：本层出错**不吞**（让异常上抛），由路由层 catch 成「全 false」——
判官抽风绝不该打断对话（见 routers/scripts.py 的 /progress）。

📘 本文件涉及的难语法：⑦ 列表推导式 / ㉒ set 去重 —— 详见 PYTHON_NOTES.md
"""

from pydantic import BaseModel

from app.llm import complete_structured
from app.prompts import GOAL_JUDGE_PROMPT
from app.schemas.chat import Message


class GoalProgress(BaseModel):
    """判官的 LLM 输出结构：已达成目标的**编号**列表（1-based——从 1 开始，模型好数）。

    只要这一个字段：任务窄、schema 收紧，识别档小模型也稳。越界 / 重复 / 负数由服务层安全过滤。
    """

    completed_indices: list[int]


def judge_goals(messages: list[Message], goals: list[str]) -> list[bool]:
    """判定 goals 里每一条是否被用户达成，返回对齐 goals 顺序、长度 == len(goals) 的 bool[]。

    - goals 为空 → 直接返回 []（没目标可判，连 LLM 都不调，省一次成本）。
    - 否则把 goals 编号（1..n）拼进一段 user 文本、连同对话历史一起交给判官，
      complete_structured(response_model=GoalProgress)。**不传 model**——沿用默认识别档（便宜档）。
    - 把 completed_indices 转成 bool[]：用 set 去重、过滤越界 / 负数（1-based → 0-based）。

    出错**不吞**：LLM 抽风 / 超时会抛异常，交给路由层 catch 成「全 false」（判定不打断对话）。
    """
    if not goals:
        return []  # 没目标 → 空清单，不调 LLM

    # 把 goals 编号成一段清单文本（1-based，和 GOAL_JUDGE_PROMPT 里「用编号」的说法对齐）。📘[手册:⑰]
    numbered = "\n".join(f"{i}. {g}" for i, g in enumerate(goals, start=1))

    # 对话历史：Message → dict（同 detect 的口径 [{"role":..,"content":..} ...]），
    # 末尾再追加一条 user 消息把「目标清单」交给判官。这样判官既看到完整对话、又拿到编号清单。
    convo = [{"role": m.role, "content": m.content} for m in messages]  # 📘[手册:⑦]
    convo.append(
        {
            "role": "user",
            "content": f"下面是用户要完成的目标清单（已编号）：\n{numbered}\n\n"
            "请根据上面的对话，判断用户本人真正达成了哪几个目标，返回已达成目标的编号列表。",
        }
    )

    # 默认识别档（不传 model）：任务窄 + schema，便宜档够用。出错在这里不接——让它抛给路由。
    progress = complete_structured(convo, GOAL_JUDGE_PROMPT, GoalProgress)

    # 编号（1-based）→ 0-based 下标集合，过滤越界 / 重复 / 负数（判官偶尔会乱吐编号）。📘[手册:㉒]
    done = {idx - 1 for idx in progress.completed_indices if 1 <= idx <= len(goals)}
    # 对齐 goals 顺序、长度严格 == len(goals) 的 bool[]。
    return [i in done for i in range(len(goals))]  # 📘[手册:⑦]
