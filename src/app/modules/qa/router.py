"""qa 域 API：问答组件 CRUD + 渲染数据（权限过滤后聚合）。"""
from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy import select

from app.common.deps import get_current_user
from app.core.cache import cache
from app.core.db import get_db
from app.core.exceptions import err
from app.modules.datasource.executor import fetch_rows_for
from app.modules.datasource.models import Dataset
from app.modules.qa.charting import build_option
from app.modules.qa.models import QaComponent

router = APIRouter(prefix="/api/qa", tags=["qa"])


@router.get("/components")
def list_components(user=Depends(get_current_user), db=Depends(get_db)):
    rows = db.scalars(select(QaComponent).where(QaComponent.tenant_id == user.tenant_id)).all()
    out = []
    for c in rows:
        item = {"id": c.id, "name": c.name, "type": c.type, "datasetId": c.dataset_id,
                "config": c.config, "version": c.version,
                "lastRendered": cache.get(f"qa:rendered:{c.id}")}
        out.append(item)
    return out


@router.post("/components")
def create_component(body: dict, user=Depends(get_current_user), db=Depends(get_db)):
    if user.role not in ("admin", "designer"):
        raise err("FORBIDDEN", "无权限", 403)
    c = QaComponent(tenant_id=user.tenant_id, name=body["name"], type=body["type"],
                    dataset_id=int(body["datasetId"]), config=body.get("config") or {},
                    option=body.get("option") or {}, style=body.get("style") or {})
    db.add(c)
    db.commit()
    return {"id": c.id}


@router.put("/components/{cid}")
def update_component(cid: int, body: dict, user=Depends(get_current_user), db=Depends(get_db)):
    c = db.get(QaComponent, cid)
    if not c:
        raise err("NOT_FOUND", "组件不存在", 404)
    for k in ("name", "type", "config", "option", "style"):
        if k in body:
            setattr(c, k, body[k])
    if "datasetId" in body:
        c.dataset_id = body["datasetId"]
    db.commit()
    return {"id": c.id}


@router.post("/components/{cid}/copy")
def copy_component(cid: int, user=Depends(get_current_user), db=Depends(get_db)):
    """复制组件（含配置与样式，名称加"副本"后缀）。"""
    if user.role not in ("admin", "designer"):
        raise err("FORBIDDEN", "无权限", 403)
    c = db.get(QaComponent, cid)
    if not c:
        raise err("NOT_FOUND", "组件不存在", 404)
    n = QaComponent(tenant_id=c.tenant_id, name=f"{c.name} 副本", type=c.type,
                    dataset_id=c.dataset_id, config=c.config, option=c.option, style=c.style)
    db.add(n)
    db.commit()
    return {"id": n.id}


@router.get("/components/{cid}/detail")
def component_detail(cid: int, user=Depends(get_current_user), db=Depends(get_db)):
    """取数明细：字段映射/聚合方式/筛选条件 + 当前权限下返回的数据样例。"""
    c = db.get(QaComponent, cid)
    if not c:
        raise err("NOT_FOUND", "组件不存在", 404)
    d = db.get(Dataset, c.dataset_id)
    if not d:
        raise err("NOT_FOUND", "数据集不存在", 404)
    cfg = c.config or {}
    rows = fetch_rows_for(db, user, d)
    AGG_CN = {"sum": "求和", "avg": "平均", "max": "最大", "min": "最小", "count": "计数"}
    steps = []
    joins = cfg.get("joins") or []
    if joins:
        conds = sum(len(j.get("conds") or []) for j in joins)
        steps.append({"step": "数据关联", "value": f"{len(joins)} 张关联表 · {conds} 个关联条件"})
    flts = cfg.get("filters") or []
    if flts:
        steps.append({"step": "筛选条件", "value": "；".join(f"{f.get('f')} {f.get('op')} {f.get('val')}" for f in flts)})
    dims = cfg.get("dims") or []
    if dims:
        steps.append({"step": "行维度", "value": "、".join(x.get("f") or "" for x in dims)})
    cols = cfg.get("cols") or []
    if cols:
        steps.append({"step": "列维度", "value": "、".join(x.get("f") or "" for x in cols)})
    vals = cfg.get("vals") or []
    if vals:
        steps.append({"step": "指标", "value": "、".join(f"{v.get('f')}({AGG_CN.get(v.get('agg'), v.get('agg'))})" for v in vals)})
    elif cfg.get("mes"):
        steps.append({"step": "指标", "value": f"{cfg['mes']} · {AGG_CN.get(cfg.get('agg', 'sum'), cfg.get('agg'))}"})
    elif cfg.get("dim"):
        steps.append({"step": "分组维度", "value": cfg["dim"]})
    steps.append({"step": "返回行数", "value": f"{len(rows)} 行"})
    return {"component": {"id": c.id, "name": c.name, "type": c.type, "version": c.version},
            "dataset": {"id": d.id, "name": d.name, "fields": d.fields},
            "steps": steps,
            "rows": rows[:20]}


@router.delete("/components/{cid}")
def delete_component(cid: int, user=Depends(get_current_user), db=Depends(get_db)):
    if user.role not in ("admin", "designer"):
        raise err("FORBIDDEN", "无权限", 403)
    c = db.get(QaComponent, cid)
    if c:
        db.delete(c)
        db.commit()
    return {"ok": True}


@router.post("/components/{cid}/render")
def render_component(cid: int, body: dict | None = None, user=Depends(get_current_user), db=Depends(get_db)):
    """渲染接口：取数（行级权限过滤）→ 聚合 → ECharts option。"""
    c = db.get(QaComponent, cid)
    if not c:
        raise err("NOT_FOUND", "组件不存在", 404)
    d = db.get(Dataset, c.dataset_id)
    if not d:
        raise err("NOT_FOUND", "数据集不存在", 404)
    rows = fetch_rows_for(db, user, d, (body or {}).get("params"))
    option = build_option(c.type, c.config or {}, rows)
    cache.set(f"qa:rendered:{c.id}", datetime.now().strftime("%m-%d %H:%M"), 86400 * 7)
    return {"option": option, "rowCount": len(rows)}
