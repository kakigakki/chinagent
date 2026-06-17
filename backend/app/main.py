"""FastAPI 应用装配入口。

这一层只做「组装」：建 app、配 CORS、把各 routers/ 挂上去。具体路由逻辑分散在
app/routers/ 下（chat / scripts / errors），业务在 app/services/，模型在 app/schemas/。
这种分层让每块职责单一、改动互不干扰——项目长大后尤其值。

启动：uvicorn app.main:app --reload
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import chat, errors, scripts

app = FastAPI(title="chinagent")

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
