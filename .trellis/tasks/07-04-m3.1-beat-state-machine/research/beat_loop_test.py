"""M3.1 实测：便利店 d1 场景 5 轮，模拟前端 beat 指针的完整生命周期（真实 LLM）。

每轮复刻前端行为：chat 用当前指针拼 prompt → detect 顺带判定 beat_completed → 完成则指针+1。
同时对比新旧两种 system prompt 的体积（beat 模式 vs 旧全脚本模式）。

用法：cd backend && PYTHONPATH=. uv run python ../.trellis/tasks/07-04-m3.1-beat-state-machine/research/beat_loop_test.py
"""

from pathlib import Path

from app.llm.client import stream_reply
from app.services.errors import detect_errors
from app.services.scripts import build_script_system_prompt, get_script

USER = "m31-beat-demo"
OUT = Path(__file__).parent / "beat-transcript.md"
lines: list[str] = ["# M3.1 beat 指针实测（便利店 d1）\n"]


def log(s: str) -> None:
    print(s)
    lines.append(s + "\n")


script = get_script("d1")
assert script is not None
n_beats = len(script.beats)

# 新旧 prompt 体积对比（不依赖对话，纯本地渲染）
legacy_len = len(build_script_system_prompt(script))
log("## Prompt 体积对比（字符数，token 约为其 0.6~1 倍）\n")
log(f"- 旧（全脚本笔记，beat_index=None）：{legacy_len}")
for i in range(n_beats + 1):
    log(f"- 新（beat_index={i}{'，收尾' if i >= n_beats else ''}）：{len(build_script_system_prompt(script, i))}")

# 5 轮对话：脚本化的用户发言，按 d1 的节点设计（招呼→问价→下单→结账→收尾寒暄）
TURNS = [
    "你好！",
    "请问这瓶乌龙茶多少钱？",
    "那我要这瓶乌龙茶，还有两个饭团。",
    "好的，我用手机扫码付。",
    "谢谢你，再见！",
]

log("\n## 对话过程（每轮：chat 用当前指针 → detect 判定 → 指针推进）\n")
beat = 0
history: list[dict] = [{"role": "user", "content": "（请开始这个场景，按你的角色主动开场。）"}]
reply = "".join(stream_reply(history, build_script_system_prompt(script, beat), USER))
history.append({"role": "assistant", "content": reply})
log(f"[开场 beat={beat}] 🧧 {reply}")

for turn in TURNS:
    history.append({"role": "user", "content": turn})
    # 复刻前端：chat 与 detect 都用当前指针；回复完成后按判定推进
    system = build_script_system_prompt(script, beat)
    reply = "".join(stream_reply(history, system, USER))
    history.append({"role": "assistant", "content": reply})
    cur = script.beats[beat] if beat < n_beats else None
    result = detect_errors(history, USER, beat=cur)
    done = result.beat_completed
    log(f"[beat={beat}{'(收尾)' if beat >= n_beats else ''}] 👤 {turn}")
    log(f"  🧧 {reply}")
    log(f"  ⚙️ beat_completed={done} → 指针 {beat} → {beat + 1 if done else beat}")
    if done:
        beat += 1

log(f"\n最终指针：{beat}（共 {n_beats} 个节点，≥{n_beats} 即进入收尾模式）")
OUT.write_text("".join(lines), encoding="utf-8")
print(f"\n✅ transcript → {OUT}")
