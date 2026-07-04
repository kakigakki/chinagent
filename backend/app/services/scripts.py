"""场景脚本业务（M1 起，M5 重构）：脚本库数据 + 查询 + 「脚本引擎」。

- 脚本库：内置 12 个脚本（每个 HSK 等级 2 个，难度阶梯递增），「落成数据」写死在这里，不上数据库。
  M5 Part A 把原来 6 个（散乱等级）重排成「按 HSK 1~6 各 2 个」，并给 Script 加 hsk_level 字段分组。
- 查询：list_scripts() 给前端列清单、get_script(id) 按 id 取一个。
- 引擎 build_script_system_prompt()：把当前脚本**动态拼进系统提示词**，让小梅扮演角色、
  按节点推进、按用户水平升降档。M3.1 起支持**显式 beat 指针**（beat_index）：
  指针由前端持有、随请求往返，prompt 只注入「当前节点 + 下一节点预告」——
  推进判断从「LLM 读全部导演笔记自己猜」换成「代码管指针」（生硬感的结构性根源）。
  beat_index=None 时保持 M1 的无状态老行为（全 beats + 自己判断进度），CLI/旧调用不破坏。

数据形状(Beat/Script) 在 app/schemas/script.py。

📘 本文件涉及的难语法：⑦ 列表推导式 / ⑮ 生成器表达式 next() / ⑯ str.join / ⑰ enumerate
   —— 详见 PYTHON_NOTES.md
"""

from sqlmodel import Session

from app.prompts import TUTOR_SYSTEM_PROMPT
from app.schemas.script import Beat, Script

