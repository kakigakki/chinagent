"""FastAPI 应用装配入口。

这一层只做「组装」：建 app、配 CORS、把各 routers/ 挂上去。具体路由逻辑分散在
app/routers/ 下（chat / scripts / errors / speech），业务在 app/services/，模型在 app/schemas/。
这种分层让每块职责单一、改动互不干扰——项目长大后尤其值。

启动：uvicorn app.main:app --reload
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.db import init_db
from app.llm import flush
from app.routers import assess, chat, errors, review, scripts, speech, translate, vocab


# lifespan：FastAPI 管理「启动 / 关闭」生命周期的现代写法（取代旧的 @app.on_event）。
# yield 前是启动逻辑（建数据库表）、yield 后是关闭逻辑（把 Langfuse 缓冲的 trace 发完）。📘[手册:㉕]
@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()  # 首次启动建表（M2.5）
    yield
    flush()


app = FastAPI(title="chinagent", lifespan=lifespan)

# 开发期放行所有来源（前端 5173、后端 8000 属跨域）。上线前收紧 allow_origins。
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"ok": True}


# 把各领域路由挂上去。include_router 会把该 router 里的所有路由注册进 app。
app.include_router(chat.router)
app.include_router(scripts.router)
app.include_router(errors.router)
app.include_router(speech.router)  # M3.5：/tts + /pinyin
app.include_router(vocab.router)  # M4.5：生词本 /vocab
app.include_router(translate.router)  # M4.6：翻译辅助 /segment /define /translate
app.include_router(assess.router)  # M5 Part C：自适应诊断问答 /assess/turn
app.include_router(review.router)  # M4.7 二期 B：翻卡复习 /review/summary /start /grade
