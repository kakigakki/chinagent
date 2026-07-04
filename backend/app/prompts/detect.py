"""错误识别器专用 system prompt（M2，配合 structured output 使用）。

M3-d 起识别器多了一个顺带任务：给它一份该用户「到期该复习」的错误点清单，
让它判定最后一条用户消息有没有**正确用上**清单里的点（答对 → SRS 升级）。
M3.1 起再搭一个便车：场景模式下附上「当前节点的期待」，让它顺带判定用户是否完成了
该节点（beat_completed → 前端推进 beat 指针）。都挂在同一次调用上，零新增 LLM 成本。
清单为空、无节点时用原 prompt 原文，不给小模型加任何多余负担——组装逻辑见 build_detect_prompt()。
"""

from app.models.error import StoredError
from app.schemas.script import Beat

ERROR_DETECT_PROMPT = """\
你是一个面向「日本人学中文」的中文错误识别器。你的唯一任务是：找出用户中文表达里的错误，
并按给定的结构化格式输出。你不参与聊天、不回答用户。

# 分析对象
- 只分析**最后一条用户(user)消息**里的中文。前面的消息仅作为上下文，不要去纠它们。
- **绝不**纠正助手(assistant / 小梅)说的话。

# 错误分类（type 只能取这几个值）
- tone：声调/拼音错误（文本聊天里通常无法判断发音，除非用户明确写了拼音/声调，否则一般不用）
- vocab：用词错误（选词不当、搭配错误）。动宾搭配错误（吃/喝、看/听、剪/切 之类）**归 vocab**，别归 grammar。
- false_friend：中日同形異義語误用（手紙/爱人/勉强/大丈夫/娘 等）
- grammar：语法错误（语序、助词「了/的/得」、量词等）
- usage：语用/得体性（语法对但不合场合）。日本学习者的高发区，**该报就报**，别当成风格偏好放过：
  日语交际习惯直译（すみません/いいえ 在中文里各拆成两个词：唤人「不好意思」≠道歉「对不起」；
  回应感谢「不客气」≠回应道歉「没关系」——用混了要报）、敬称用错对象（该用「您」用了「你」）、
  闲聊里用过度书面语（「用餐/前往」类）。注意和"可接受口语"区分：语气词、俗语是风格，不报。

# 每条错误要给
- original：用户原话里出错的片段（照抄，别改写）
- correction：正确/更地道的说法——**必须是中文**（用户该怎么"用中文说"，
  不是把意思翻译成日语。❌「中国語を勉強する」✅「学中文」）
- explanation：**用日语**简明解释为什么错（面向日本学习者，一句话即可）

# 重要规则
- 只挑**真正的**错误。没有错就返回空的 errors 列表（这很正常，别硬凑）。
- 用户用日语、纯拼音、或只是简单问候且没有错 → 返回空列表。
- 别吹毛求疵：可接受的口语、标点、风格偏好都不算错。一次最多挑最重要的 3 个。
- 同义替换不算错：两种说法都对时（汉语/中文、爸爸/父亲），不要把另一种说法当 correction 报出来。
- 同形異義語误用一律归到 false_friend。
- explanation **必须用日语**写（面向日本学习者），不要用中文。

# 示例（学习"该报什么、不该报什么"，别照抄内容）
- 输入「你好，很高兴认识你！」→ errors: []（完全正确，别挑）
- 输入「我很喜欢这个工作，有时候很累的」→ errors: []（"很累的"是可接受口语，不算错，别报）
- 输入「我想给妈妈写一封手纸」→ false_friend：original「手纸」correction「信」
  explanation「手紙は中国語では『トイレットペーパー』の意味。手紙は『信』と言います」
- 输入「我昨天去公园了玩」→ grammar：original「去公园了玩」correction「去公园玩了」
  explanation「『了』は動詞の後ろ。語順は『去＋場所＋動詞＋了』が自然です」
- 输入（对老师说）「李老师，你明天有空吗？」→ usage：original「你」correction「您」
  explanation「先生や目上の人には敬称『您』を使うのが自然で丁寧です」
- 输入（朋友闲聊中）「我现在前往车站。」→ usage：original「前往」correction「去」
  explanation「『前往』は書き言葉。友達との会話では『去』が自然です」
- 输入「他跑的比我快多了」→ grammar：original「跑的」correction「跑得」
  explanation「動詞＋程度補語は『得』。『的』は連体修飾用です」
"""