# ── 内置脚本库（12 个：每个 HSK 等级 2 个，难度随等级递增）──────────────
# 排列约定：按 hsk_level 升序、每级相邻两个成对。id 里 d1 保留给 L1 便利店（少动测试）。
# 每个脚本填全 Script 全部字段，beats 约 4 个，粒度对齐原 d1/b1。
# 难度阶梯：L1 极简短句 → L6 抽象长句 / 协商 / 交换观点。
_SCRIPTS: list[Script] = [
    # ═══ HSK 1 ═══════════════════════════════════════════════════════
    # L1-① 便利店买水（daily）——入门友好，id 保留为 d1
    Script(
        id="d1",
        title="在便利店买东西",
        category="daily",
        hsk_level=1,
        level_range="HSK 1",
        goal="在便利店买水和点心并结账",
        goals=["跟店员打招呼", "问清商品价格", "完成结账"],
        roles="AI = 店员；用户 = 顾客",
        target_points=["多少钱", "量词「瓶 / 个」", "这个 / 那个", "扫码 / 付现"],
        interference_notes="勘定(JP) → 中文「结账 / 买单」；大丈夫(JP) → 中文不用，说「没关系 / 可以」",
        beats=[
            Beat(intent="进店招呼", ai_prompt="用户进店，店员招呼", expect="用户回应招呼",
                 intent_ja="入店のあいさつ"),
            Beat(intent="问价", ai_prompt="回答用户问的商品价格", expect="用户问某商品多少钱",
                 intent_ja="値段を聞く"),
            Beat(
                intent="下单",
                ai_prompt="确认用户要买的东西和数量",
                expect="用户说出要买什么、买几个",
                intent_ja="注文する",
            ),
            Beat(
                intent="结账",
                ai_prompt="报总价、收钱找零、道谢",
                expect="用户完成付款（扫码 / 付现）",
                intent_ja="会計する",
            ),
        ],
        branches="超简单档 → 给提示词；进阶 → 说「这个买二送一哦」诱导用户应对促销",
        success="完成 问价 → 下单 → 结账",
        title_ja="コンビニで買い物",
        goal_ja="コンビニで水とお菓子を買って会計する",
        roles_ja="AI = 店員；ユーザー = お客さん",
        goals_ja=["店員にあいさつする", "商品の値段を聞く", "会計をすませる"],
    ),
    # L1-② 打招呼·自我介绍（social）——最基础的见面寒暄
    Script(
        id="l1-hello",
        title="打招呼·自我介绍",
        category="social",
        hsk_level=1,
        level_range="HSK 1",
        goal="第一次见面，用最简单的话打招呼并互相认识",
        goals=["主动跟对方打招呼", "说出自己的名字", "说清自己从哪来"],
        roles="AI = 刚认识的中国朋友「小王」；用户 = 初次见面的人",
        target_points=["你好 / 你叫什么名字", "我叫…", "我是日本人", "认识你很高兴"],
        interference_notes="名前(JP) → 中文「名字」；日本語里省主语习惯 → 中文要说出「我」「你」",
        beats=[
            Beat(intent="打招呼", ai_prompt="主动说「你好」并问对方好", expect="用户回「你好」",
                 intent_ja="あいさつする"),
            Beat(
                intent="问名字",
                ai_prompt="问「你叫什么名字？」",
                expect="用户说「我叫…」",
                intent_ja="名前を尋ねる",
            ),
            Beat(
                intent="说来自哪里",
                ai_prompt="问对方是哪国人 / 从哪来",
                expect="用户说「我是日本人」之类",
                intent_ja="出身を言う",
            ),
            Beat(
                intent="收尾",
                ai_prompt="说「认识你很高兴」",
                expect="用户回应「认识你很高兴」",
                intent_ja="あいさつで締める",
            ),
        ],
        branches="卡住 → 拆成一问一答、给示范短句；答得好 → 追问「你今年多大？」再练一句",
        success="完成 打招呼 → 报名字 → 说来自哪里",
        title_ja="あいさつ・自己紹介",
        goal_ja="初対面で、いちばん簡単な言い方であいさつしてお互いを知る",
        roles_ja="AI = 知り合ったばかりの中国人の友だち「王さん」；ユーザー = 初対面の人",
        goals_ja=["自分からあいさつする", "自分の名前を言う", "どこから来たか言う"],
    ),
    # ═══ HSK 2 ═══════════════════════════════════════════════════════
    # L2-① 餐厅点菜（daily）
    Script(
        id="l2-order",
        title="在餐厅点菜",
        category="daily",
        hsk_level=2,
        level_range="HSK 2",
        goal="在餐厅看菜单、点两三个菜和一杯饮料",
        goals=["向服务员要菜单或问菜", "点好菜和饮料", "吃完后买单"],
        roles="AI = 服务员；用户 = 顾客",
        target_points=["我要 / 来一个", "量词「份 / 碗 / 杯」", "好吃 / 辣不辣", "买单"],
        interference_notes="注文(JP) → 中文「点菜 / 点」；勘定(JP) → 「买单 / 结账」",
        beats=[
            Beat(intent="入座招呼", ai_prompt="服务员招呼、递菜单", expect="用户回应、要看菜单",
                 intent_ja="席についてあいさつ"),
            Beat(
                intent="推荐 / 问菜",
                ai_prompt="回答用户问的「这个辣不辣 / 好吃吗」",
                expect="用户问某个菜怎么样",
                intent_ja="料理について尋ねる",
            ),
            Beat(
                intent="点菜",
                ai_prompt="记下用户点的菜和数量",
                expect="用户用「我要 / 来一份…」点菜",
                intent_ja="注文する",
            ),
            Beat(
                intent="买单",
                ai_prompt="上菜后用户要买单，报总价",
                expect="用户说「买单 / 多少钱」",
                intent_ja="会計をたのむ",
            ),
        ],
        branches="卡住 → 给两个菜二选一；进阶 → 说「那个菜卖完了」逼用户改点别的",
        success="完成 点菜 → 确认 → 买单",
        title_ja="レストランで注文する",
        goal_ja="レストランでメニューを見て、料理を二、三品と飲み物を一杯注文する",
        roles_ja="AI = 店員；ユーザー = お客さん",
        goals_ja=["店員にメニューを頼む・料理を尋ねる", "料理と飲み物を注文する", "食べ終わったら会計する"],
    ),
    # L2-② 问路（travel）
    Script(
        id="l2-ask",
        title="向路人问路",
        category="travel",
        hsk_level=2,
        level_range="HSK 2",
        goal="拦住路人，问去某个地方怎么走",
        goals=["礼貌拦住路人开口", "问清怎么走", "向路人道谢"],
        roles="AI = 热心路人；用户 = 游客",
        target_points=["…怎么走", "方向「往前 / 左拐 / 右拐」", "远不远", "谢谢"],
        interference_notes="道(JP=みち)→ 中文「路」；駅(JP)→ 中文「车站 / 地铁站」",
        beats=[
            Beat(
                intent="拦人开口",
                ai_prompt="路人停下、等用户问",
                expect="用户礼貌拦住路人（请问…）",
                intent_ja="声をかける",
            ),
            Beat(
                intent="问怎么走",
                ai_prompt="用简单方位词回答怎么走",
                expect="用户问「去…怎么走」",
                intent_ja="行き方を聞く",
            ),
            Beat(
                intent="确认远近",
                ai_prompt="回答远不远、要走多久",
                expect="用户问「远不远 / 要走多久」",
                intent_ja="遠さを確認する",
            ),
            Beat(intent="道谢", ai_prompt="回应用户的道谢", expect="用户说「谢谢」",
                 intent_ja="お礼を言う"),
        ],
        branches="卡住 → 放慢 + 配「往前走、然后左拐」拆步；进阶 → 说「有点远，坐地铁吧」引出交通词",
        success="问清 方向 → 远近 → 道谢",
        title_ja="道行く人に道を尋ねる",
        goal_ja="通行人を呼び止めて、ある場所への行き方を尋ねる",
        roles_ja="AI = 親切な通行人；ユーザー = 旅行者",
        goals_ja=["ていねいに通行人に声をかける", "行き方をはっきり聞く", "通行人にお礼を言う"],
    ),
    # ═══ HSK 3 ═══════════════════════════════════════════════════════
    # L3-① 跟朋友约周末（social）
    Script(
        id="l3-weekend",
        title="跟朋友约周末",
        category="social",
        hsk_level=3,
        level_range="HSK 3",
        goal="和朋友商量周末一起做什么",
        goals=["提议一个周末活动", "商量好时间和地点", "确认这个约定"],
        roles="AI = 中国朋友；用户 = 朋友",
        target_points=["想 / 打算", "提议「不如…吧」", "时间地点", "助词「的 / 得」"],
        interference_notes="約束(JP) → 中文「约 / 约好」；娘(JP=女儿) → 中文「娘」是妈妈 / 姑娘",
        beats=[
            Beat(intent="起话题", ai_prompt="问用户周末有没有空", expect="用户回应有没有空",
                 intent_ja="話を切り出す"),
            Beat(
                intent="提议活动",
                ai_prompt="听用户的提议并回应",
                expect="用户提议一个活动（不如…吧）",
                intent_ja="活動を提案する",
            ),
            Beat(intent="协商细节", ai_prompt="商量几点、在哪见面", expect="用户给出时间和地点",
                 intent_ja="時間と場所を相談する"),
            Beat(intent="敲定", ai_prompt="确认约定", expect="用户确认这个安排",
                 intent_ja="約束を決める"),
        ],
        branches="进阶 → AI 对用户的提议不感兴趣，逼用户换一个；卡住 → 给选项",
        success="约定了 活动 + 时间 + 地点",
        title_ja="友だちと週末の約束をする",
        goal_ja="友だちと週末に一緒に何をするか相談する",
        roles_ja="AI = 中国人の友だち；ユーザー = 友だち",
        goals_ja=["週末の活動を提案する", "時間と場所を決める", "この約束を確認する"],
    ),
    # L3-② 药店买感冒药（daily）
    Script(
        id="l3-pharmacy",
        title="在药店买感冒药",
        category="daily",
        hsk_level=3,
        level_range="HSK 3",
        goal="描述感冒症状，请店员推荐并买对药",
        goals=["说出自己的感冒症状", "问清药怎么吃", "买下药并道谢"],
        roles="AI = 药店店员；用户 = 感冒的顾客",
        target_points=["描述症状「头疼 / 发烧 / 咳嗽」", "有点儿…", "怎么吃 / 一天几次", "副作用"],
        interference_notes="風邪(JP) → 中文「感冒」；薬(JP)→「药」；病院(JP=医院)→「医院」",
        beats=[
            Beat(
                intent="说来意",
                ai_prompt="店员招呼、问哪里不舒服",
                expect="用户说自己感冒了",
                intent_ja="来店の目的を伝える",
            ),
            Beat(
                intent="描述症状",
                ai_prompt="追问具体症状（发烧吗 / 咳嗽吗）",
                expect="用户描述头疼 / 发烧 / 咳嗽等",
                intent_ja="症状を説明する",
            ),
            Beat(
                intent="推荐药",
                ai_prompt="推荐一种药、说明怎么吃",
                expect="用户问「怎么吃 / 一天几次」",
                intent_ja="薬の飲み方を聞く",
            ),
            Beat(intent="买单", ai_prompt="报价、收钱、叮嘱多喝水", expect="用户付钱并道谢",
                 intent_ja="会計してお礼を言う"),
        ],
        branches="卡住 → 给「头疼吗？咳嗽吗？」逐项问；进阶 → 提醒「这个吃了会困」引出副作用词",
        success="完成 说症状 → 拿到合适的药 → 问清吃法",
        title_ja="薬局でかぜ薬を買う",
        goal_ja="かぜの症状を説明し、店員におすすめの薬を聞いて正しく買う",
        roles_ja="AI = 薬局の店員；ユーザー = かぜをひいたお客さん",
        goals_ja=["自分のかぜの症状を言う", "薬の飲み方をはっきり聞く", "薬を買ってお礼を言う"],
    ),
    # ═══ HSK 4 ═══════════════════════════════════════════════════════
    # L4-① 酒店入住（travel）
    Script(
        id="l4-hotel",
        title="酒店入住 Check-in",
        category="travel",
        hsk_level=4,
        level_range="HSK 4",
        goal="在酒店前台办理入住",
        goals=["说明自己有预订并报名字", "确认房型和住几晚", "拿到房卡完成入住"],
        roles="AI = 前台；用户 = 旅客",
        target_points=["预订 / 护照", "房型「单人间 / 双人间」", "几晚", "押金", "助词「了」"],
        interference_notes="予約(JP) → 中文「预订」；部屋(JP) → 「房间」；荷物(JP) → 「行李」",
        beats=[
            Beat(
                intent="表明来意",
                ai_prompt="前台招呼，等用户说明",
                expect="用户说明已预订、报上名字",
                intent_ja="来意を伝える",
            ),
            Beat(intent="核对身份", ai_prompt="核对预订、要护照", expect="用户出示护照、配合核对",
                 intent_ja="本人確認をする"),
            Beat(
                intent="确认房型与押金",
                ai_prompt="确认房型 / 住几晚、收押金",
                expect="用户确认房型晚数、付押金",
                intent_ja="部屋タイプとデポジットを確認する",
            ),
            Beat(
                intent="完成入住",
                ai_prompt="给房卡、告知早餐时间",
                expect="用户拿房卡、问 / 记下早餐时间",
                intent_ja="チェックインを済ませる",
            ),
        ],
        branches="进阶 → 说「您预订的房型满了，给您升级 / 换房」处理突发；卡住 → 放慢 + 提示",
        success="完成 核对 → 拿到房卡",
        title_ja="ホテルのチェックイン",
        goal_ja="ホテルのフロントでチェックインの手続きをする",
        roles_ja="AI = フロント係；ユーザー = 宿泊客",
        goals_ja=["予約があることを伝えて名前を言う", "部屋タイプと泊数を確認する", "ルームキーを受け取ってチェックインを済ませる"],
    ),
    # L4-② 电话改约时间（social）
    Script(
        id="l4-reschedule",
        title="打电话改约时间",
        category="social",
        hsk_level=4,
        level_range="HSK 4",
        goal="临时有事，打电话跟对方把约好的时间改到另一个时间",
        goals=["致歉并说明临时有事", "提出想改到的新时间", "和对方确认最终时间"],
        roles="AI = 约好碰面的朋友 / 熟人；用户 = 需要改约的一方",
        target_points=["不好意思 / 临时有事", "方便 / 不方便", "改到「要不…」", "「那就这么定了」"],
        interference_notes="都合(JP) → 中文「方便 / 时间」；予定(JP) → 「安排 / 计划」",
        beats=[
            Beat(
                intent="致歉起话头",
                ai_prompt="接电话、问什么事",
                expect="用户说「不好意思，临时有事」",
                intent_ja="謝って切り出す",
            ),
            Beat(
                intent="提出改约",
                ai_prompt="表示理解、问改到什么时候",
                expect="用户提议一个新时间",
                intent_ja="変更を申し出る",
            ),
            Beat(
                intent="协商",
                ai_prompt="说那个时间不太方便、给出冲突",
                expect="用户再退一步给新时间",
                intent_ja="日時を調整する",
            ),
            Beat(intent="确认", ai_prompt="复述并确认最终时间", expect="用户复述「那就这么定了」",
                 intent_ja="最終的な時間を確認する"),
        ],
        branches="进阶 → 再改一次时间加难度；卡住 → 直接给两个时间二选一",
        success="双方确认了一个新的具体时间并复述确认",
        title_ja="電話で約束の時間を変更する",
        goal_ja="急用ができて、約束していた時間を別の時間に変えてもらうよう電話する",
        roles_ja="AI = 会う約束をした友だち・知人；ユーザー = 予定を変えたい側",
        goals_ja=["謝って急用ができたことを伝える", "変更したい新しい時間を提案する", "相手と最終的な時間を確認する"],
    ),
    # ═══ HSK 5 ═══════════════════════════════════════════════════════
    # L5-① 面试·自我介绍与经历（business）
    Script(
        id="l5-interview",
        title="面试·自我介绍与经历",
        category="business",
        hsk_level=5,
        level_range="HSK 5",
        goal="在面试里做自我介绍、讲清工作经历和应聘动机",
        goals=["做一段完整的自我介绍", "讲清一段工作经历", "说明自己的应聘动机"],
        roles="AI = 面试官；用户 = 应聘者",
        target_points=["负责 / 从事", "「之所以…是因为」", "优势 / 擅长", "举例说明"],
        interference_notes="経験(JP) → 中文「经历 / 经验」；応募(JP) → 「应聘」；面接(JP) → 「面试」",
        beats=[
            Beat(
                intent="开场自我介绍",
                ai_prompt="请对方先做个自我介绍",
                expect="用户较完整地介绍姓名、背景",
                intent_ja="自己紹介から始める",
            ),
            Beat(
                intent="追问经历",
                ai_prompt="针对某段经历追问「具体负责什么」",
                expect="用户展开讲一段工作 / 项目经历",
                intent_ja="経歴を掘り下げて聞く",
            ),
            Beat(
                intent="问动机",
                ai_prompt="问「为什么想来我们公司」",
                expect="用户说明应聘动机（之所以…是因为…）",
                intent_ja="志望動機を尋ねる",
            ),
            Beat(
                intent="收尾提问",
                ai_prompt="问对方还有没有想了解的",
                expect="用户反问一个得体的问题",
                intent_ja="逆質問で締める",
            ),
        ],
        branches="进阶 → 追问「你最大的缺点是什么」压力提问；卡住 → 拆成「先说你做过什么，再说结果」",
        success="完成 自我介绍 → 讲清一段经历 → 说明动机",
        title_ja="面接・自己紹介と経歴",
        goal_ja="面接で自己紹介をし、職務経歴と志望動機をはっきり述べる",
        roles_ja="AI = 面接官；ユーザー = 応募者",
        goals_ja=["まとまった自己紹介をする", "ある職務経歴をはっきり話す", "自分の志望動機を説明する"],
    ),
    # L5-② 跟朋友聊一部电影（interest）
    Script(
        id="l5-movie",
        title="跟朋友聊一部电影",
        category="interest",
        hsk_level=5,
        level_range="HSK 5",
        goal="和朋友分享并讨论一部最近看的电影，说出感受和看法",
        goals=["跟朋友聊起一部看过的电影", "说说你喜不喜欢、为什么", "朋友看法不同时，解释你的想法"],
        roles="AI = 爱看电影的中国朋友；用户 = 朋友",
        target_points=[
            "剧情 / 主角 / 结局",
            "「觉得…」表达感受",
            "推荐 / 值得一看",
            "「虽然…但是…」",
        ],
        interference_notes="映画(JP) → 中文「电影」；感想(JP) → 中文常说「感受 / 看法」；主人公(JP)→「主角」",
        beats=[
            Beat(
                intent="起话题",
                ai_prompt="问对方最近看了什么电影",
                expect="用户说出一部电影并简述剧情",
                intent_ja="話題を切り出す",
            ),
            Beat(
                intent="谈感受",
                ai_prompt="问「你觉得怎么样」",
                expect="用户表达喜欢 / 不喜欢及理由",
                intent_ja="感想を話す",
            ),
            Beat(
                intent="交换看法",
                ai_prompt="给出一个不同的看法，制造小分歧",
                expect="用户回应、用「虽然…但是…」辩护自己的观点",
                intent_ja="意見を交わす",
            ),
            Beat(
                intent="推荐收尾",
                ai_prompt="问值不值得看",
                expect="用户给出推荐与否的结论",
                intent_ja="おすすめかどうかで締める",
            ),
        ],
        branches="进阶 → AI 唱反调逼用户论证；卡住 → 给「你喜欢主角吗？结局呢？」分点引导",
        success="完成 介绍电影 → 说清感受 → 交换一次看法",
        title_ja="友だちと映画について話す",
        goal_ja="最近見た映画について友だちと感想や意見を語り合う",
        roles_ja="AI = 映画好きの中国人の友だち；ユーザー = 友だち",
        goals_ja=["見た映画について友だちに話しかける", "好きかどうか・その理由を話す", "友だちと意見が違うとき、自分の考えを説明する"],
    ),
    # ═══ HSK 6 ═══════════════════════════════════════════════════════
    # L6-① 工作会议·协商方案（business）
    Script(
        id="l6-meeting",
        title="工作会议·协商方案",
        category="business",
        hsk_level=6,
        level_range="HSK 6",
        goal="在会议上就一个方案与对方协商，处理分歧并推动达成一致",
        goals=["说清你的方案和理由", "对方反对时，为你的方案解释", "和对方谈出一个都能接受的结果"],
        roles="AI = 持不同意见的同事 / 客户；用户 = 提案方",
        target_points=["提出方案「我建议…」", "「考虑到…」权衡", "让步「可以适当…」", "达成共识"],
        interference_notes="検討(JP) → 中文「考虑 / 研究」；提案(JP) → 中文也用「提案 / 方案」但搭配不同；折衷→「折中」",
        beats=[
            Beat(
                intent="陈述方案",
                ai_prompt="请用户先说明方案",
                expect="用户较完整地提出方案和理由",
                intent_ja="案を説明する",
            ),
            Beat(
                intent="提出异议",
                ai_prompt="就成本 / 时间提出反对意见",
                expect="用户回应质疑、为方案辩护",
                intent_ja="異議を出す",
            ),
            Beat(
                intent="协商折中",
                ai_prompt="坚持一部分、松动一部分，寻求折中",
                expect="用户提出让步或折中方案",
                intent_ja="折衷案を探る",
            ),
            Beat(
                intent="达成共识",
                ai_prompt="总结双方一致的部分",
                expect="用户复述确认结论和下一步",
                intent_ja="合意する",
            ),
        ],
        branches="进阶 → 再抛一个新顾虑逼用户临场应变；卡住 → 引导「先说说你最担心哪一点」聚焦",
        success="完成 陈述方案 → 处理异议 → 达成一个双方接受的结论",
        title_ja="会議・案をすり合わせる",
        goal_ja="会議である案について相手とすり合わせ、意見の違いを処理して合意に近づける",
        roles_ja="AI = 意見の異なる同僚・取引先；ユーザー = 提案する側",
        goals_ja=["自分の案と理由をはっきり述べる", "相手が反対したら、自分の案を説明する", "相手とお互い受け入れられる結果を話し合う"],
    ),
    # L6-② 就一个社会话题交换看法（interest）
    Script(
        id="l6-topic",
        title="就一个社会话题交换看法",
        category="interest",
        hsk_level=6,
        level_range="HSK 6",
        goal="围绕一个社会话题（如远程办公、少子化）有条理地表达观点并回应反驳",
        goals=["说清你支持还是反对、为什么", "举个例子说明你的看法", "对方反驳时，回应一下"],
        roles="AI = 观点相反的谈话对象；用户 = 表达己见的一方",
        target_points=[
            "「一方面…另一方面…」",
            "举例 / 数据支撑",
            "反驳「未必 / 不见得」",
            "「总的来说」总结",
        ],
        interference_notes="議論(JP) → 中文「讨论 / 争论」；問題(JP)→ 语境里常是「话题 / 问题」；立場→「立场」",
        beats=[
            Beat(
                intent="抛出话题",
                ai_prompt="提出一个社会话题并问对方看法",
                expect="用户表明立场并给出主要理由",
                intent_ja="話題を提示する",
            ),
            Beat(
                intent="要求论证",
                ai_prompt="追问「有什么依据 / 例子」",
                expect="用户用例子或数据支撑观点",
                intent_ja="根拠を求める",
            ),
            Beat(
                intent="反驳",
                ai_prompt="提出相反观点进行反驳",
                expect="用户回应反驳、承认部分同时坚持核心",
                intent_ja="反論する",
            ),
            Beat(
                intent="总结",
                ai_prompt="邀请对方做个小结",
                expect="用户用「总的来说」收束观点",
                intent_ja="まとめる",
            ),
        ],
        branches="进阶 → 步步紧逼要求界定概念；卡住 → 引导「先说你支持还是反对，再说一个理由」",
        success="完成 表明立场 → 举例论证 → 回应一次反驳 → 总结",
        title_ja="社会的な話題について意見を交わす",
        goal_ja="ある社会的な話題（在宅勤務、少子化など）について筋道立てて意見を述べ、反論に応じる",
        roles_ja="AI = 反対の立場の話し相手；ユーザー = 自分の意見を述べる側",
        goals_ja=["賛成か反対か・その理由をはっきり言う", "例を挙げて自分の考えを説明する", "相手が反論したら、それに応じる"],
    ),
]


