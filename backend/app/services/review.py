"""翻卡复习模式业务（M4.7 二期 B）：主动、集中地把到期项刷一遍。

被动注入（chat 里回灌到期错误/生词）是"守株待兔"；本模块补一个**主动**的复习流：
用户想练时一次发一叠卡（错误 + 生词合并），翻卡答题、判分、答对的推进 SRS。

三件事：
- summary()：数到期数（错误 + 生词），供入口徽章。
- build_deck()：发牌——捞到期项 → **一次批量 LLM** 出题 → 记浮现 → 组装成一叠 ReviewCard。
- grade()：判分——按 kind+ref 找回原项 → **独立判官**判对错 → 对则推进 SRS。

**完全独立于 detect / beat / 目标判官 / 生词判官**：另起的 prompt（prompts/review_quiz.py）+
schema（schemas/review.py）+ 本 service。复用现有 SRS / store（due_* / record_surfaced /
mark_reviewed / _find_*），**不改任何调度参数**。复习流不进 messages、不污染对话。

判官从严（同 vocab_judge / goal_judge），反馈日语。出错**不吞**——让异常上抛，
由路由层 catch 成 502（build_deck / grade），或 catch 成全 0（summary，徽章隐）。

📘 本文件涉及的难语法：⑦ 列表推导式 / ⑰ enumerate / ⑲ Literal / ⑳ 排序 key —— 详见 PYTHON_NOTES.md
"""

from datetime import datetime

from pydantic import BaseModel
from sqlmodel import Session

from app.llm import complete_structured
from app.models.error import StoredError
from app.models.vocab import VocabItem
from app.prompts import REVIEW_GRADE_PROMPT, REVIEW_QUIZ_PROMPT
from app.schemas.review import GradeRequest, GradeResult, ReviewCard, ReviewSize, ReviewSummary
from app.services import error_store, vocab_store

# 三档复习量 → 真实张数（design.md）。large 上限 30（一叠再多也刷不动）。
SIZE_MAP: dict[ReviewSize, int] = {"small": 5, "medium": 10, "large": 30}

# summary 计数时的取数上限：只是数个数，取够大即可（不逐条展示，不必真捞全量）。
_SUMMARY_CAP = 99


class QuizBatch(BaseModel):
    """批量出题的 LLM 输出结构：对齐候选顺序的题目列表。

    只要这一个字段：任务窄、schema 收紧，识别档小模型也稳。长度不齐由 service 兜底补齐，
    不让 index 错位。
    """

    questions: list[str]


class GradeVerdict(BaseModel):
    """判分的 LLM 输出结构：判对错 + 一句面向用户的日语反馈。

    feedback 的日语约束在 REVIEW_GRADE_PROMPT 里强说明（不在这里硬卡 field_validator——
    卡太死会让判官频繁重试甚至失败，复习判分是即时交互，prompt 强约束足够）。
    """

    correct: bool
    feedback: str


def summary(session: Session, user_id: str, now: datetime) -> ReviewSummary:
    """数该用户到期待复习的错误 / 生词数（放宽 cooldown，只按 next_review_at ≤ now）。

    供入口徽章：total=0 时前端不显徽章。放宽 cooldown（respect_cooldown=False）——复习是
    用户主动发起的集中练习，不该被"每 session 别轰炸"的浮现节流挡住（那是给被动注入用的）。
    """
    errors = error_store.due_errors(
        session, user_id, now, limit=_SUMMARY_CAP, respect_cooldown=False
    )
    vocab = vocab_store.due_vocab(session, user_id, now, limit=_SUMMARY_CAP, respect_cooldown=False)
    due_errors = len(errors)
    due_vocab = len(vocab)
    return ReviewSummary(
        due_errors=due_errors,
        due_vocab=due_vocab,
        total=due_errors + due_vocab,
    )


