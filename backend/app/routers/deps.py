"""路由共用的依赖（FastAPI Depends）。

放在单独文件，chat / errors 等路由都能 import，避免重复定义。
"""

from fastapi import Header


def get_user_id(x_user_id: str | None = Header(default=None)) -> str:
    """从请求头 X-User-Id 取用户标识（前端 localStorage 生成的 uuid）。

    没带头就回落 'dev'——本地用 curl / API 文档手测时不必每次带头也能跑。
    """
    return x_user_id or "dev"