# ── 查询函数 ──────────────────────────────────────────────────────
def list_scripts() -> list[Script]:
    """返回所有脚本（给前端列出场景清单）。"""
    return _SCRIPTS


def get_script(script_id: str) -> Script | None:
    """按 id 取一个**内置**脚本；找不到返回 None。

    `next(生成器表达式, 默认值)` ≈ JS 的 .find(...)。📘[手册:⑮]
    只查内置库（不碰数据库）——纯函数、可被离线调用（CLI / evals）。要连自定义脚本一起解析
    的调用方（chat / detect）用下面的 get_script_for。
    """
    return next((s for s in _SCRIPTS if s.id == script_id), None)


def get_script_for(session: Session, user_id: str, script_id: str) -> Script | None:
    """按 id 取一个脚本，**先查内置、再查该用户自定义**；都没有返回 None（M5 Part B）。

    chat / detect 拿一个 script_id 时要能同时命中内置脚本和用户自建脚本——两者在前端是一张列表。
    内置优先（不碰数据库、也不会被自定义脚本抢占内置 id）；内置没有再查自定义（带 user_id 校验，
    别人的脚本查不到）。get_script（纯内置、零 DB）保留给 CLI / evals 等无 session 的场景。

    延迟到函数内 import custom_scripts：避免模块顶层「scripts ↔ custom_scripts」互相 import 成环
    （custom_scripts 顶层已 import 本模块的兄弟件）。📘[手册:①]
    """
    builtin = get_script(script_id)
    if builtin is not None:
        return builtin
    from app.services import custom_scripts

    return custom_scripts.get_custom(session, user_id, script_id)


