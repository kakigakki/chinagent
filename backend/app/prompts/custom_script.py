"""自定义脚本生成的 system prompt（M5 Part B）。

配合 structured output 用（complete_structured + response_model=Script）：模型只需把用户的
自然语言场景**填进 Script schema**，不参与聊天。为了让生成的脚本粒度、质量对齐内置脚本
（beats 的 intent/ai_prompt/expect 写法、target_points 与 interference_notes 贴日本学习者），
这次结构化调用走**对话档模型**（settings.model）而非便宜的识别档——造场景是有创造性的活，
小模型容易糊。

prompt 里嵌了一个「样例脚本」（对齐内置 d1/b1 的写法），给模型一个可模仿的粒度标尺。
"""


def build_custom_script_prompt(description: str, hsk_level: int) -> str:
    """组装「把用户描述脚手架成一个完整 Script」的 prompt。

    - description：用户的自然语言场景描述（如「跟中国房东用微信谈租房」）。
    - hsk_level：目标 HSK 难度（1~6）；控制句子长度、词汇难度、情节复杂度。
    id / level_range 这两个字段模型随便填即可（服务层会覆盖成正式值），prompt 只要求它别漏字段。
    """
    return f"""\
你是「面向日本人的中文学习 App」的场景脚本设计师。用户描述了想练的场景，你要把它设计成一个
**半结构化的对话练习脚本**（不是逐字稿，而是「目标 + 关键节点 + 分支」），供小梅（AI 老师）
现场扮演角色、按节点推进、按用户水平升降档。

用户想练的场景：{description}
目标难度：HSK {hsk_level}（句子长度、词汇难度、情节复杂度都贴着这个档位；越低越短越简单）

请产出一个完整的脚本，各字段要求如下：
- title：给这个场景起一个简短中文标题（如「跟房东谈租房」）。
- category：固定填 "custom"。
- hsk_level：填 {hsk_level}。
- level_range：填 "HSK {hsk_level}"。
- goal：用一句话说清用户要完成的沟通任务。
- goals：**1~3 个用户可见、可判定的小目标**（中文短句，以「用户要做到的事」措辞，会做成
  勾选任务条给用户看，全勾即通关）。要从 beats 提炼成用户视角、简短、能明确判断有没有做到，
  别写成一整段。参考内置脚本风格：便利店「跟店员打招呼 / 问清商品价格 / 完成结账」、
  问路「礼貌拦住路人开口 / 问清怎么走 / 向路人道谢」。
- target_points：这个场景要重点练 / 埋的 4 个左右语法点或词汇（贴该 HSK 档位）。
- interference_notes：**面向日本学习者的母语干扰提醒**——点出这个场景里可能踩坑的
  中日同形異義語或和制汉语（如「都合(JP) → 中文『方便/时间』」），至少一两条。
- beats：4 个左右**按顺序推进**的对话节点，每个节点写清：
    - intent：这一步要把对话推进到什么程度（如「提出改约」）。
    - ai_prompt：AI 这一步大致要说 / 问什么（是**方向**，不是逐字台词）。
    - expect：期待用户产出什么。
- branches：自适应分支说明——用户卡住怎么降档、答得好怎么进阶（一两句）。
- success：完成标志（一句话）。

粒度参考（对齐内置脚本的写法，别写太笼统也别写成逐字台词）：
- goal：「和朋友商量周末一起做什么」
- goals：「提议一个周末活动 / 商量好时间和地点 / 确认这个约定」
- roles：「AI = 中国朋友；用户 = 朋友」
- 一个 beat：intent「提议活动」/ ai_prompt「听用户的提议并回应」/ expect「用户提议一个活动（不如…吧）」
- branches：「进阶 → AI 对用户的提议不感兴趣，逼用户换一个；卡住 → 给选项」

只按 schema 产出结构化字段，别加多余解说。所有字段都要填，别留空。
"""
