"""数据库表模型：脚本通关记录 ScriptCompletion（脚本目标清单——本任务新增）。

用户把一个脚本的全部目标做完 = 通关一次。通关是**持久**的：场景列表对已通关脚本显示
「已通关 ✓」徽章；仍可重玩，重玩再通关次数 +1。本表就一句话：**每用户每脚本，通关过几次**。

存储策略：一行 = 一个 (user_id, script_id) 组合，times_completed 累计。(user_id, script_id)
**逻辑唯一**——不加 DB 层唯一约束（本项目通关是低频、非并发的用户操作，无需承受并发 upsert），
由仓储层「先查再写」保证（见 services/completion_store.py）。

script_id 和内置脚本 id（"d1"）/ 自定义脚本 id（"custom-…"）**同命名空间**——通关记录不区分来源，
一个字符串 id 通吃（同 CustomScript 的命名空间设计）。

新表由 init_db 的 create_all 自动建（import 本模块即登记进 SQLModel.metadata），无需删库 / 迁移。

📘 本文件涉及的难语法：㉖ SQLModel 表模型（Field / 主键 / 索引 / 外键 / default_factory）
   —— 详见 PYTHON_NOTES.md
"""

from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


class ScriptCompletion(SQLModel, table=True):
    """一条「某用户把某脚本通关过 N 次」的记录。(user_id, script_id) 逻辑唯一。"""

    __tablename__ = "script_completions"  # type: ignore[assignment]  # SQLAlchemy 把它标成 declared_attr，实际接受 str

    id: int | None = Field(default=None, primary_key=True)  # 自增主键
    user_id: str = Field(index=True, foreign_key="users.id")  # 按用户查 → 建索引
    script_id: str = Field(index=True)  # 内置("d1") / 自定义("custom-…") 同命名空间
    times_completed: int = 0  # 通关累计次数（每次通关 +1）
    # 首次 / 最近一次通关时间。default_factory=lambda: now(UTC)——同 CustomScript.created_at 写法。
    first_completed_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    last_completed_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