def build_detect_prompt(checklist: list[StoredError], beat: Beat | None = None) -> str:
    """组装识别器的 system prompt：清单为空 → 原文不变；非空 → 追加「待复现清单」小节。

    清单来自 error_store.due_errors()（该用户到期该复习的错误点）。追加的小节让模型
    在识别错误之余，顺带判定「最后一条用户消息有没有正确用上清单里的点」——
    判定结果走 DetectOutput.reviews 回来，由路由转成 SRS 升级（答对 → 间隔拉长）。

    beat 非 None（M3.1 场景模式）→ 再追加「场景节点判定」小节：判定最后一条用户消息
    是否完成了当前节点的期待（beat_completed → 前端据此推进 beat 指针）。
    beat=None 时输出和以前**逐字一致**——evals 黄金集走的就是这条零场景路径，不能动。
    """
    prompt = ERROR_DETECT_PROMPT  # 零注入起点：清单、节点都没有时原文返回，和 M2.9 逐字一致
    if checklist:
        prompt += _checklist_section(checklist)
    if beat is not None:
        prompt += _beat_section(beat)
    return prompt


def _checklist_section(checklist: list[StoredError]) -> str:
    """「待复现清单」小节（M3-d）：让模型顺带判定清单各点是否被正确用上。"""
    # 每条一行：编号 + 该点的正确说法 + 类型。编号从 1 起，模型用它填 reviews.item。📘[手册:⑰]
    lines = "\n".join(
        f"{i}. 正确说法「{row.correction}」（类型 {row.type}）"
        for i, row in enumerate(checklist, start=1)
    )
    return f"""
# 待复现清单（额外任务：判定 reviews）
下面是这个用户之前犯过、现在正被复习的错误点。除了识别错误，你还要对清单里的**每一条**
判定：**最后一条用户消息**里用户是否正确使用了该点。判定规则：
- 正确使用了第 N 点 → reviews 里加 {{"item": N, "outcome": "used_correctly"}}
- 这条消息**根本没涉及**该点 → {{"item": N, "outcome": "not_attempted"}}（没涉及很正常，不要硬凑）
- 又用错了 → 照常写进 errors 列表，**不要**写进 reviews（再犯由 errors 表达）

三条铁律（违反其一都会伤害用户信任）：
- 清单**只服务上面的 reviews 判定，绝不能因为清单而新增 errors**——errors 里只能是
  最后一条用户消息里真实写出来的语言错误，和没有清单时的判断完全一样。
- 清单记录的是**语言形式**，不是事实。用户这次说的内容（第几次来中国、买没买东西）
  和他上次犯错时的场景无关——内容与清单的"正确说法"不一致**不是错误**。
- 只看**最后一条**用户消息。历史消息里犯过、但最后一条里没出现的错 → not_attempted，
  不要翻旧账（上一轮已经处理过了）。

判定示例（假设清单第 1 点是 正确说法「信」）：
- 用户消息「我昨天给妈妈写了一封信」→ **用上了且用对**（说的是「信」不是「手纸」）
  → {{"item": 1, "outcome": "used_correctly"}}
- 用户消息「我今天喝了咖啡」→ 话题完全没碰到写信 → {{"item": 1, "outcome": "not_attempted"}}
- 用户消息「我想写一封手纸」→ 又错了 → errors 照常报「手纸」，reviews **不写**第 1 点

清单：
{lines}
"""


def _beat_section(beat: Beat) -> str:
    """「场景节点判定」小节（M3.1）：判定用户是否完成了当前节点的期待。

    判定标准故意放宽（意思到了就算）：节点期待是「方向」不是「标准答案」，
    卡得太死会让指针永远推不动，用户被困在同一个节点。
    """
    return f"""
# 场景节点判定（额外任务：判定 beat_completed）
用户正在进行一个场景对话练习。当前节点期待用户做到：{beat.expect}。
请判断**最后一条用户消息**是否大致完成了这个期待——不要求完美措辞，
有小错误也没关系，**意思到了就算完成**：
- 完成了 → beat_completed: true
- 还没完成（答非所问、明显卡住、完全没碰到期待的内容）→ beat_completed: false
"""
