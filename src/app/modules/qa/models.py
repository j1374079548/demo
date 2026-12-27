"""qa / asset / screen 域模型（架构 5）。"""
from sqlalchemy import JSON, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class QaComponent(Base):
    __tablename__ = "qa_component"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, default=1, index=True)
    name: Mapped[str] = mapped_column(String(128))
    type: Mapped[str] = mapped_column(String(32))  # metric/bar/line/pie/table...
    dataset_id: Mapped[int] = mapped_column(Integer, index=True)
    config: Mapped[dict] = mapped_column(JSON, default=dict)  # 字段映射+聚合+筛选（AI schema 冻结对象）
    option: Mapped[dict] = mapped_column(JSON, default=dict)  # ECharts option 模板
    style: Mapped[dict] = mapped_column(JSON, default=dict)
    version: Mapped[str] = mapped_column(String(16), default="v1.0")


class Asset(Base):
    __tablename__ = "asset_item"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, default=1, index=True)
    name: Mapped[str] = mapped_column(String(128))
    type: Mapped[str] = mapped_column(String(32))  # background/border/deco/clock
    config: Mapped[dict] = mapped_column(JSON, default=dict)
    scope: Mapped[str] = mapped_column(String(16), default="tenant")


class ScreenPage(Base):
    __tablename__ = "screen_page"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, default=1, index=True)
    name: Mapped[str] = mapped_column(String(128))
    canvas: Mapped[dict] = mapped_column(JSON, default=dict)  # 尺寸/背景/刷新频率
    status: Mapped[str] = mapped_column(String(16), default="draft")  # draft/published
    publish_version: Mapped[int] = mapped_column(Integer, default=0)
    access: Mapped[str] = mapped_column(String(16), default="login")  # token/login/scope


class ScreenComp(Base):
    __tablename__ = "screen_comp"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    page_id: Mapped[int] = mapped_column(Integer, index=True)
    instance_type: Mapped[str] = mapped_column(String(8))  # qa / asset
    ref_id: Mapped[int] = mapped_column(Integer)  # 引用 qa_component / asset
    config: Mapped[dict] = mapped_column(JSON, default=dict)  # 位置尺寸+样式覆盖


class ScreenPublish(Base):
    """发布快照：页面+组件完整 JSON，播放器只读快照（架构 5 设计要点）。"""
    __tablename__ = "screen_publish"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    page_id: Mapped[int] = mapped_column(Integer, index=True)
    version: Mapped[int] = mapped_column(Integer)
    snapshot: Mapped[dict] = mapped_column(JSON)
    published_by: Mapped[str] = mapped_column(String(64), default="")