# ── 脚本引擎：把脚本拼成「场景版系统提示词」──────────────────────────
# 通用自适应规则：脚本没自带 adapt_rules 时用这套（对应脚本 PRD §5 的升降档表）。
_DEFAULT_ADAPT_RULES = """\
- 用户答得快且基本正确 → 升档：拉长句子、引入更高阶词汇、增加情节复杂度、减少提示。
- 用户卡住 / 答错 / 沉默 → 降档：缩短句子、给选项式提问、放慢、必要时用中文示范一句。
- 命中用户的薄弱点 → 当场温和纠正，并在后续节点再造场景考一次。
- 用户水平明显高于本脚本 → 跳过基础节点，直接进阶分支。"""


# 「保持角色」小节：三种形态共用（它不随节点变化）。单独抽出来是为了保证
# None 形态的输出和 M1 时代**逐字一致**——这段的每个字都不能动。
_ROLE_RULES_SECTION = """

## 保持角色（最重要！）
一条总原则：**你说出口的每个字，都必须是剧中角色（王经理/店员/前台…）会亲口说出来的话**，
并且像真人口语——纯文本，不加粗、不列清单。
反例（真人不会这样说话）：❌「（微笑着等您）」这类旁白动作、❌「ヒント：/提示：」这类标记、
❌「接下来我会问您…」这类报幕。
想帮卡住的用户，就用角色自己的口吻自然地帮（店员主动给两个选项、客户好奇地追问），
绝不跳出角色当老师。正式纠错由系统的纠错卡负责，不归你管。"""


