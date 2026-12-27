"""安全：JWT 签发/校验 + PBKDF2 密码哈希（标准库，零额外依赖）。"""
import hashlib
import os
import time

import jwt

from app.core.config import settings


def hash_password(plain: str) -> str:
    salt = os.urandom(16).hex()
    digest = hashlib.pbkdf2_hmac("sha256", plain.encode(), salt.encode(), 120_000).hex()
    return f"pbkdf2${salt}${digest}"


def verify_password(plain: str, stored: str) -> bool:
    try:
        _, salt, digest = stored.split("$")
    except ValueError:
        return False
    return hashlib.pbkdf2_hmac("sha256", plain.encode(), salt.encode(), 120_000).hex() == digest


def create_token(user_id: int, tenant_id: int) -> str:
    payload = {"sub": str(user_id), "tenant": tenant_id,
               "exp": int(time.time()) + settings.jwt_expire_hours * 3600}
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None
