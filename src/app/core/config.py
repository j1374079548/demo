"""全局配置：环境变量优先，开发期默认值即开即用。"""
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "智报 · 智能报告编辑平台"
    # 开发期 SQLite；切 MySQL 仅改此串（SQLAlchemy 2.0 两者兼容）
    database_url: str = "sqlite:///./smart_report.db"
    jwt_secret: str = "dev-secret-change-in-prod"
    jwt_expire_hours: int = 24
    redis_url: str = "redis://127.0.0.1:6379/0"
    # 静态前端目录（npm build 产物），不存在则 API-only
    frontend_dist: str = "../frontend/dist"
    data_expire_seconds: int = 60  # 数据缓存 TTL 下限（架构 60s 决策）

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
