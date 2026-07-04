"""对话侧 eval 第一桩（07-04）：HSK 档位合规的**确定性**检查。

背景：HSK 档位注入曾静默失效（一行「HSK n」被 few-shot 语感盖掉），靠用户切档对比才发现。
这类"悄悄坏掉"的行为需要回归网——本脚本用固定问题×档位取真实回复，跑纯代码检查：

  HSK 1~2（初级档，最容易被示例语感带跑）：
    - 句数 ≤ 3（约束说"最多两句"，放宽一句容忍度——别让 eval 比 prompt 更死板）
    - 平均句长 ≤ 14 字（约束说 ≤10，同样留缓冲：标点/语气词的边界数不清）
    - 零拉丁字母连串（City Pop / OST / lo-fi 一网打尽；单个字母如"A"不算）
    - 零片假名（カタカナ外来语）
  HSK 3~4（中级档）：
    - 总长 25~160 字（太短=被当初学者敷衍；太长=没在控制难度）
    - **小句**均长 ≤ 15 字（按逗号/顿号再切分——中文靠逗号串短小句，按句号算会把
      「喜欢呀，我每天都喝，哈哈」冤枉成 30 字长句；中级学习者的负担在小句复杂度）
  HSK 5~6（高级档）：
    - 总长 ≥ 40 字（刻意简化/敷衍的检测；上不封顶）
  全档位通用：**任何假名（平假名/片假名）= 违规**——07-04 产品决策：对话只有中文，
  一个日语词都不掺（日语解释是纠错卡的事；翻译功能将来另做）。

注意这只是"机检可查的合规底线"，不是对话质量评估——自然度/人设一致性要靠
LLM-judge（评估二期，规约在 M5 开工前建设）。

用法：cd backend && PYTHONPATH=. uv run python evals/run_level.py [--model gpt-5.4-mini]
成本：默认 6 问 × 4 档 = 24 次对话调用（mini 约 $0.06）。
"""

import argparse
import json
import re
from datetime import UTC, datetime
from pathlib import Path

from app.core.config import settings
from app.llm.client import stream_reply
from app.prompts import TUTOR_SYSTEM_PROMPT, build_level_section

# 固定问题集：日常高频、容易诱发外来语/长回复的话题（正是初级档最容易翻车的地方）。
QUESTIONS = [
    "你喜欢听什么歌？",
    "周末你一般做什么？",
    "你喜欢喝咖啡吗？",
    "东京和上海，你更喜欢哪个？",
    "最近有什么好看的电视剧吗？",
    "你早上几点起床？",
]

_LATIN_RUN = re.compile(r"[A-Za-z]{2,}")  # 两个以上连续拉丁字母 = 外来语/英文词
_KANA = re.compile(r"[぀-ヿ]")  # 平假名+片假名：对话里出现任何日语 = 违规（07-04 产品决策）
_SENT_SPLIT = re.compile(r"[。！？!?\n]+")  # 句子边界（换行也算：模型爱用换行分段）
_CLAUSE_SPLIT = re.compile(r"[。！？!?\n，、；：,]+")  # 小句边界（中级档用：逗号也切）


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENT_SPLIT.split(text) if s.strip()]


def _kana_problem(reply: str) -> list[str]:
    """全档位通用：对话只有中文，任何假名都算违规。"""
    return ["含日语假名（对话不掺日语）"] if _KANA.search(reply) else []


def check_beginner(reply: str) -> list[str]:
    """HSK1~2 档的合规检查，返回违规项列表（空 = 合规）。"""
    problems = _kana_problem(reply)
    sents = _sentences(reply)
    if len(sents) > 3:
        problems.append(f"句数 {len(sents)} > 3")
    if sents:
        avg = sum(len(s) for s in sents) / len(sents)
        if avg > 14:
            problems.append(f"平均句长 {avg:.0f} > 14 字")
    if m := _LATIN_RUN.search(reply):
        problems.append(f"含拉丁字母词「{m.group()}」")
    return problems


def check_intermediate(reply: str) -> list[str]:
    """HSK3~4 档：处在"不敷衍、不放飞"的中间带。上下限都比初/高级档宽。"""
    problems = _kana_problem(reply)
    if len(reply) < 25:
        problems.append(f"总长 {len(reply)} < 25 字（疑似被当成初学者敷衍）")
    if len(reply) > 160:
        problems.append(f"总长 {len(reply)} > 160 字（没在控制难度）")
    clauses = [c.strip() for c in _CLAUSE_SPLIT.split(reply) if c.strip()]
    if clauses:
        avg = sum(len(c) for c in clauses) / len(clauses)
        if avg > 15:
            problems.append(f"小句均长 {avg:.0f} > 15 字")
    return problems


def check_advanced(reply: str) -> list[str]:
    """HSK5~6 档：不许敷衍/过度简化；同样不掺日语。"""
    problems = _kana_problem(reply)
    if len(reply) < 40:
        problems.append(f"总长 {len(reply)} < 40 字（疑似刻意简化）")
    return problems


def main() -> None:
    parser = argparse.ArgumentParser(description="HSK 档位合规 eval（确定性检查）")
    parser.add_argument("--model", default=None, help="覆盖对话模型（默认按 settings）")
    args = parser.parse_args()
    if args.model:
        settings.chinagent_model = args.model
    print(f"model = {settings.model}\n")

    bands = [
        (1, check_beginner, "初级"),
        (3, check_intermediate, "中级"),
        (4, check_intermediate, "中级"),
        (6, check_advanced, "高级"),
    ]
    results, failed = [], 0
    for level, checker, label in bands:
        system = TUTOR_SYSTEM_PROMPT + build_level_section(level)
        print(f"== HSK{level}（{label}档）==")
        for q in QUESTIONS:
            reply = "".join(stream_reply([{"role": "user", "content": q}], system, "eval-level"))
            problems = checker(reply)
            status = "PASS" if not problems else "FAIL"
            failed += bool(problems)
            print(f"  {status}  {q}  {'; '.join(problems) if problems else ''}")
            if problems:
                print(f"        ↳ {reply[:80]}")
            results.append({"level": level, "q": q, "reply": reply, "problems": problems})

    total = len(results)
    print(f"\n合规率: {total - failed}/{total} = {(total - failed) / total:.0%}")
    out = (
        Path(__file__).parent
        / "results"
        / (f"level-{settings.model}-{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}.json")
    )
    out.write_text(
        json.dumps({"model": settings.model, "results": results}, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    print(f"结果已写入 {out.relative_to(Path.cwd())}")


if __name__ == "__main__":
    main()
