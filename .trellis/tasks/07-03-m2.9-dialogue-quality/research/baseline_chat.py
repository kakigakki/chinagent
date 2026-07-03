"""M2.9 基线/对比脚本：用固定的一组用户发言跑 自由聊5轮 + 便利店场景5轮。

用法（必须在 backend/ 目录下跑，.env 由应用自己加载）：
    uv run python ../.trellis/tasks/07-03-m2.9-dialogue-quality/research/baseline_chat.py baseline
    uv run python ../.trellis/tasks/07-03-m2.9-dialogue-quality/research/baseline_chat.py after

输出：终端打印全程对话 + 写入 research/transcript-<label>.md（改前/改后对比用）。
"""

import sys
from pathlib import Path

from app.core.config import settings
from app.llm.client import stream_reply
from app.services.scripts import build_script_system_prompt, get_script

LABEL = sys.argv[1] if len(sys.argv) > 1 else "baseline"
OUT = Path(__file__).parent / f"transcript-{LABEL}.md"
USER_ID = f"m29-{LABEL}"

# 固定的用户发言（带典型日本学习者错误：语序迁移、假朋友、很~的、中日混写）
FREE_TURNS = [
    "你好！我叫佐藤，我学中文一年了。请多关照。",
    "昨天我朋友和图书馆去了，一起勉强中文。",
    "最近工作很忙，每天加班，我很累的。",
    "周末我想看电影休息。你有推荐吗？",
    "谢谢！下个月我去上海出张，有点紧张。",
]
SEED = "（请开始这个场景，按你的角色主动开场。）"
SCRIPT_TURNS = [
    SEED,
    "你好，我要这个便当，还有这个茶。",
    "嗯…要温めますか？啊不对…请热一下这个便当。",
    "袋子不要，我有袋子。多少钱？",
    "好的，用手机支付。谢谢你！",
]


def run(title: str, turns: list[str], system: str | None, lines: list[str]) -> None:
    lines.append(f"\n## {title}\n")
    history: list[dict] = []
    for turn in turns:
        history.append({"role": "user", "content": turn})
        reply = "".join(stream_reply(history, system, USER_ID))
        history.append({"role": "assistant", "content": reply})
        lines.append(f"**用户**：{turn}\n\n**小梅**：{reply}\n")
        print(f"\n👤 {turn}\n🧧 {reply}")


def main() -> None:
    lines = [
        f"# transcript-{LABEL}",
        f"\nprovider={settings.provider} model={settings.model} detect_model={settings.detect_model}\n",
    ]
    print(f"[{LABEL}] provider={settings.provider} model={settings.model}")

    run("自由聊天（5轮）", FREE_TURNS, None, lines)

    script = get_script("d1")
    assert script is not None
    run("场景 d1 便利店（5轮）", SCRIPT_TURNS, build_script_system_prompt(script), lines)

    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n✅ 已写入 {OUT}")


if __name__ == "__main__":
    main()
