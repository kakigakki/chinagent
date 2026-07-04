"""数据库表模型的出口。

import 本包即触发所有表模型定义（登记进 SQLModel.metadata，供 init_db 建表）。
"""

from app.models.custom_script import CustomScript
from app.models.error import StoredError, User
from app.models.script_completion import ScriptCompletion
from app.models.vocab import VocabItem

__all__ = ["CustomScript", "ScriptCompletion", "StoredError", "User", "VocabItem"]
