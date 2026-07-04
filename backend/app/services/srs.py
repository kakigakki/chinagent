"""SRS 间隔重复调度器（M3-b）：决定"一个错误点下次什么时候再考"。

SRS = Spaced Repetition System（间隔重复）。核心直觉：
- 答对了 → 这个点比较稳，**拉长**下次复习间隔（1 天 → 2 天 → 4 天 …），慢慢"放生"。
- 答错了 → 还没掌握，**缩短**间隔（很快再考），并把"间隔系数"调小，让它后面也复习得更勤。

本模块是**纯函数**：只接收当前状态 + 这次答对没（+ 当前时间），算出新状态返回，
不碰数据库、不读全局时钟。好处是**极易单测**（给定输入必得固定输出）——见 tests/test_srs.py。
把"怎么存"留给 services/error_store.py、"什么时候调"留给对话流程（M3-c/M3-d）。

算法是简化版 SM-2（Anki 等用的经典算法）。传统 SM-2 按 0–5 打分；我们的对话场景只有
"这次又犯没犯"这一个二元信号，所以简化成 correct: bool。参数都集中在下面，将来 M4 可按评估调。

📘 本文件涉及的难语法：㉘ @dataclass / ㉙ datetime + timedelta（时间运算）—— 详见 PYTHON_NOTES.md
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal, Protocol

# 掌握度三态：待复习 → 巩固中 → 已掌握（对应 PRD §7 mastery_state）。
MasteryState = Literal["to_review", "learning", "mastered"]

# ── SRS 参数（"旋钮"，集中放这里便于将来按 M4 评估调） ────────────────────
EASE_DEFAULT = 2.0  # 初始间隔系数：答对一次，下次间隔大约 ×2
EASE_MIN = 1.3  # 系数下限（SM-2 经典值）：再难也不至于无限频繁
EASE_BONUS = 0.15  # 答对：系数 +0.15（越答对越往后拉）
EASE_PENALTY = 0.20  # 答错：系数 -0.20（越答错越勤复习）
FIRST_INTERVAL_DAYS = 1.0  # 首次答对后的间隔（1 天）
LAPSE_INTERVAL_DAYS = 0.5  # 答错后重置到的短间隔（半天后再考）
MASTERED_THRESHOLD_DAYS = 21.0  # 间隔拉到 ≥21 天，视为"已掌握"

# ── 浮现节流旋钮（M4.7 一期）：解决"每个 session 都被同一个点反复轰炸"的痛点 ──────
# 这三个常量和上面的 SRS 系数是一伙的（都放这里做"单一真相源"），但语义不同：
# 上面管"下次什么时候该考"（SRS 调度），下面管"到期了也别一直冒/别刚犯就追问"（浮现节流）。
SURFACE_COOLDOWN_HOURS = 20  # 同一点两次被小梅"考"的最小间隔——一天最多考一次，杜绝每 session 轰炸
INITIAL_DELAY_HOURS = 4  # 新点初始延迟：刚犯的错/刚加的词不立即到期，下个 session 才进复习队列
OVEREXPOSED_K = 3  # 被浮现这么多次仍没被判"用对" → 温和推进一档，别让它永远卡 to_review、天天来


@dataclass
class SrsState:
    """一个错误点的 SRS 状态快照。和 StoredError 上的同名字段一一对应。

    @dataclass 自动生成 __init__/__repr__/__eq__ 等样板——只需声明字段。📘[手册:㉘]
    单独抽成 dataclass（而不是直接收发 StoredError）是为了让调度逻辑**不依赖数据库模型**，
    纯粹好测。调用方负责在 StoredError 和它之间搬字段。
    """

    mastery_state: MasteryState
    ease_factor: float
    interval_days: float
    next_review_at: datetime


def initial_state(now: datetime) -> SrsState:
    """新发现的错误点的初始 SRS 状态：待复习、系数默认、间隔 0。

    M4.7 一期改动：next_review_at 不再是"立刻到期"（now），而是 now + INITIAL_DELAY_HOURS。
    原来"发现即到期"会让刚犯的错/刚加的词在**同一个 session 的下一条消息**就被追问，很烦；
    加个小延迟让它下个 session 才进复习队列——刚学的东西给点消化时间，符合直觉也更不打扰。
    错误点和生词共用本函数，两边都受益。"""
    return SrsState(
        mastery_state="to_review",
        ease_factor=EASE_DEFAULT,
        interval_days=0.0,
        next_review_at=now + timedelta(hours=INITIAL_DELAY_HOURS),
    )


def schedule(state: SrsState, correct: bool, now: datetime) -> SrsState:
    """根据"这次答对没"算出新的 SRS 状态。纯函数：同样的输入永远得同样的输出。

    - correct=True（这轮没再犯这个点）：拉长间隔、系数 +bonus、掌握度前进。
    - correct=False（又犯了）：重置成短间隔、系数 -penalty、退回"待复习"。
    """
    if correct:
        # 系数随每次答对略增（无上限），下次间隔拉得更长。
        ease = state.ease_factor + EASE_BONUS
        # 首次（之前 interval 还是 0）从 1 天起步；之后每次 ×ease。
        interval = FIRST_INTERVAL_DAYS if state.interval_days <= 0 else state.interval_days * ease
        # 间隔足够长就算"已掌握"，否则是"巩固中"。
        mastery: MasteryState = "mastered" if interval >= MASTERED_THRESHOLD_DAYS else "learning"
    else:
        # 答错：系数下调但不低于下限；间隔重置成半天；退回待复习。
        ease = max(EASE_MIN, state.ease_factor - EASE_PENALTY)
        interval = LAPSE_INTERVAL_DAYS
        mastery = "to_review"

    # timedelta(days=...) 支持小数（0.5 天 = 12 小时）。datetime + timedelta = 新的时间点。📘[手册:㉙]
    return SrsState(
        mastery_state=mastery,
        ease_factor=ease,
        interval_days=interval,
        next_review_at=now + timedelta(days=interval),
    )


# ── SRS ↔ 数据库行 的搬运（M4.5 抽取）───────────────────────────────────
# 原来 error_store 里有个私有的 _apply_srs，专把 StoredError 行的 SRS 字段搬进 SrsState、
# 调 schedule、再搬回去。M4.5 的 VocabItem 有**完全同名**的四个 SRS 字段，逻辑一模一样——
# 与其在 vocab_store 里复制一份（两处 schedule 逻辑早晚漂移），不如抽到这里做成
# **鸭子类型（duck-typed）** 的共用件：只要一个对象有那四个属性、能被赋值，就能用。
# 这样 error_store / vocab_store 都调这一个，schedule 调度逻辑只有一处真相。


class _SrsRow(Protocol):
    """ "长得像 SRS 行"的鸭子类型协议：有这四个可读写属性即可（StoredError / VocabItem 都满足）。

    Protocol（结构化子类型）≈ TS 的 interface / 结构类型：不要求显式继承，只看"形状"对不对。
    这里只为让类型检查器认得 apply_to_row 的参数，运行期不做任何检查。
    """

    mastery_state: str
    ease_factor: float
    interval_days: float
    next_review_at: datetime


def apply_to_row(row: _SrsRow, correct: bool, now: datetime) -> None:
    """把一行的 SRS 四字段组装成 SrsState → 调 schedule() 算新状态 → 原地写回这一行。

    schedule 坚持纯函数、不依赖数据库模型（好测），所以「和数据库行互相搬字段」的脏活
    收在这里做一次，供所有仓储层（error_store / vocab_store）共用。只改内存里的 row，
    commit 由调用方负责。
    """
    state = SrsState(
        # 库里存的是普通 str，运行期一定是三个合法值之一（写入口都经过本模块的 Literal）。
        mastery_state=row.mastery_state,  # pyright: ignore[reportArgumentType]
        ease_factor=row.ease_factor,
        interval_days=row.interval_days,
        next_review_at=row.next_review_at,
    )
    new = schedule(state, correct=correct, now=now)
    row.mastery_state = new.mastery_state
    row.ease_factor = new.ease_factor
    row.interval_days = new.interval_days
    row.next_review_at = new.next_review_at