def build_deck(session: Session, user_id: str, size: ReviewSize, now: datetime) -> list[ReviewCard]:
    """发牌：捞到期项（错误 + 生词合并、最过期优先）→ 批量出题 → 记浮现 → 组装成一叠卡。

    步骤：
    1. 各捞至多 n 条到期项（放宽 cooldown），合并成候选、按 next_review_at 升序（最过期在前），取前 n。
    2. **一次批量** complete_structured 出题（默认识别档）；长度不齐用兜底题补齐，不错位。
    3. record_surfaced（错误按 dedup_key / 生词按 word）——标记"刚被小梅考了一次"，
       和被动注入共享一套节流：复习过的项冷却期内不会再被 chat 那边冒出来，两边不打架。
    4. 组装 ReviewCard[]（错误卡填 original/correction/explanation/error_type；生词卡填
       word/pinyin/meaning_ja；ref = dedup_key / word）。

    到期不足按现有的来（有几张发几张）；一张都没有 → 返回空列表（路由/前端给空状态）。
    出题失败**不吞**——异常上抛，由路由 catch 成 502。
    """
    n = SIZE_MAP[size]

    # 1. 捞到期项（各最多 n 条，放宽 cooldown），合并、按到期时间升序、取前 n。
    errors = error_store.due_errors(session, user_id, now, limit=n, respect_cooldown=False)
    vocab = vocab_store.due_vocab(session, user_id, now, limit=n, respect_cooldown=False)
    # 合并成一叠候选（保留原行对象，后面组卡要读它的字段）。
    candidates: list[StoredError | VocabItem] = [*errors, *vocab]
    # 按 next_review_at 升序：最过期（该复习最久）的排前面。📘[手册:⑳]
    candidates.sort(key=lambda row: row.next_review_at)
    candidates = candidates[:n]

    if not candidates:
        return []  # 没有到期项 → 空叠（前端给"今天没有要复习的啦～"）

    # 2. 把候选编号拼成一段 user 文本，一次批量出题。
    lines: list[str] = []
    for i, row in enumerate(candidates, start=1):  # 📘[手册:⑰]
        if isinstance(row, StoredError):
            lines.append(
                f"{i}. 【错误点】原话:「{row.original}」/ 正确说法:「{row.correction}」/ "
                f"说明:{row.explanation}"
            )
        else:
            lines.append(f"{i}. 【生词】词:「{row.word}」/ 意思:{row.meaning_ja}")
    numbered = "\n".join(lines)
    convo = [
        {
            "role": "user",
            "content": f"下面是待复习项（已编号，共 {len(candidates)} 项）：\n{numbered}\n\n"
            f"请严格按编号顺序，为每一项各出一道小题，返回 {len(candidates)} 个题目。",
        }
    ]
    # 默认识别档（不传 model）：出题窄任务，便宜档够用。出错不接——让它抛给路由。
    batch = complete_structured(convo, REVIEW_QUIZ_PROMPT, QuizBatch)
    questions = batch.questions

    # 3. 记浮现（错误按 dedup_key / 生词按 word）——和被动注入共享节流，避免刚复习完又被 chat 冒。
    dedup_keys = [row.dedup_key for row in candidates if isinstance(row, StoredError)]  # 📘[手册:⑦]
    words = [row.word for row in candidates if isinstance(row, VocabItem)]
    error_store.record_surfaced(session, user_id, dedup_keys, now)
    vocab_store.record_surfaced(session, user_id, words, now)

    # 4. 组装成一叠 ReviewCard；长度不齐用兜底题补齐（别让 index 错位）。
    cards: list[ReviewCard] = []
    for i, row in enumerate(candidates):
        # 出题数可能 < 候选数（模型偶尔少吐）：缺的用兜底题，index 严格对齐候选。
        question = questions[i] if i < len(questions) else _fallback_question(row)
        if isinstance(row, StoredError):
            cards.append(
                ReviewCard(
                    kind="error",
                    ref=row.dedup_key,
                    question=question,
                    original=row.original,
                    correction=row.correction,
                    explanation=row.explanation,
                    error_type=row.type,
                )
            )
        else:
            cards.append(
                ReviewCard(
                    kind="vocab",
                    ref=row.word,
                    question=question,
                    word=row.word,
                    pinyin=row.pinyin,
                    meaning_ja=row.meaning_ja,
                )
            )
    return cards


def _fallback_question(row: StoredError | VocabItem) -> str:
    """出题数不足时的兜底题（不调 LLM，纯拼字符串），保证每张候选都有题、index 不错位。"""
    if isinstance(row, StoredError):
        return f"请把上次说错的「{row.correction}」正确地说一遍。"
    return f"请用「{row.word}」说一句话。"


def grade(session: Session, user_id: str, req: GradeRequest, now: datetime) -> GradeResult:
    """判分：按 kind+ref 找回原项 → 独立判官判对错 → 对则推进 SRS，错则不动。

    - 找不到原项（清单可能刚变 / 被删）→ 直接返回 correct=False + 一句日语提示，不调 LLM。
    - 否则把「考的点（error: correction/explanation；vocab: word/meaning_ja）+ 小梅的题 +
      用户答案」拼成 user 文本，complete_structured(response_model=GradeVerdict)（默认识别档）。
    - correct → mark_reviewed（error 按 dedup_key / vocab 按 word）推进 SRS（间隔拉长）；错 → SRS 不动。

    出错**不吞**——异常上抛，由路由 catch 成 502（前端可重试）。
    """
    # 按来源找回原项，同时取出"考的点"喂给判官。
    if req.kind == "error":
        error_row = error_store._find_error(session, user_id, req.ref)
        if error_row is None:
            return GradeResult(correct=False, feedback="この項目が見つかりませんでした。")
        point = f"正确说法:「{error_row.correction}」/ 说明:{error_row.explanation}"
    else:
        vocab_row = vocab_store._find_vocab(session, user_id, req.ref)
        if vocab_row is None:
            return GradeResult(correct=False, feedback="この項目が見つかりませんでした。")
        point = f"目标词:「{vocab_row.word}」/ 意思:{vocab_row.meaning_ja}"

    convo = [
        {
            "role": "user",
            "content": f"这道题考的点：{point}\n"
            f"小梅出的题：{req.question}\n"
            f"用户的答案：{req.answer}\n\n"
            "请判断用户是否正确达成了这道题考的点，并给一句面向用户的日语反馈。",
        }
    ]
    verdict = complete_structured(convo, REVIEW_GRADE_PROMPT, GradeVerdict)

    # 判对 → 推进 SRS（同"对话里自然用对"完全一条路，只复用不改调度）。判错 → 不动。
    if verdict.correct:
        if req.kind == "error":
            error_store.mark_reviewed(session, user_id, [req.ref], now)
        else:
            vocab_store.mark_reviewed(session, user_id, [req.ref], now)

    return GradeResult(correct=verdict.correct, feedback=verdict.feedback)
