"""统一异常体系与错误码。"""
from fastapi import HTTPException


class AppError(HTTPException):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(status_code=status, detail={"code": code, "message": message})


def err(code: str, message: str, status: int = 400) -> AppError:
    return AppError(code, message, status)
