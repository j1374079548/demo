"""认证依赖：JWT 解析 → 当前用户上下文（含租户与组织可见范围）。"""
from fastapi import Depends, Header

from app.core.db import get_db, SessionLocal
from app.core.exceptions import err
from app.core.security import decode_token
from app.modules.system.models import User


def get_current_user(authorization: str = Header(default=""), db=Depends(get_db)) -> User:
    if not authorization.startswith("Bearer "):
        raise err("AUTH_REQUIRED", "未登录", 401)
    payload = decode_token(authorization[7:])
    if not payload:
        raise err("AUTH_INVALID", "登录已过期", 401)
    user = db.get(User, int(payload["sub"]))
    if not user:
        raise err("AUTH_INVALID", "用户不存在", 401)
    return user
