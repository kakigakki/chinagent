"""脚本引擎（M1 的「逻辑」部分）。

这一层是你学 "把 LLM 包进一个有状态的对话流程里 = agent 编排" 的地方：
- 核心做法：把当前脚本（目标 / 角色 / 节点 / 分支 / 自适应规则）**动态拼进系统提示词**，
  让小梅"扮演角色、按节点推进、按用户水平升降档"。
- 状态从哪来？本期(MVP)采用**无状态**做法：不在服务器端记"现在第几个 beat"，
  而是把完整脚本 + 对话历史都交给 LLM，由它自己根据历史判断进行到哪一步。
  这是 agent 编排里常见的"用对话历史当状态"的务实做法；显式的 beat 状态机
  （服务器端记步数、强制卡点）留作后续增强。

为什么把"拼提示词"单独抽成一个文件、而不是塞进 main.py？
→ 关注点分离：main.py 只管 HTTP，llm.py 只管调模型，engine.py 只管"怎么把脚本变成提示词"。
   将来 M5 自定义脚本、M2 注入错误复习点，都在这一层扩展。

📘 本文件涉及的难语法：① 导入 / ② 类型注解 / ⑦ 列表推导式 / ⑯ str.join 拼接 /
   ⑰ enumerate 带序号遍历 —— 详见 PYTHON_NOTES.md
"""

from .prompts import TUTOR_SYSTEM_PROMPT  # 基础人格/自适应/纠错，脚本提示词在它之上叠加 📘[手册:①]
from .scripts import Script  # 只用来做类型注解，标明本函数吃一个 Script 📘[手册:①②]

# 通用自适应规则：脚本没自带 adapt_rules 时用这套（对应脚本 PRD §5 的升降档表）。
# 三引号多行字符串，开头的 \ 转义掉紧随的换行，让正文从第一行实义文字开始。
_DEFAULT_ADAPT_RULES = """\
- 用户答得快且基本正确 → 升档：拉长句子、引入更高阶词汇、增加情节复杂度、减少提示。
- 用户卡住 / 答错 / 沉默 → 降档：缩短句子、给选项式提问、补一句日语提示、放慢、必要时示范一句。
- 命中用户的薄弱点 → 当场温和纠正，并在后续节点再造场景考一次。
- 用户水平明显高于本脚本 → 跳过基础节点，直接进阶分支。"""


def build_script_system_prompt(script: Script) -> str:
    """把一个脚本渲染成「场景版系统提示词」= 基础人格 + 本场景任务说明。

    返回的整段文字会作为 system prompt 交给 LLM（见 llm.py 的 system 参数）。
    """
    # ① 把节点列表渲染成带序号的多行文本。
    #    enumerate(序列, start=1)：遍历时连「序号」一起给出，从 1 开始。📘[手册:⑰]
    #    列表推导式：每个 beat 变成一行 "1. [意图…] AI…｜期待…"。📘[手册:⑦]
    beat_lines = [
        f"{i}. [{b.intent}] AI大致：{b.ai_prompt}｜期待用户：{b.expect}"
        for i, b in enumerate(script.beats, start=1)
    ]
    # "\n".join(列表)：用换行符把多行拼成一整段字符串。≈ JS 的 arr.join('\n')。📘[手册:⑯]
    beats_text = "\n".join(beat_lines)

    # ② target_points 是字符串列表，用顿号拼成一行展示。📘[手册:⑯]
    points_text = "、".join(script.target_points)

    # ③ 自适应规则：脚本自带就用自带的，否则用通用的。`a or b`：a 为假值(None)时取 b。📘[手册:⑩]
    adapt_rules = script.adapt_rules or _DEFAULT_ADAPT_RULES

    # ④ 用 f-string 把以上片段拼成「场景任务」说明。📘[手册:③]
    #    关键指令：扮演角色、按节点自然推进（别照念脚本）、自己判断进行到哪步、按规则升降档。
    script_section = f"""

# 当前场景任务（脚本驱动）
你正在带用户完成一个**有目标的引导式场景练习**。请**扮演你的角色**，像真人一样自然演出，
**不要把下面的节点 / 分支内容当台词念给用户**——它们是给你的导演笔记。

- 场景：{script.title}（{script.category}）
- 难度基准：{script.level_range}（可按用户表现在 ±1~2 档间弹性调整）
- 你的目标：{script.goal}
- 角色：{script.roles}
- 本场景重点练 / 埋的点：{points_text}
- 母语干扰提醒（日本人易错）：{script.interference_notes}

## 对话节点（按顺序推进，但用自然语言演出，不必逐字照搬）
{beats_text}

## 自适应分支
{script.branches}

## 自适应升降档规则
{adapt_rules}

## 完成标志
{script.success}

## 运行方式
- 对话刚开始（用户还没进入角色时），由你**主动按第 1 个节点开场**，把用户带入场景。
- 每一步只说"这一步该说的"，然后等用户回应，再根据其回答推进或升降档。
- 你要**自己根据对话历史判断现在进行到第几步**，自然衔接，不要重复已完成的节点。
- 完成所有节点后，自然收尾，并简短肯定用户这次的表现。"""

    # 基础系统提示词在前（人格 / 通用自适应 / 纠错 / 同形異義語），场景任务叠加在后。
    return TUTOR_SYSTEM_PROMPT + script_section
