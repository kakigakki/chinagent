"""路由：流式对话 POST /chat/stream。

APIRouter 是 FastAPI 把路由按模块拆分的方式：每个文件建一个 router，最后在 main.py 用
app.include_router(...) 挂上去。这样 main.py 只负责"装配"，路由按领域各自独立。

📘 本文件涉及的难语法：① 导入 / ④ 生成器yield / ⑥ 装饰器 / ⑦ 列表推导式 / ③ f-string
   / ⑬ try-except —— 详见 PYTHON_NOTES.md
"""

import json
import logging
from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlmodel import Session

from app.db import get_session
from app.llm import stream_reply
from app.prompts import (
    TUTOR_SYSTEM_PROMPT,
    build_level_section,
    build_review_section,
    build_vocab_section,
)
from app.routers.deps import get_user_id
from app.schemas.chat import ChatRequest
from app.services import error_store, vocab_store
from app.services.scripts import build_script_system_prompt, get_script_for

# 本模块专用的 logger（名字 = 模块路径），错误会打进 uvicorn 的日志里。
logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/chat/stream")
def chat_stream(
    req: ChatRequest,
    session: Session = Depends(get_session),
    user_id: str = Depends(get_user_id),
):
    msgs = [{"role": m.role, "content": m.content} for m in req.messages]  # 📘[手册:⑦]

    # 底座提示词：带了 script_id 且能查到脚本 → 「场景版」；否则默认导师人格（自由聊天）。
    # M3-c 起改为路由层**显式**组装（不再传 None 让 llm 层兜底）——因为下面还要往上拼东西。
    # M3.1：把前端持有的 beat 指针透传给脚本引擎——prompt 只注入当前+下一节点；
    # 前端没发 beat_index（None）时引擎走 M1 老渲染，行为不变。
    base = TUTOR_SYSTEM_PROMPT
    is_free_chat = True  # M4.5：自由聊天 = 没进任何场景脚本
    if req.script_id:
        # M5：先查内置、再查该用户自定义——两类脚本在前端是一张列表，都要能解析。
        script = get_script_for(session, user_id, req.script_id)
        if script:
            base = build_script_system_prompt(script, req.beat_index)
            is_free_chat = False  # 场景模式：beat/纠错已占满注入预算，不再塞生词

    # M3.1：用户自报的 HSK 档位。07-04 补强：只给"HSK n"一个数字实测无效（模型
    # 模仿 few-shot 的中级语感），现在注入的是分档的**具体行为约束**（prompts/level.py）。
    base += build_level_section(req.hsk_level)

    # M3-c 检索回灌：捞该用户「到期该复习」的错误点（最多 3 条），拼一段「薄弱点复现」
    # 小节让小梅不动声色地再考一次——这就是"小梅记得你的错"的核心体验。
    # 没有到期项时小节是空串，system 和以前逐字一致（零注入、零额外 token）。
    # M4.7 一期：注入用 respect_cooldown=True——一个点在冷却期（SURFACE_COOLDOWN_HOURS）内
    # 只会被"考"一次，不再每 session/每条消息都冒同一个点（解"反复轰炸"痛点）。
    now = datetime.now(UTC)
    due = error_store.due_errors(session, user_id, now, respect_cooldown=True)
    # 注入前先把这批点标记为"刚浮现"（一次同步 DB 写，很快）：置 last_surfaced_at=now、
    # surfaced_count+1，顺带 R4（考够 K 次仍没自然用对的点温和推进）。detect 判定不记录浮现
    # （见 errors.py），避免和这里的并行请求双计。
    error_store.record_surfaced(session, user_id, [e.dedup_key for e in due], now)
    system = base + build_review_section(due)

    # M4.5 生词回灌：**仅自由聊天**追加「生词复现」小节，让小梅自然地把到期生词用进对话。
    # 场景模式不注入——beat 判定 + 薄弱点复现已占满小模型的注意力，再塞生词会过载、串味。
    # 没到期生词时 build_vocab_section 返回空串（零注入，system 逐字不变）。
    # 注意：本期只做"回灌 + 展示"，生词的 SRS 前进只在手动 mark_reviewed 时动——
    # 自然复现的"用对了吗"判定不并入 detect（避免把 evals 黄金集校准过的识别任务搞成四合一，
    # 有回归风险），留到 M5 有独立轻量判定时再接。
    if is_free_chat:
        # 同错误侧：注入用 respect_cooldown=True + 记录浮现，防每 session 都塞同一个词。
        vocab_due = vocab_store.due_vocab(session, user_id, now, respect_cooldown=True)
        vocab_store.record_surfaced(session, user_id, [v.word for v in vocab_due], now)
        system += build_vocab_section(vocab_due)

    def event_generator():  # 生成器：逐条产出 SSE 文本行 📘[手册:④]
        # 整个 for 循环（含第一次迭代前的 LLM 建连）都包进 try：SSE 一旦开始发送，
        # HTTP 状态码已经是 200，中途出错没法再改成 500——唯一的通知手段就是往流里
        # 发一条「错误事件」。以前没有这层，异常会让流静默断掉，前端只看到半截回复。📘[手册:⑬]
        try:
            for text in stream_reply(msgs, system, user_id):
                # SSE 格式：每条「data: <内容>」+ 空行；ensure_ascii=False 保留中文。📘[手册:③]
                yield f"data: {json.dumps({'text': text}, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"  # 结束标记：只有完整走完才发，前端以它判断「正常结束」
        except Exception as exc:
            # 完整堆栈进服务端日志（排查用）；发给前端的只有简短分类信息，不泄露内部细节。
            logger.exception("chat stream failed")
            detail = f"{type(exc).__name__}: {exc}"
            yield f"data: {json.dumps({'error': detail}, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")
