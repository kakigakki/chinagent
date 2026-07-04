"""路由：场景脚本（内置 + 用户自定义，M5 Part B）。

- GET    /scripts             → 内置脚本 + 该用户自定义脚本合并列表（前端渲染「场景选择」）。
- POST   /scripts/generate    → 用一句话生成一个 Script 草稿（**不落库**，供前端预览 / 微调）。
- POST   /scripts             → 保存用户确认后的 Script → 返回带正式 id 的脚本。
- DELETE /scripts/{id}        → 删掉一个自定义脚本（带 user_id 校验；内置 / 别人的 → 404）。

user_id 从请求头 X-User-Id 取（同 chat / errors / vocab 路由），没带就归 'dev'。
生成脚本的 LLM 调用可能失败（超时 / 抽风）——单独隔离成 502（同 /vocab 补词的兜底），
不让 LLM 抽风把请求打成 500 堆栈。
"""

import logging

from fastapi import APIRouter, Depends, HTTPException
from fastapi import status as http_status
from sqlmodel import Session

from app.db import get_session
from app.routers.deps import get_user_id
from app.schemas.script import GenerateScriptRequest, Script
from app.services import custom_scripts
from app.services.scripts import list_scripts

logger = logging.getLogger(__name__)

router = APIRouter()


# response_model 声明返回形状（Script 列表），FastAPI 据此序列化并写进 /docs。
@router.get("/scripts", response_model=list[Script])
def scripts(
    session: Session = Depends(get_session),
    user_id: str = Depends(get_user_id),
):
    """内置脚本 + 该用户自定义脚本，合并返回（内置在前，自定义随后）。"""
    return list_scripts() + custom_scripts.list_custom(session, user_id)


@router.post("/scripts/generate", response_model=Script)
def generate_script(
    req: GenerateScriptRequest,
    user_id: str = Depends(get_user_id),
):
    """用一句自然语言场景生成一个 Script 草稿。**只返回草稿、不落库**——用户在前端确认 / 微调后
    再走 POST /scripts 保存。LLM 抽风 / 超时 → 502（明确报错，不是 500 堆栈）。
    """
    try:
        return custom_scripts.generate(req.description, req.hsk_level)
    except Exception:
        logger.exception("generating custom script failed (desc=%s)", req.description)
        raise HTTPException(
            status_code=http_status.HTTP_502_BAD_GATEWAY,
            detail="シナリオの生成に失敗しました。しばらくしてからもう一度お試しください。",
        ) from None


@router.post("/scripts", response_model=Script)
def save_script(
    script: Script,
    session: Session = Depends(get_session),
    user_id: str = Depends(get_user_id),
):
    """保存用户确认后的脚本（body 是完整 Script）→ 落库 → 返回带正式 custom-<uuid> id 的脚本。"""
    return custom_scripts.save(session, user_id, script)


@router.delete("/scripts/{script_id}", status_code=http_status.HTTP_204_NO_CONTENT)
def delete_script(
    script_id: str,
    session: Session = Depends(get_session),
    user_id: str = Depends(get_user_id),
):
    """删掉一个自定义脚本。带 user_id 校验：删内置 / 别人的 → 当"不存在" → 404。删成功返回 204。"""
    ok = custom_scripts.delete_custom(session, user_id, script_id)
    if not ok:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="not found")
    # 204：FastAPI 对该状态码不返回 body。
