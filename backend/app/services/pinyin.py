"""拼音标注服务（M3.5）：中文文本 → 逐字对齐的 [{t: 字, p: 拼音}] 列表。

纯函数、零 LLM、零网络——pypinyin 用内置词库做「整句分析」，多音字按词处理
（「银行」→ háng、「一行诗」→ xíng），比逐字查准得多。所以入口必须**整句**喂给
pypinyin，拿到结果后再自己做逐字对齐。

pypinyin 的返回形状（uv run python 实测，别凭想象）：
    pinyin("你好，世界ａ", style=Style.TONE)
    → [['nǐ'], ['hǎo'], ['，'], ['shì'], ['jiè'], ['ａ']]
    pinyin("こんにちは、小梅！", style=Style.TONE)
    → [['こんにちは、'], ['xiǎo'], ['méi'], ['！']]
关键观察：**汉字每字一项（值=拼音）；连续的非汉字会被合并成一项（值=原文片段原样返回）**。
所以「返回项数 ≠ 字符数」，不能按下标一一对应，得自己走指针对齐（见 _annotate_aligned）。

📘 本文件涉及的难语法：② 类型注解 / ⑦ 列表推导式 —— 详见 PYTHON_NOTES.md
"""

from pypinyin import Style, lazy_pinyin, pinyin

from app.schemas.speech import PinyinToken


def annotate(text: str) -> list[PinyinToken]:
    """把文本标注成逐字对齐的 token 列表（非汉字 p=None 的保守策略）。

    先走「整句分析 + 指针对齐」（多音字准）；万一对齐失败（pypinyin 对某些边缘
    字符的切分方式超出我们的假设），逐字降级兜底——宁可拼音略糙，不能崩。
    """
    if not text:
        return []
    try:
        return _annotate_aligned(text)
    except _AlignmentError:
        return _annotate_char_by_char(text)


class _AlignmentError(Exception):
    """整句对齐失败的内部信号（触发逐字降级），不外泄。"""


def _annotate_aligned(text: str) -> list[PinyinToken]:
    """整句喂 pypinyin，然后拿一个指针在原文上走、逐项归位。

    对每一项的判断依据是**结构对比**而不是「汉字正则」：
    - 项的值 == 原文当前位置的同长度切片 → 这是被原样返回的「非汉字片段」，
      拆成单字、p=None（假名/标点/emoji/换行、以及 pypinyin 不认识的生僻字都走这条）。
    - 否则 → 这是**一个**汉字的拼音（拼音是拉丁字母+声调符号，不可能等于原文的
      汉字切片），取原文当前 1 个字符配上它。
    这样连 CJK 扩展区的字（如「㐀」，不在常用汉字正则范围却有读音）也能对齐。
    """
    tokens: list[PinyinToken] = []
    pos = 0  # 指向原文中「下一个待归位的字符」
    # style=Style.TONE：拼音带声调符号（nǐ 而不是 ni3）；每项是 [候选读音列表]，
    # 不开 heteronym 时列表只有 1 个元素，取 [0]。
    for item in pinyin(text, style=Style.TONE):
        value = item[0]
        if text[pos : pos + len(value)] == value:
            # 非汉字片段原样返回 → 逐字拆开，p=None（保守：不确定读音的一律不注音）。
            tokens.extend(PinyinToken(t=ch, p=None) for ch in value)
            pos += len(value)
        else:
            # 单个汉字的拼音 → 和原文当前字符配对。
            tokens.append(PinyinToken(t=text[pos], p=value))
            pos += 1
    if pos != len(text):
        # 指针没有正好走完原文 = 我们对 pypinyin 返回形状的假设被打破了 → 降级。
        raise _AlignmentError
    return tokens


def _annotate_char_by_char(text: str) -> list[PinyinToken]:
    """兜底：一次一个字符查 lazy_pinyin（丢失词库上下文，多音字可能不准，但绝不失对齐）。

    errors="ignore"：非汉字直接返回空列表 → 判断为 p=None。
    """
    tokens: list[PinyinToken] = []
    for ch in text:
        readings = lazy_pinyin(ch, style=Style.TONE, errors="ignore")
        tokens.append(PinyinToken(t=ch, p=readings[0] if readings else None))
    return tokens
