"""datasource 域模型：数据源 / 数据集（架构 5）。"""
from sqlalchemy import JSON, Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class Source(Base):
    __tablename__ = "ds_source"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, default=1, index=True)
    name: Mapped[str] = mapped_column(String(128))
    type: Mapped[str] = mapped_column(String(16))  # api / db / file
    config: Mapped[dict] = mapped_column(JSON, default=dict)  # 连接配置(开发期明文，正式加密)
    status: Mapped[str] = mapped_column(String(16), default="ok")


class DatasetGroup(Base):
    """数据集文件夹分组（左栏目录树，数据集可跨组拖拽）。"""
    __tablename__ = "ds_group"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, default=1, index=True)
    name: Mapped[str] = mapped_column(String(64))
    sort: Mapped[int] = mapped_column(Integer, default=0)


class Dataset(Base):
    __tablename__ = "ds_dataset"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, default=1, index=True)
    source_id: Mapped[int] = mapped_column(Integer, ForeignKey("ds_source.id"), index=True)
    name: Mapped[str] = mapped_column(String(128))
    query: Mapped[dict] = mapped_column(JSON, default=dict)  # api: {path} / file: {table} / sql: {sql}
    fields: Mapped[list] = mapped_column(JSON, default=list)  # [{name,type,dim|mes}]
    org_dim_mapping: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # 架构 7.4.2
    refresh: Mapped[str] = mapped_column(String(16), default="manual")  # manual/cron/poll
    group_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)  # 所属分组，空=未分组
    # 真实取数状态（每次实际执行取数后更新；None=从未取数）
    last_fetch_ok: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    last_fetch_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    last_fetch_msg: Mapped[str | None] = mapped_column(String(256), nullable=True)
    source: Mapped["Source"] = relationship(lazy="joined", foreign_keys=source_id)
