"""「薄弱点复现」小节的组装（M3-c，回灌给对话模型的那段 system prompt）。

这是「小梅记得你的错」的体验核心：把该用户到期该复习的错误点（error_store.due_errors
捞出来的）拼成一小节，追加在对话 system prompt 末尾，让小梅在闲聊/场景里
**不动声色地**制造机会让用户再用一次这些点——不能明说"我们来复习"（PRD FR7）。

单独一个文件（不塞进 tutor.py）：它依赖数据库模型 StoredError，而 tutor.py 是
"纯人格"文件，不该沾上数据库类型。
"""

from app.models.error import StoredError


def build_review_section(due: list[StoredError]) -> str:
    """把到期错误点拼成「薄弱点复现」小节；没有到期项返回空串（零注入、零额外 token）。

    调用方直接 `base + build_review_section(due)`——空串相加 = 原 prompt 逐字不变，
    到期项为空时行为和 M2.9 完全一致。每条压成一行（成本控制，PRD §10 A7）。
    """
    if not due:
        return ""

    # 每个错误点一行：他说错成什么 → 该说什么（类型、犯过几次），给小梅足够的出题素材。
    lines = "\n".join(
        f"- 他曾把「{row.correction}」说成「{row.original}」（{row.type}，犯过 {row.occurrence_count} 次）"
        for row in due
    )
    # 开头空行把小节和前文隔开；「内部任务」三个字反复强调——绝不能穿帮变成测验弹窗。
    return f"""

# 薄弱点复现（内部任务，绝不能向用户明说）
他之前犯过下面这些错，现在到了该"不动声色再考一次"的时机：
{lines}

**从你的下一句回复就开始铺垫**——把话题自然地引到会用上这些说法的方向，
问一个回答时多半要用到该说法的问题（比如考「信」就聊聊写信/收信的经历）。
看他这次能不能说对。不要提"复习""之前的错误"这类字眼，就当是普通聊天；
一次铺垫一个点就好，别把几个点硬挤进同一句。
"""