def build_script_system_prompt(script: Script, beat_index: int | None = None) -> str:
    """把一个脚本渲染成「场景版系统提示词」= 基础人格 + 本场景任务说明。

    beat_index 三种形态（M3.1）：
    - None            → M1 老行为**逐字不变**：全部节点 + 「自己根据历史判断进度」（CLI/兼容）。
    - 0 <= i < 节点数 → 只注入「当前节点(全量) + 下一节点(仅预告)」，进度由代码管——
                        prompt 体积骤减，模型不用再猜进行到第几步。
    - i >= 节点数     → 收尾模式：所有节点已完成，自然收尾 + 简短肯定用户表现。
    """
    points_text = "、".join(script.target_points)  # 用顿号拼成一行 📘[手册:⑯]
    adapt_rules = script.adapt_rules or _DEFAULT_ADAPT_RULES  # 脚本自带优先，否则用通用 📘[手册:⑩]

    if beat_index is None:
        return _build_legacy_prompt(script, points_text, adapt_rules)
    if beat_index >= len(script.beats):
        return _build_wrapup_prompt(script, points_text)
    return _build_beat_prompt(script, beat_index, points_text, adapt_rules)


def _build_legacy_prompt(script: Script, points_text: str, adapt_rules: str) -> str:
    """None 形态：M1 的无状态老渲染，输出必须与改造前**逐字一致**（有测试锁住）。"""
    # enumerate(序列, start=1)：遍历时连「序号」一起给出。📘[手册:⑰⑦]
    beat_lines = [
        f"{i}. [{b.intent}] AI大致：{b.ai_prompt}｜期待用户：{b.expect}"
        for i, b in enumerate(script.beats, start=1)
    ]
    beats_text = "\n".join(beat_lines)  # 用换行拼成一整段 📘[手册:⑯]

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

    return TUTOR_SYSTEM_PROMPT + script_section + _ROLE_RULES_SECTION


