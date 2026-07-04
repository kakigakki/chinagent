"""自定义脚本业务层（M5 Part B）：生成（LLM）+ 落库 / 列表 / 删除（仓储）。

三段职责放一个文件，因为它们围绕同一个概念「用户自建脚本」：
- generate：把用户的自然语言场景喂给 LLM（structured output），造出一个完整 Script **草稿**
  （不落库——用户要先在前端确认 / 微调）。为保证造场景的质量，这次结构化调用**破例走对话档模型**
  （settings.model），不用便宜的识别档。
- save / list_custom / delete_custom：仓储层（对应 vocab_store 的角色），整块 JSON 存取。

内置脚本（services/scripts.py，写死不入库）+ 自定义脚本（本表）合起来才是「用户能选的全部脚本」。
解析一个 script_id 时先查内置、再查该用户自定义——这段「合并解析」放在 scripts.py 的
get_script_for()，因为 chat / detect 只依赖 scripts.py、不该反过来 import 本模块（避免耦合方向乱）。

📘 本文件涉及的难语法：⑦ 列表推导式 / ⑪ Pydantic模型 model_dump_json / ㉗ SQLModel 增删查
   —— 详见 PYTHON_NOTES.md
"""

import uuid

from sqlmodel import Session, col, select

from app.core.config import settings
from app.llm import complete_structured
from app.models.custom_script import CustomScript
from app.prompts import build_custom_script_prompt
from app.schemas.script import Script
from app.services import error_store


def generate(description: str, hsk_level: int) -> Script:
    """把用户的自然语言场景描述脚手架成一个完整 Script **草稿**（不落库）。

    走 structured output（response_model=Script）：模型直接产出 Script 的所有字段，
    instructor 负责 schema 生成 / 解析 / 校验 / 失败重试。**破例传 model=settings.model**——
    造出粒度对齐内置脚本的完整场景是有创造性的活，识别档小模型容易糊（见 client.py 里 model 参数说明）。

    出错不吞：LLM 抽风 / 超时会抛异常，交给路由转成 502（同 /vocab 补词的兜底口径），
    别在这里 return None 让上层猜是"没生成"还是"出错了"。
    id 先给占位 "draft"、level_range 给 f"HSK {hsk_level}"——真正的 id 到 save 时才赋。
    """
    prompt = build_custom_script_prompt(description, hsk_level)
    messages = [{"role": "user", "content": description}]
    # model=settings.model：这一处结构化调用走对话档（质量优先），其余结构化任务仍走识别档。
    script = complete_structured(messages, prompt, Script, model=settings.model)
    # 规整模型可能填歪的元字段（category/id/level_range/hsk_level），确保草稿形状统一。
    script.id = "draft"  # 占位；确认保存时才赋 custom-<uuid>
    script.category = "custom"
    script.hsk_level = hsk_level
    script.level_range = f"HSK {hsk_level}"
    return script


def save(session: Session, user_id: str, script: Script) -> Script:
    """把用户确认后的脚本存进 custom_scripts，返回带**正式 id** 的 Script。

    落库前统一规整：赋 id=custom-<uuid4hex>、category="custom"、level_range 跟随 hsk_level。
    payload 存 Script 的完整 JSON（含刚赋的正式 id），列表 / 解析时反序列化即原样还原。
    """
    ensure_user(session, user_id)  # 自定义脚本可能先于任何错误产生，得保证用户行存在（外键）
    # uuid4().hex：32 位十六进制无横线；前缀 custom- 标明来源、也和内置脚本 id 命名空间区隔。
    script.id = f"custom-{uuid.uuid4().hex}"
    script.category = "custom"
    script.level_range = f"HSK {script.hsk_level}"

    row = CustomScript(
        id=script.id,
        user_id=user_id,
        hsk_level=script.hsk_level,
        title=script.title,
        payload=script.model_dump_json(),  # 整块存：完整 Script 的 JSON 📘[手册:⑪]
    )
    session.add(row)
    session.commit()
    return script


def list_custom(session: Session, user_id: str) -> list[Script]:
    """列出该用户的所有自定义脚本（最近建的在前），反序列化成 Script 列表。

    Script.model_validate_json(payload) 把整块 JSON 还原回 Script 对象（含 beats 等嵌套）。📘[手册:⑪]
    """
    stmt = (
        select(CustomScript)
        .where(CustomScript.user_id == user_id)
        .order_by(col(CustomScript.created_at).desc())
    )
    rows = session.exec(stmt).all()
    return [Script.model_validate_json(r.payload) for r in rows]  # 📘[手册:⑦]


def get_custom(session: Session, user_id: str, script_id: str) -> Script | None:
    """按 id 取该用户的一个自定义脚本；找不到 / 越权（不是自己的）→ None。

    /chat 与 /detect 解析 script_id 时用（先查内置、再走这里），所以要带 user_id 校验：
    别人的自定义脚本查不出来。
    """
    row = session.exec(
        select(CustomScript).where(
            CustomScript.id == script_id,
            CustomScript.user_id == user_id,  # 越权防线：不是你的脚本就当不存在
        )
    ).first()
    if row is None:
        return None
    return Script.model_validate_json(row.payload)


def delete_custom(session: Session, user_id: str, script_id: str) -> bool:
    """删掉某个自定义脚本，返回是否真的删到（找不到 / 越权 / 内置脚本 id → False）。

    **带 user_id 校验**（同 vocab_store.delete_vocab）：只按 id 删会让 A 删掉 B 的脚本。
    内置脚本不在本表里，它的 id（如 "d1"）在这里根本查不到 → 自然返回 False（不可删）。
    """
    row = session.exec(
        select(CustomScript).where(
            CustomScript.id == script_id,
            CustomScript.user_id == user_id,  # 越权防线：不是你的脚本就当不存在
        )
    ).first()
    if row is None:
        return False
    session.delete(row)
    session.commit()
    return True


def ensure_user(session: Session, user_id: str) -> None:
    """保证用户行存在（CustomScript.user_id 有外键指向 users.id）。

    借 error_store 已有的实现——同一个 User 表、同一套"没有就建一条"，不重复造。
    """
    error_store.ensure_user(session, user_id)
