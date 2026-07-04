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
from app.schemas.script import (
    CompleteResult,
    CompletionsResult,
    GenerateScriptRequest,
    GoalProgressRequest,
    GoalProgressResult,
    Script,
)
from app.services import completion_store, custom_scripts
from app.services.goal_judge import judge_goals
from app.services.scripts import get_script_for, list_scripts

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


# ── 脚本目标清单 / 通关（本任务新增，和 detect / beat 完全并行）──────────────
# 注意：这个**静态**路径 /scripts/completions 要定义在 /scripts/{script_id}（动态）之前，
# 免得被当成 script_id="completions"。此处它是 GET，而 {script_id} 只有 DELETE，本无冲突，
# 但放前面更稳妥、也更易读。
@router.get("/scripts/completions", response_model=CompletionsResult)
def scripts_completions(
    session: Session = Depends(get_session),
    user_id: str = Depends(get_user_id),
):
    """该用户所有已通关脚本的 {script_id: 通关次数}，给场景列表打「已通关 ✓」徽章用。"""
    return CompletionsResult(completions=completion_store.list_completions(session, user_id))


@router.post("/scripts/{script_id}/progress", response_model=GoalProgressResult)
def scripts_progress(
    script_id: str,
    req: GoalProgressRequest,
    session: Session = Depends(get_session),
    user_id: str = Depends(get_user_id),
):
    """目标判官：根据当前对话，判定该脚本各目标是否被用户达成，返回对齐 goals 顺序的 bool[]。

    判定是**锦上添花，绝不打断对话**：
    - 拿不到脚本（内置 / 自定义都没命中）→ 返回 goals_met=[]（清单不显示，不炸）。
    - 判官 LLM 抽风 / 超时 → **不 500**：catch 后返回全 False（长度对齐脚本 goals），记 warning 不 raise。
    """
    script = get_script_for(session, user_id, script_id)
    if script is None:
        return GoalProgressResult(goals_met=[])
    try:
        return GoalProgressResult(goals_met=judge_goals(req.messages, script.goals))
    except Exception:
        # 判官挂了也不能打断对话：全 False（清单原地不动），只记日志、不抛。
        logger.warning("goal judge failed (script_id=%s), degrading to all-false", script_id)
        return GoalProgressResult(goals_met=[False] * len(script.goals))


@router.post("/scripts/{script_id}/complete", response_model=CompleteResult)
def scripts_complete(
    script_id: str,
    session: Session = Depends(get_session),
    user_id: str = Depends(get_user_id),
):
    """记一次通关（全部目标达成时前端调）→ 返回该脚本的累计通关次数（含本次）。"""
    times = completion_store.record_completion(session, user_id, script_id)
    return CompleteResult(script_id=script_id, times_completed=times)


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
