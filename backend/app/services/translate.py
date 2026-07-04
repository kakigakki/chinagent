"""翻译辅助·理解侧的业务层（M4.6）：分词（零 LLM）+ 语境查义（LLM）+ 整句翻译（LLM）。

三件事各一函数：
- segment：jieba 把小梅一条消息切成词，含汉字的词顺带用 pypinyin 出词级带调拼音
  （纯本地、零 LLM、零网络）。关键决定见 design.md——分词和拼音一次返回，前端
  「词可点 + 词上带 ruby」两功能共存，不用调两次。
- define_word：拼音复用 vocab.word_pinyin（零 LLM），meaning_ja 走 complete_structured
  （detect 档 mini）出**语境义**——prompt 给「词 + 整句 context」，要"在这句里的意思"。
- translate_sentence：complete_structured（detect 档）出日语整句翻译。

为什么用 detect 档小模型：查义/翻译任务窄、有 schema + 含假名 validator 约束，mini 够用且便宜
（同 vocab.fill_word 的取舍）。

**设计铁律（PRD）**：本层所有产出只在 UI 展示层用，绝不进 /chat 的对话上下文——所以既不碰
detect 的 prompt，也不流经对话历史，evals 免跑。

jieba 首次调用会惰性加载内置词典（约几百 ms，仅一次）；纯 Python、无外部服务。

📘 本文件涉及的难语法：② 类型注解 / ⑦ 列表推导式 / ⑯ str.join / ㉒ field_validator
   —— 详见 PYTHON_NOTES.md（新增 ㊳ jieba 分词）
"""

import re

import jieba
from pypinyin import Style, pinyin

from app.llm import complete_structured
from app.prompts import SENTENCE_TRANSLATE_PROMPT, WORD_DEFINE_PROMPT
from app.schemas.translate import SegmentToken, TranslateResponse, WordDef

# 「含不含汉字」的判断：CJK 统一表意文字基本区（含扩展 A 起始）。有命中 = 这是个中文词、
# 值得注音且可点；否则（标点/外文/空白）py=None、前端原样输出不可点。
# 用 一-鿿（常用汉字）够覆盖对话文本；生僻扩展区极少出现在小梅回复里，从简。
_HAS_HAN = re.compile(r"[一-鿿]")


def segment(text: str) -> list[SegmentToken]:
    """把一段中文切成「可点的词」，含汉字的词顺带出词级带调拼音（纯本地）。

    jieba.lcut 返回一个词列表（如 '我去银行' → ['我', '去', '银行']）。对每个词：
    - 含汉字 → 用 pypinyin 的**词级**读音（整词喂进去靠内置词库消歧多音字，
      「银行」→ háng 而非 xíng），空格 join 成一行拼音。📘[手册:⑯]
    - 不含汉字（标点/外文/空白）→ py=None，前端原样输出、不可点。
    """
    if not text:
        return []
    tokens: list[SegmentToken] = []
    for word in jieba.lcut(text):  # jieba 精确模式分词 📘[手册:㊳]
        if _HAS_HAN.search(word):
            # pinyin(word, style=Style.TONE) → [['yín'], ['háng']]（每字一项、取候选 [0]）。
            py = " ".join(item[0] for item in pinyin(word, style=Style.TONE))  # 📘[手册:⑦⑯]
            tokens.append(SegmentToken(t=word, py=py))
        else:
            tokens.append(SegmentToken(t=word, py=None))
    return tokens


def define_word(word: str, context: str) -> WordDef:
    """给一个词补「在这句话里的意思」（一次 structured 调用）。拼音走 pypinyin 零 LLM。

    meaning_ja 走 detect 档小模型（complete_structured 内部走 settings.detect_model）：
    prompt 给「词 + 整句 context」要语境义，schema（WordDef）含假名 validator——校验不过
    instructor 会让模型重做。拼音在这里本地算好、word 原样回填，一起拼进 WordDef 返回。
    """
    from app.services import vocab  # 局部导入避免与 vocab 潜在的循环依赖，且只在查义时才用

    py = vocab.word_pinyin(word)  # 词级带调拼音，零 LLM
    # 把「词 + 整句」拼成模型能读的输入（对应 WORD_DEFINE_PROMPT 的输入格式）。
    user_content = f"词：{word}\n文：{context}"
    messages = [{"role": "user", "content": user_content}]
    # LLM 只产 meaning_ja（用 WordDef 当 response_model，但 word/pinyin 会被模型乱填——
    # 所以拿到后用本地算的 pinyin 和传入的 word 覆盖，只信任模型的 meaning_ja）。
    result = complete_structured(messages, WORD_DEFINE_PROMPT, WordDef)
    return WordDef(word=word, pinyin=py, meaning_ja=result.meaning_ja)


def translate_sentence(text: str) -> str:
    """把一句中文翻成日语整句（一次 structured 调用，detect 档）。

    schema TranslateResponse 的 translation 含假名 validator——空/非日语会触发 instructor 重做。
    只返回译文字符串，路由再包成 TranslateResponse 返回（形状一致）。
    """
    messages = [{"role": "user", "content": text}]
    result = complete_structured(messages, SENTENCE_TRANSLATE_PROMPT, TranslateResponse)
    return result.translation