def _scene_header(script: Script, points_text: str) -> str:
    """场景元信息小节：指针两形态（当前节点 / 收尾）共用的开头。"""
    return f"""

# 当前场景任务（脚本驱动）
你正在带用户完成一个**有目标的引导式场景练习**。请**扮演你的角色**，像真人一样自然演出，
**不要把下面的节点 / 分支内容当台词念给用户**——它们是给你的导演笔记。

- 场景：{script.title}（{script.category}）
- 难度基准：{script.level_range}（可按用户表现在 ±1~2 档间弹性调整）
- 你的目标：{script.goal}
- 角色：{script.roles}
- 本场景重点练 / 埋的点：{points_text}
- 母语干扰提醒（日本人易错）：{script.interference_notes}"""


def _build_beat_prompt(script: Script, beat_index: int, points_text: str, adapt_rules: str) -> str:
    """指针形态：只注入「当前节点（全量）+ 下一节点（仅预告）」——省 token 的主要来源。

    不再给全部节点概览，也删掉「自己判断进度」段：完成与否由 /detect 顺带判定、
    代码推进指针（见 routers/errors.py），模型只管演好眼前这一步。
    """
    total = len(script.beats)
    beat = script.beats[beat_index]

    section = (
        _scene_header(script, points_text)
        + f"""

## 当前节点（第 {beat_index + 1}/{total} 步）
- 这一步要推进到：{beat.intent}
- 你大致要说 / 问：{beat.ai_prompt}
- 期待用户：{beat.expect}"""
    )

    # 下一节点只给 intent 当「衔接预告」：让当前节点的收梢自然指向下一步，但别提前演。
    if beat_index + 1 < total:
        section += f"""

## 下一节点（预告，只为自然衔接，别提前演）
- {script.beats[beat_index + 1].intent}"""

    section += f"""

## 自适应分支
{script.branches}

## 自适应升降档规则
{adapt_rules}"""

    # 「完成标志」只在最后一个节点给（前面的节点用不上，纯浪费 token）。
    if beat_index == total - 1:
        section += f"""

## 完成标志
{script.success}"""

    section += """

## 运行方式
- 只演**当前节点**：把这一步该说的说完，就等用户回应。
- 对话刚开始（用户还没进入角色时），由你按当前节点**主动开场**，把用户带入场景。
- 节点是否完成由系统判定并推进，你**不用自己判断进度**，也不要重复之前节点的内容。"""

    return TUTOR_SYSTEM_PROMPT + section + _ROLE_RULES_SECTION


def _build_wrapup_prompt(script: Script, points_text: str) -> str:
    """收尾形态（beat_index 越过最后一个节点）：没有节点任务了，自然收尾。

    收尾不锁死：用户若继续聊，小梅以角色自由陪聊（base 人格仍在），不强制退出场景。
    """
    section = (
        _scene_header(script, points_text)
        + f"""

## 场景收尾（所有节点已完成）
本场景的全部节点都已经完成（完成标志：{script.success}）。请自然收尾：
用角色的口吻结束这段互动，并用一两句话**简短肯定用户这次的表现**，不要再开新的节点任务。
用户如果还想继续聊，就以你的角色自然陪聊即可。"""
    )

    return TUTOR_SYSTEM_PROMPT + section + _ROLE_RULES_SECTION
