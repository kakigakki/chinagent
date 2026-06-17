"""路由：列出内置脚本 GET /scripts。前端用它渲染「场景选择」界面。"""

from fastapi import APIRouter

from app.schemas.script import Script
from app.services.scripts import list_scripts

router = APIRouter()


# response_model 声明返回形状（Script 列表），FastAPI 据此序列化并写进 /docs。
@router.get("/scripts", response_model=list[Script])
def scripts():
    return list_scripts()
