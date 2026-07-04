"""数据库表模型：用户自定义脚本 CustomScript（M5 Part B）。

自定义脚本 = 用户用一句自然语言描述场景 → LLM structured output 造出一个完整 Script →
用户确认后存进来。内置脚本写死在 services/scripts.py（不入库），本表只装**用户自建**的。

存储策略是「整块 JSON」而不是把 Script 的每个字段拆成列：
- Script 是嵌套结构（beats 是 list[Beat]），拆列要么开子表、要么上一堆 JSON 列，麻烦；
- 自定义脚本除了「按 user_id 列出、按 hsk_level 分组、快速显示标题」外，没有别的按字段查询的需求。
- 所以把完整 Script 序列化成 payload(JSON 字符串)整存整取；user_id / hsk_level / title
  单独拉成列，只为「列表 / 分组 / 展示」这几个高频访问不必每次反序列化整块。

这和生词本 VocabItem「一词一行、字段全展开」不同——生词要按 word 去重、按 SRS 字段查到期，
每个字段都要能被数据库直接过滤；自定义脚本没有这种逐字段查询需求，整块存更省事。

📘 本文件涉及的难语法：㉖ SQLModel 表模型（Field / 主键 / 索引 / 外键）—— 详见 PYTHON_NOTES.md
"""

from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


class CustomScript(SQLModel, table=True):
    """一条用户自定义脚本记录。

    id 用字符串主键（保存时赋 `custom-<uuid4hex>`）而非自增整数——因为它要和内置脚本的
    字符串 id（如 "d1"）**同处一个命名空间**：前端 ScriptPicker 里内置和自定义混在一张列表，
    /chat 与 /detect 拿一个 script_id 解析脚本时先查内置、再查自定义（见 services），
    统一成字符串 id 最省心，`custom-` 前缀也让「这是不是自定义脚本」一眼可辨。
    """

    __tablename__ = "custom_scripts"  # type: ignore[assignment]  # SQLAlchemy 把它标成 declared_attr，实际接受 str

    id: str = Field(primary_key=True)  # 保存时赋 custom-<uuid4hex>（不是自增）
    user_id: str = Field(index=True, foreign_key="users.id")  # 按用户查 → 建索引
    hsk_level: int  # HSK 等级 1~6（前端「按等级分组」用；与内置脚本同一维度）
    title: str  # 脚本标题——列表快速展示用，免去每行都反序列化 payload
    # payload：完整 Script 的 model_dump_json()。整存整取，反序列化才还原成 Script 对象。
    payload: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
