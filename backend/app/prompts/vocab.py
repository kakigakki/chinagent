"""生词本相关的 system prompt（M4.5）：补词的日语释义 + 小梅推荐候选词。

两个 prompt 都配合 structured output 用（complete_structured）——模型只需产出结构化字段，
不参与聊天。补词用 detect 档小模型（任务窄、有 schema 约束，够用且便宜）。
"""

from app.models.vocab import VocabItem

# ── 手动加词：给一个中文词，补它的日语释义 ────────────────────────────
VOCAB_FILL_PROMPT = """\
你是面向「日本人学中文」的中日词典编者。用户给你一个中文词，你只做一件事：
用**日语**写出这个词简明、地道的释义（面向日本学习者）。

规则：
- meaning_ja 必须用**日语**（かな交じり）写，简洁——一两个日语词或一句短释义即可。
- 只解释这一个词的意思，别造句、别加拼音、别加多余说明。
- 若这个词是中日同形異義語（如「手纸/爱人/勉强」），释义要点出中文里的**真实含义**
  （别写成日语里的意思）。

示例：
- 「银行」→ meaning_ja「銀行」
- 「打招呼」→ meaning_ja「挨拶する」
- 「手纸」→ meaning_ja「トイレットペーパー（日本語の『手紙』ではない）」
"""


def build_suggest_prompt(
    count: int,
    hsk_level: int | None,
    existing_words: list[str],
) -> str:
    """组装「小梅推荐生词」的 prompt：结合用户档位 + 已有生词（避免重复）产 N 个候选。

    - count：要几个候选。
    - hsk_level：用户自报的 HSK 档位（None 就不提，让模型按"初中级"给）。
    - existing_words：用户已收的词，明确让模型别重复推荐。
    最近对话话题本期不接（chat 历史不流经推荐路由；留待 M5 有会话上下文时增强）。
    """
    level_line = (
        f"用户自报 HSK 水平约为 {hsk_level} 级，候选词的难度请贴着这个档位（略高一点点也行，用来拉伸）。"
        if hsk_level is not None
        else "用户没报水平，按初中级（HSK 3~4 档）给日常高频、实用的词。"
    )
    # 已有生词拼成一行，明确排除；空则说"暂无"。
    existing_line = "、".join(existing_words) if existing_words else "（暂无）"
    return f"""\
你是中文老师「小梅」，正在为一个日本学习者挑选值得学的新词。产出 {count} 个候选词。

挑词原则：
- {level_line}
- 挑**日常对话/常见场景**里真正用得上的词，别挑生僻、书面、专业术语。
- 每个候选给：word（中文词）、pinyin（带调拼音，如「yín háng」）、
  meaning_ja（**日语**释义，かな交じり）、reason（**日语**一句话说明为什么值得学，如「レストランでよく使う」）。
- **不要**推荐下面这些用户已经收过的词：{existing_line}
- 候选之间别重复，别凑数——宁可少给几个精准的。
"""


def build_vocab_section(due: list[VocabItem]) -> str:
    """把到期生词拼成「生词复现」小节；没有到期项返回空串（零注入、零额外 token）。

    体验和「薄弱点复现」(review.py) 同构，但语义相反：弱点是"他错过的"，生词是"他要学的新词"。
    调用方 `system + build_vocab_section(due)`——空串相加 = 原 prompt 逐字不变。
    每条压成一行（成本控制），只在**自由聊天**注入（场景模式已被 beat/纠错占满，见 chat.py）。
    """
    if not due:
        return ""

    # 每条一行：词（拼音，日语义）——给小梅"该把话题往哪引"的素材。
    lines = "\n".join(f"- {row.word}（{row.pinyin}，{row.meaning_ja}）" for row in due)
    return f"""

# 生词复现（内部任务，绝不能向用户明说）
他最近在学下面这些新词，现在到了该"自然地创造机会让他用一次"的时机：
{lines}

**从你的下一句回复就开始铺垫**——把话题自然地引到会用上这些词的方向，
问一个回答时多半要用到该词的问题（比如学「银行」就聊聊换钱/取钱的经历）。
看他这次能不能把词用出来。不要提"生词""复习"这类字眼，就当是普通聊天；
一次铺垫一个词就好，别把几个词硬挤进同一句。
"""
