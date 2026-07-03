"""M3 收尾实测：错误记忆引擎的完整闭环（真实 LLM + 真实开发库）。

流程（模拟 router 的编排，直接调 services 层）：
  会话A：故意犯量词错「一个书」→ detect → 落库（初始 SRS=立即到期）
  会话B：全新历史开聊 → due_errors 命中 → 回灌注入 → 看小梅是否自然引向该点
  答对：用户正确说出「一本书」→ detect(带清单) → reviews=used_correctly → SRS 升级
  再犯：用户又说「一个书」→ detect → 复犯 → SRS 降级

用法：cd backend && PYTHONPATH=. uv run python ../.trellis/tasks/07-03-m3-error-memory-completion/research/loop_test.py
"""

from datetime import UTC, datetime
from pathlib import Path

from sqlmodel import Session

from app.db import engine, init_db
from app.llm.client import stream_reply
from app.prompts import TUTOR_SYSTEM_PROMPT, build_review_section
from app.services import error_store
from app.services.errors import detect_errors

USER = "m3-loop-demo3"
OUT = Path(__file__).parent / "loop-transcript.md"
lines: list[str] = ["# M3 闭环实测\n"]


def log(s: str) -> None:
    print(s)
    lines.append(s + "\n")


def show_row(session: Session, note: str) -> None:
    rows = error_store.list_errors(session, USER)
    for r in rows:
        log(
            f"  [库] {note}: 「{r.original}→{r.correction}」 count={r.occurrence_count} "
            f"state={r.mastery_state} interval={r.interval_days} next={r.next_review_at}"
        )


def detect_and_save(session: Session, msgs: list[dict], with_checklist: bool) -> None:
    """复刻 /detect 路由的编排：查 due → 识别（带/不带清单）→ 落库 → 答对回写。"""
    now = datetime.now(UTC)
    due = error_store.due_errors(session, USER, now) if with_checklist else []
    result = detect_errors(msgs, USER, checklist=due)
    for e in result.errors:
        log(f"  [识别] {e.type}: 「{e.original}」→「{e.correction}」")
    for r in result.reviews:
        log(f"  [判定] item={r.item} outcome={r.outcome}")
    error_store.save_errors(session, USER, result.errors)
    repeated = {error_store.dedup_key(e) for e in result.errors}
    correct_keys = [
        due[r.item - 1].dedup_key
        for r in result.reviews
        if r.outcome == "used_correctly" and 1 <= r.item <= len(due) and due[r.item - 1].dedup_key not in repeated
    ]
    if correct_keys:
        error_store.mark_reviewed(session, USER, correct_keys, now)


init_db()
with Session(engine) as session:
    # ── 会话A：故意犯量词错 ────────────────────────────────
    log("\n## 会话A：故意犯错")
    msg_a = "你好！我今天想给妈妈写一封手纸，告诉她我的生活。"
    log(f"👤 {msg_a}")
    detect_and_save(session, [{"role": "user", "content": msg_a}], with_checklist=False)
    show_row(session, "犯错后")

    # ── 会话B：全新历史，看回灌是否让小梅引向该点 ─────────────
    log("\n## 会话B：新会话（历史清零），观察小梅是否自然再考")
    due = error_store.due_errors(session, USER, datetime.now(UTC))
    section = build_review_section(due)
    log(f"  [注入的小节]\n{section}")
    system = TUTOR_SYSTEM_PROMPT + section
    history = [{"role": "user", "content": "小梅好！我们随便聊聊吧。"}]
    reply = "".join(stream_reply(history, system, USER))
    log(f"👤 {history[0]['content']}\n🧧 {reply}")

    # ── 答对：正确使用「一本书」────────────────────────────
    log("\n## 答对：正确说出量词")
    history += [{"role": "assistant", "content": reply},
                {"role": "user", "content": "我昨天给妈妈写了一封信，她很高兴。"}]
    log(f"👤 {history[-1]['content']}")
    detect_and_save(session, history, with_checklist=True)
    show_row(session, "答对后（期待 interval=1 / learning）")

    # ── 再犯：又说「一个书」───────────────────────────────
    log("\n## 再犯：又用错量词")
    msg_c = "下周我还要给朋友写一封手纸。"
    log(f"👤 {msg_c}")
    detect_and_save(session, [{"role": "user", "content": msg_c}], with_checklist=True)
    show_row(session, "再犯后（期待 count=2 / interval=0.5 / to_review）")

OUT.write_text("".join(lines), encoding="utf-8")
print(f"\n✅ transcript → {OUT}")
