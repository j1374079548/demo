"""datasource 域 API：数据源/数据集 CRUD + 数据取数接口。"""
from fastapi import APIRouter, Depends, UploadFile, File
from pydantic import BaseModel
from sqlalchemy import select

from app.common.deps import get_current_user
from app.core.db import get_db
from app.core.exceptions import err
from app.modules.datasource.connectors import impl
from app.modules.datasource.executor import fetch_rows_for
from app.modules.datasource.models import Dataset, DatasetGroup, Source

router = APIRouter(prefix="/api/datasource", tags=["datasource"])


@router.get("/sources")
def list_sources(user=Depends(get_current_user), db=Depends(get_db)):
    rows = db.scalars(select(Source).where(Source.tenant_id == user.tenant_id)).all()
    return [{"id": s.id, "name": s.name, "type": s.type, "status": s.status} for s in rows]


@router.post("/sources")
def create_source(body: dict, user=Depends(get_current_user), db=Depends(get_db)):
    if user.role not in ("admin", "designer"):
        raise err("FORBIDDEN", "无权限", 403)
    s = Source(tenant_id=user.tenant_id, name=body["name"], type=body["type"], config=body.get("config") or {})
    db.add(s)
    db.commit()
    return {"id": s.id}


@router.get("/groups")
def list_groups(user=Depends(get_current_user), db=Depends(get_db)):
    """数据集分组列表（拖拽分组目录树用，count 前端按 datasets 实时算）。"""
    rows = db.scalars(select(DatasetGroup).where(DatasetGroup.tenant_id == user.tenant_id)
                      .order_by(DatasetGroup.sort, DatasetGroup.id)).all()
    return [{"id": g.id, "name": g.name} for g in rows]


@router.post("/groups")
def create_group(body: dict, user=Depends(get_current_user), db=Depends(get_db)):
    if user.role not in ("admin", "designer"):
        raise err("FORBIDDEN", "无权限", 403)
    name = str(body.get("name") or "").strip()
    if not name:
        raise err("BAD_REQUEST", "分组名称不能为空", 400)
    g = DatasetGroup(tenant_id=user.tenant_id, name=name)
    db.add(g)
    db.commit()
    return {"id": g.id}


@router.put("/groups/{gid}")
def update_group(gid: int, body: dict, user=Depends(get_current_user), db=Depends(get_db)):
    if user.role not in ("admin", "designer"):
        raise err("FORBIDDEN", "无权限", 403)
    g = db.get(DatasetGroup, gid)
    if not g or g.tenant_id != user.tenant_id:
        raise err("NOT_FOUND", "分组不存在", 404)
    if body.get("name"):
        g.name = str(body["name"]).strip()
    db.commit()
    return {"id": g.id}


@router.delete("/groups/{gid}")
def delete_group(gid: int, user=Depends(get_current_user), db=Depends(get_db)):
    if user.role not in ("admin", "designer"):
        raise err("FORBIDDEN", "无权限", 403)
    g = db.get(DatasetGroup, gid)
    if not g or g.tenant_id != user.tenant_id:
        raise err("NOT_FOUND", "分组不存在", 404)
    # 组内数据集移到"未分组"，不删数据
    moved = 0
    for d in db.scalars(select(Dataset).where(Dataset.group_id == gid)).all():
        d.group_id = None
        moved += 1
    db.delete(g)
    db.commit()
    return {"ok": True, "movedDatasets": moved}


@router.get("/datasets")
def list_datasets(user=Depends(get_current_user), db=Depends(get_db)):
    src_map = {s.id: s for s in db.scalars(select(Source).where(Source.tenant_id == user.tenant_id)).all()}
    rows = db.scalars(select(Dataset).where(Dataset.tenant_id == user.tenant_id)).all()
    out = []
    for d in rows:
        s = src_map.get(d.source_id)
        out.append({"id": d.id, "name": d.name, "sourceId": d.source_id, "fields": d.fields,
                    "orgDimMapping": d.org_dim_mapping, "query": d.query or {},
                    "groupId": d.group_id,
                    "sourceType": s.type if s else None,
                    "sourceDesc": (s.config or {}).get("desc") if s else None,
                    "sourceName": s.name if s else None,
                    "sourceConfig": (s.config or {}) if s else {}})
    return out


@router.put("/sources/{source_id}")
def update_source(source_id: int, body: dict, user=Depends(get_current_user), db=Depends(get_db)):
    """编辑数据源连接配置（编辑弹框按类型回填后保存）。"""
    if user.role not in ("admin", "designer"):
        raise err("FORBIDDEN", "无权限", 403)
    s = db.get(Source, source_id)
    if not s or s.tenant_id != user.tenant_id:
        raise err("NOT_FOUND", "数据源不存在", 404)
    if body.get("name"):
        s.name = str(body["name"]).strip()
    if "config" in body and isinstance(body["config"], dict):
        s.config = body["config"]
    db.commit()
    return {"id": s.id}


