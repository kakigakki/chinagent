"""场景脚本库（M1 的「数据」部分）。

这一层是你学 "把半结构化的对话脚本变成可被引擎消费的数据" 的地方：
- 用 Pydantic 定义脚本的「形状」(Beat / Script)，这样既能校验、又能直接转 JSON 给前端。
- 把 docs/script-library-starter.md 里的 6 个起步脚本「落成数据」(先写死在 Python 里，
  不上数据库——M1 不需要持久化)。
- 提供两个查询函数：list_scripts()（给前端列清单）、get_script(id)（引擎按 id 取一个）。

脚本是**半结构化**的：不是逐字稿，而是「目标 + 角色 + 关键节点(beats) + 自适应分支」。
真正"按节点推进 + 升降档"的逻辑在 engine.py + LLM，本文件只负责「数据」。

📘 本文件涉及的难语法：② 类型注解 / ⑩ 取默认值 / ⑪ Pydantic模型 / ⑦ 列表推导式 /
   ⑮ 生成器表达式 next() —— 详见 PYTHON_NOTES.md
"""

from pydantic import BaseModel  # 数据校验/序列化：定义脚本的形状 📘[手册:⑪]


# ── 数据模型 📘[手册:⑪] ────────────────────────────────────────────
# 一个「对话节点」。脚本不写逐字稿，只写「这一步要干什么」，具体台词由 LLM 现场生成。
class Beat(BaseModel):
    intent: str  # 这一步要把对话推进到什么程度（给 LLM 看的目标）
    ai_prompt: str  # AI 这一步大致要说/问什么（方向，不是台词）
    expect: str  # 期待用户产出什么（用来判断这一步是否完成）


# 一个完整脚本。内置脚本与将来的自定义脚本（M5）共用这一个结构。
class Script(BaseModel):
    id: str  # 唯一标识，如 "b1"，前端选场景 / 引擎取脚本都靠它
    title: str  # 显示用标题
    category: str  # 分类：business | daily | travel | custom
    level_range: str  # 难度基准，如 "HSK 3-4"
    goal: str  # 用户要完成的沟通任务（一句话）
    roles: str  # AI 扮演谁 / 用户扮演谁
    target_points: list[str]  # 本场景要重点练/埋的语法·词汇·同形異義語 📘[手册:②]
    interference_notes: str  # 对日本学习者的母语干扰提醒（同形異義語等）
    beats: list[Beat]  # 对话节点列表（按顺序推进）
    branches: str  # 自适应分支：用户卡住/超纲/答得好 时怎么变（一段说明）
    success: str  # 完成标志
    # 自适应规则：留空(None)就用 engine.py 里的通用规则；个别脚本想特别定制可填。
    # `str | None = None` = 「字符串或 None，默认 None」 📘[手册:②⑩]
    adapt_rules: str | None = None


