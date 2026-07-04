"""生词本的业务层（M4.5）：补拼音（零 LLM）+ 补日语释义（LLM）+ 推荐候选（LLM）。

和 vocab_store（仓储层，只管增删查）分开：本层管"一个词怎么变成一条完整的生词"
（拼音、释义从哪来）和"小梅怎么挑词"。落库交给 vocab_store，路由把两层串起来。

补拼音特意用 pypinyin 的**词级**读音（`pinyin(word, style=Style.TONE)`）而不是 M3.5 的
逐字 annotate：整词喂进去能靠内置词库消歧多音字（「银行」→ háng 而非 xíng），生词本要带调，
词级更准。零 LLM、零网络。

📘 本文件涉及的难语法：⑯ str.join / ⑦ 列表推导式 —— 详见 PYTHON_NOTES.md
"""

from pypinyin import Style, pinyin

from app.llm import complete_structured
from app.prompts import VOCAB_FILL_PROMPT, build_suggest_prompt
from app.schemas.vocab import SuggestResponse, VocabCandidate, VocabFill


def word_pinyin(word: str) -> str:
    """把一个中文词转成带调拼音（空格分隔），如「银行」→「yín háng」。

    pinyin(word, style=Style.TONE) 返回 [['yín'], ['háng']]（每字一项、值是候选读音列表，
    不开 heteronym 时列表只 1 个元素取 [0]）——用空格 join 成一行读音。📘[手册:⑯]
    非汉字（标点/字母）会被原样返回，一并拼上（生词本一般是纯汉字词，边缘情况不特殊处理）。
    """
    return " ".join(item[0] for item in pinyin(word, style=Style.TONE))


def fill_word(word: str) -> VocabFill:
    """给一个词补日语释义（一次 structured 调用）。拼音不在这里补——由 word_pinyin 零 LLM 出。

    用 detect 档小模型（complete_structured 内部走 settings.detect_model）：任务窄、有 schema
    约束（meaning_ja 必须含假名，校验不过 instructor 会让模型重做），小模型够用且便宜。
    """
    # messages 里放一条"要补的词"，system 是词典编者 prompt。
    messages = [{"role": "user", "content": word}]
    return complete_structured(messages, VOCAB_FILL_PROMPT, VocabFill)


def suggest_words(
    count: int,
    hsk_level: int | None,
    existing_words: list[str],
) -> list[VocabCandidate]:
    """让小梅推荐 count 个候选词（一次 structured 调用产出全部）。

    结合用户档位 + 已有生词（prompt 里明确排除，避免重复推荐）。**只产候选返回**，
    落库与否由用户在前端勾选决定（路由不在这里写库）——避免硬塞。
    出错兜底成空列表：推荐是"锦上添花"，LLM 抽风不该让 /vocab/suggest 500。
    """
    prompt = build_suggest_prompt(count, hsk_level, existing_words)
    messages = [{"role": "user", "content": f"请推荐 {count} 个候选词。"}]
    try:
        result = complete_structured(messages, prompt, SuggestResponse)
    except Exception:
        return []
    # 模型偶尔会多给/少给，截到 count 以内（宁少勿多，别刷屏）。
    return result.candidates[:count]