@router.get("/datasets/{dataset_id}/lineage")
def dataset_lineage(dataset_id: int, user=Depends(get_current_user), db=Depends(get_db)):
    """数据集血缘：上游（来源连接/文件 + 抽取配置）→ 下游（问答组件 → 所在报告）。"""
    d = db.get(Dataset, dataset_id)
    if not d or d.tenant_id != user.tenant_id:
        raise err("NOT_FOUND", "数据集不存在", 404)
    s = db.get(Source, d.source_id) if d.source_id else None
    upstream = None
    if s:
        cfg = s.config or {}
        upstream = {"sourceId": s.id, "name": s.name, "type": s.type, "status": s.status,
                    "desc": cfg.get("desc") or cfg.get("url") or cfg.get("path") or "",
                    "query": d.query or {}}
    from app.modules.qa.models import QaComponent, ScreenComp, ScreenPage
    qas = db.scalars(select(QaComponent).where(QaComponent.dataset_id == dataset_id)).all()
    qa_items = [{"id": c.id, "name": c.name, "type": c.type} for c in qas]
    reports: dict[int, dict] = {}
    if qas:
        qa_ids = [c.id for c in qas]
        name_map = {c.id: c.name for c in qas}
        comps = db.scalars(select(ScreenComp).where(ScreenComp.instance_type == "qa",
                                                    ScreenComp.ref_id.in_(qa_ids))).all()
        for c in comps:
            page = db.get(ScreenPage, c.page_id)
            if not page:
                continue
            ent = reports.setdefault(page.id, {"id": page.id, "name": page.name,
                                               "status": page.status, "components": []})
            ent["components"].append(name_map.get(c.ref_id, f"#{c.ref_id}"))
    return {"dataset": {"id": d.id, "name": d.name, "fields": d.fields},
            "upstream": upstream,
            "downstream": {"qaComponents": qa_items, "reports": list(reports.values())}}


@router.post("/datasets")
def create_dataset(body: dict, user=Depends(get_current_user), db=Depends(get_db)):
    if user.role not in ("admin", "designer"):
        raise err("FORBIDDEN", "无权限", 403)
    d = Dataset(tenant_id=user.tenant_id, source_id=body["sourceId"], name=body["name"],
                query=body.get("query") or {}, fields=body.get("fields") or [],
                org_dim_mapping=body.get("orgDimMapping"))
    db.add(d)
    db.commit()
    return {"id": d.id}


@router.put("/datasets/{dataset_id}")
def update_dataset(dataset_id: int, body: dict, user=Depends(get_current_user), db=Depends(get_db)):
    if user.role not in ("admin", "designer"):
        raise err("FORBIDDEN", "无权限", 403)
    d = db.get(Dataset, dataset_id)
    if not d or d.tenant_id != user.tenant_id:
        raise err("NOT_FOUND", "数据集不存在", 404)
    if body.get("name"):
        d.name = str(body["name"]).strip()
    if "fields" in body and body["fields"]:
        d.fields = body["fields"]
    if "groupId" in body:  # 拖拽分组：null 表示移到未分组
        d.group_id = body["groupId"]
    db.commit()
    return {"id": d.id}


@router.delete("/datasets/{dataset_id}")
def delete_dataset(dataset_id: int, user=Depends(get_current_user), db=Depends(get_db)):
    if user.role not in ("admin", "designer"):
        raise err("FORBIDDEN", "无权限", 403)
    d = db.get(Dataset, dataset_id)
    if not d or d.tenant_id != user.tenant_id:
        raise err("NOT_FOUND", "数据集不存在", 404)
    from app.modules.qa.models import QaComponent
    refs = db.scalars(select(QaComponent).where(QaComponent.dataset_id == dataset_id)).all()
    for c in refs:
        db.delete(c)
    db.delete(d)
    db.commit()
    return {"ok": True, "removedComponents": len(refs)}


@router.post("/datasets/{dataset_id}/file")
async def upload_file(dataset_id: int, file: UploadFile = File(...), user=Depends(get_current_user), db=Depends(get_db)):
    if user.role not in ("admin", "designer"):
        raise err("FORBIDDEN", "无权限", 403)
    content = (await file.read()).decode("utf-8-sig", errors="replace")
    header = impl.save_file_csv(dataset_id, content)
    d = db.get(Dataset, dataset_id)
    if d and not d.fields:
        d.fields = [{"name": h, "type": "string", "kind": "dim"} for h in header]
        db.commit()
    return {"fields": header, "rows": "stored"}


@router.post("/data/fetch")
def fetch_data(body: dict, user=Depends(get_current_user), db=Depends(get_db)):
    """统一取数接口：行级权限在 executor 强制注入（架构 7.4.3）。"""
    d = db.get(Dataset, int(body["datasetId"]))
    if not d:
        raise err("NOT_FOUND", "数据集不存在", 404)
    rows = fetch_rows_for(db, user, d, body.get("params"))
    return {"rows": rows, "fields": d.fields}