# ── 起步脚本库（6 个，对应 script-library-starter.md）────────────────
# 这是一个「Script 对象的列表」。每个 Script(...) 用「关键字参数」按字段名赋值。
# 注意：内层 beats= 里又嵌了一串 Beat(...)——Pydantic 模型可以层层嵌套。
_SCRIPTS: list[Script] = [
    # 🟦 商务 B1
    Script(
        id="b1",
        title="自我介绍 & 交换名片",
        category="business",
        level_range="HSK 3-4",
        goal="向初次见面的中国客户做自我介绍并交换名片",
        roles="AI = 中国客户「王经理」；用户 = 来访的日本商务人士",
        target_points=["贵姓 / 请多关照", "量词「张 / 位」", "助词「了」", "敬语表达"],
        interference_notes="名刺(JP) → 中文是「名片」；経理(JP=会计) → 中文「经理」是 manager",
        beats=[
            Beat(
                intent="开场寒暄、互相认识",
                ai_prompt="主动问候并自我介绍（我是王经理）",
                expect="用户回问候 + 报上公司 / 姓名",
            ),
            Beat(
                intent="交换名片",
                ai_prompt="请求交换名片：方便交换一下名片吗？",
                expect="用户用「这是我的名片，请多关照」之类的说法",
            ),
            Beat(
                intent="了解对方业务",
                ai_prompt="就用户公司的业务追问一句",
                expect="用户简单介绍自己公司的业务",
            ),
            Beat(
                intent="收尾",
                ai_prompt="寒暄并约下次见面",
                expect="用户礼貌回应、表达期待",
            ),
        ],
        branches="用户卡住 → 给两个选项式问法；答得好 → 追加「您是第一次来中国吗？」拓展话题",
        success="完成 问候 → 交换名片 → 一句业务介绍",
    ),
    # 🟦 商务 B2
    Script(
        id="b2",
        title="电话 / 视频里敲定会议时间",
        category="business",
        level_range="HSK 4-5",
        goal="与客户协商一个双方都方便的会议时间",
        roles="AI = 客户；用户 = 提议方",
        target_points=[
            "时间表达",
            "方便 / 不方便",
            "改约「要不…」",
            "确认「那就这么定了」",
        ],
        interference_notes="都合(JP) → 中文说「方便 / 时间」；予定(JP) → 中文「安排 / 计划」",
        beats=[
            Beat(
                intent="发起约会议",
                ai_prompt="等用户提出想约会议",
                expect="用户提出想约一个会议时间",
            ),
            Beat(
                intent="制造时间冲突",
                ai_prompt="说原时间不方便，给出冲突的理由",
                expect="用户理解并重新提议时间",
            ),
            Beat(
                intent="协商新时间",
                ai_prompt="对新提议表态（接受或再调整）",
                expect="用户给出可行的新时间",
            ),
            Beat(
                intent="确认",
                ai_prompt="复述并确认最终时间",
                expect="用户复述确认「那就这么定了」",
            ),
        ],
        branches="用户水平高 → 临时再改一次时间增加难度；卡住 → 直接给两个时间二选一",
        success="双方确认了一个具体时间并复述确认",
    ),
    # 🟩 日常 D1（入门友好）
    Script(
        id="d1",
        title="在便利店买东西",
        category="daily",
        level_range="HSK 1-2",
        goal="在便利店买水和点心并结账",
        roles="AI = 店员；用户 = 顾客",
        target_points=["多少钱", "量词「瓶 / 个」", "这个 / 那个", "扫码 / 付现"],
        interference_notes="勘定(JP) → 中文「结账 / 买单」；大丈夫(JP) → 中文不用，说「没关系 / 可以」",
        beats=[
            Beat(
                intent="进店招呼",
                ai_prompt="用户进店，店员招呼",
                expect="用户回应招呼",
            ),
            Beat(
                intent="问价",
                ai_prompt="回答用户问的商品价格",
                expect="用户问某商品多少钱",
            ),
            Beat(
                intent="下单",
                ai_prompt="确认用户要买的东西和数量",
                expect="用户说出要买什么、买几个",
            ),
            Beat(
                intent="结账",
                ai_prompt="报总价、收钱找零、道谢",
                expect="用户完成付款（扫码 / 付现）",
            ),
        ],
        branches="超简单档 → 给提示词；进阶 → 说「这个买二送一哦」诱导用户应对促销",
        success="完成 问价 → 下单 → 结账",
    ),
    # 🟩 日常 D2
    Script(
        id="d2",
        title="跟朋友约周末",
        category="daily",
        level_range="HSK 3",
        goal="和朋友商量周末一起做什么",
        roles="AI = 中国朋友；用户 = 朋友",
        target_points=["想 / 打算", "提议「不如…吧」", "时间地点", "助词「的 / 得」"],
        interference_notes="約束(JP) → 中文「约 / 约好」；娘(JP=女儿) → 中文「娘」是妈妈 / 姑娘",
        beats=[
            Beat(
                intent="起话题",
                ai_prompt="问用户周末有没有空",
                expect="用户回应有没有空",
            ),
            Beat(
                intent="提议活动",
                ai_prompt="听用户的提议并回应",
                expect="用户提议一个活动（不如…吧）",
            ),
            Beat(
                intent="协商细节",
                ai_prompt="商量几点、在哪见面",
                expect="用户给出时间和地点",
            ),
            Beat(
                intent="敲定",
                ai_prompt="确认约定",
                expect="用户确认这个安排",
            ),
        ],
        branches="进阶 → AI 对用户的提议不感兴趣，逼用户换一个；卡住 → 给选项",
        success="约定了 活动 + 时间 + 地点",
    ),
    # 🟧 旅游 T1
    Script(
        id="t1",
        title="酒店入住 Check-in",
        category="travel",
        level_range="HSK 2-3",
        goal="在酒店前台办理入住",
        roles="AI = 前台；用户 = 旅客",
        target_points=[
            "预订 / 护照",
            "房型「单人间 / 双人间」",
            "几晚",
            "押金",
            "助词「了」",
        ],
        interference_notes="予約(JP) → 中文「预订」；部屋(JP) → 「房间」；荷物(JP) → 「行李」",
        beats=[
            Beat(
                intent="表明来意",
                ai_prompt="前台招呼，等用户说明",
                expect="用户说明已预订、报上名字",
            ),
            Beat(
                intent="核对身份",
                ai_prompt="核对预订、要护照",
                expect="用户出示护照、配合核对",
            ),
            Beat(
                intent="确认房型与押金",
                ai_prompt="确认房型 / 住几晚、收押金",
                expect="用户确认房型晚数、付押金",
            ),
            Beat(
                intent="完成入住",
                ai_prompt="给房卡、告知早餐时间",
                expect="用户拿房卡、问 / 记下早餐时间",
            ),
        ],
        branches="进阶 → 说「您预订的房型满了，给您升级 / 换房」处理突发；卡住 → 放慢 + 提示",
        success="完成 核对 → 拿到房卡",
    ),
    # 🟧 旅游 T2
    Script(
        id="t2",
        title="问路 + 打车",
        category="travel",
        level_range="HSK 2-3",
        goal="问路去某地，并打车前往",
        roles="AI = 路人，然后 = 出租车司机；用户 = 游客",
        target_points=[
            "怎么走",
            "方向「往前 / 左拐」",
            "远不远",
            "「到…多少钱」",
            "师傅",
        ],
        interference_notes="運転手(JP) → 中文常称「师傅」；切符(JP=票) → 打车不用，但易误用",
        beats=[
            Beat(
                intent="问路",
                ai_prompt="路人回答怎么走，并说有点远、建议打车",
                expect="用户拦住路人、问去某地怎么走",
            ),
            Beat(
                intent="打车上车",
                ai_prompt="切换成司机，等用户上车说目的地",
                expect="用户打车、告诉司机目的地",
            ),
            Beat(
                intent="确认价格 / 到达",
                ai_prompt="报大概价格 / 确认到达",
                expect="用户确认价格、到达目的地",
            ),
        ],
        branches="进阶 → 司机说那条路堵车建议绕路，用户需应对；卡住 → 用简单方位词 + 手势式描述",
        success="问到路 + 成功打车说清目的地",
    ),
]


# ── 查询函数 ──────────────────────────────────────────────────────
def list_scripts() -> list[Script]:
    """返回所有脚本（给前端列出场景清单）。"""
    return _SCRIPTS


def get_script(script_id: str) -> Script | None:  # 返回「Script 或 None」📘[手册:②]
    """按 id 取一个脚本；找不到返回 None（让调用方决定怎么兜底）。

    `next(生成器表达式, 默认值)`：从「按条件筛出的第一个」里取一个，没有就返回默认值 None。
    生成器表达式 `(s for s in _SCRIPTS if s.id == script_id)` ≈ JS 的 .find(...)。📘[手册:⑮]
    """
    return next((s for s in _SCRIPTS if s.id == script_id), None)
