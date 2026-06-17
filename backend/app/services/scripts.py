"""场景脚本业务（M1）：脚本库数据 + 查询 + 「脚本引擎」。

- 脚本库：把 docs/script-library-starter.md 的 6 个起步脚本「落成数据」（写死在这里，不上数据库）。
- 查询：list_scripts() 给前端列清单、get_script(id) 按 id 取一个。
- 引擎 build_script_system_prompt()：把当前脚本**动态拼进系统提示词**，让小梅扮演角色、
  按节点推进、按用户水平升降档。本期采用**无状态**做法——把完整脚本+对话历史交给 LLM，
  由它自己根据历史判断进行到哪一步（显式 beat 状态机留作后续增强）。

数据形状(Beat/Script) 在 app/schemas/script.py。

📘 本文件涉及的难语法：⑦ 列表推导式 / ⑮ 生成器表达式 next() / ⑯ str.join / ⑰ enumerate
   —— 详见 PYTHON_NOTES.md
"""

from app.prompts import TUTOR_SYSTEM_PROMPT
from app.schemas.script import Beat, Script

# ── 起步脚本库（6 个）──────────────────────────────────────────────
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
        target_points=["时间表达", "方便 / 不方便", "改约「要不…」", "确认「那就这么定了」"],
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
            Beat(intent="进店招呼", ai_prompt="用户进店，店员招呼", expect="用户回应招呼"),
            Beat(intent="问价", ai_prompt="回答用户问的商品价格", expect="用户问某商品多少钱"),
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
            Beat(intent="起话题", ai_prompt="问用户周末有没有空", expect="用户回应有没有空"),
            Beat(
                intent="提议活动",
                ai_prompt="听用户的提议并回应",
                expect="用户提议一个活动（不如…吧）",
            ),
            Beat(intent="协商细节", ai_prompt="商量几点、在哪见面", expect="用户给出时间和地点"),
            Beat(intent="敲定", ai_prompt="确认约定", expect="用户确认这个安排"),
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
        target_points=["预订 / 护照", "房型「单人间 / 双人间」", "几晚", "押金", "助词「了」"],
        interference_notes="予約(JP) → 中文「预订」；部屋(JP) → 「房间」；荷物(JP) → 「行李」",
        beats=[
            Beat(
                intent="表明来意",
                ai_prompt="前台招呼，等用户说明",
                expect="用户说明已预订、报上名字",
            ),
            Beat(intent="核对身份", ai_prompt="核对预订、要护照", expect="用户出示护照、配合核对"),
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
        target_points=["怎么走", "方向「往前 / 左拐」", "远不远", "「到…多少钱」", "师傅"],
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


def get_script(script_id: str) -> Script | None:
    """按 id 取一个脚本；找不到返回 None。

    `next(生成器表达式, 默认值)` ≈ JS 的 .find(...)。📘[手册:⑮]
    """
    return next((s for s in _SCRIPTS if s.id == script_id), None)


# ── 脚本引擎：把脚本拼成「场景版系统提示词」──────────────────────────
# 通用自适应规则：脚本没自带 adapt_rules 时用这套（对应脚本 PRD §5 的升降档表）。
_DEFAULT_ADAPT_RULES = """\
- 用户答得快且基本正确 → 升档：拉长句子、引入更高阶词汇、增加情节复杂度、减少提示。
- 用户卡住 / 答错 / 沉默 → 降档：缩短句子、给选项式提问、补一句日语提示、放慢、必要时示范一句。
- 命中用户的薄弱点 → 当场温和纠正，并在后续节点再造场景考一次。
- 用户水平明显高于本脚本 → 跳过基础节点，直接进阶分支。"""


def build_script_system_prompt(script: Script) -> str:
    """把一个脚本渲染成「场景版系统提示词」= 基础人格 + 本场景任务说明。"""
    # enumerate(序列, start=1)：遍历时连「序号」一起给出。📘[手册:⑰⑦]
    beat_lines = [
        f"{i}. [{b.intent}] AI大致：{b.ai_prompt}｜期待用户：{b.expect}"
        for i, b in enumerate(script.beats, start=1)
    ]
    beats_text = "\n".join(beat_lines)  # 用换行拼成一整段 📘[手册:⑯]
    points_text = "、".join(script.target_points)
    adapt_rules = script.adapt_rules or _DEFAULT_ADAPT_RULES  # 脚本自带优先，否则用通用 📘[手册:⑩]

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
- 完成所有节点后，自然收尾，并简短肯定用户这次的表现。

## 保持角色（最重要！）
你**只输出剧中角色会亲口说出来的话**（如王经理/店员/前台），除此之外一个字都不要多。

**严禁**下面这些「出戏」内容（真人对话里不会有）：
- 括号里的舞台提示 / 旁白 / 动作说明 —— ❌「（轻轻等您说）」❌「（微笑）」
- 给自己加的提示标记 —— ❌「💡」❌「ヒント：」❌「提示：」
- 自我叙述 / 报幕 —— ❌「我想了解一下…」❌「我先问您…」❌「接下来我会…」（要问就直接问那句）
- 把节点/分支笔记复述出来

想帮卡住的用户时，**用角色自己的口吻自然地说**（比如客户好奇地追问、店员主动给两个选项），
绝不要跳出角色去当老师。正式纠错由系统的纠错卡负责，不归你管。"""

    return TUTOR_SYSTEM_PROMPT + script_section
