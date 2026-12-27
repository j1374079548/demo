"""datasource 域 API：数据源/数据集 CRUD + 数据取数接口。"""
import json
import time
from pathlib import Path
from uuid import uuid4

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

STAGE_DIR = Path(__file__).resolve().parents[4] / "data" / "uploads"  # 解析暂存与上传目录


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
                    "sourceConfig": (s.config or {}) if s else {},
                    "lastFetchOk": d.last_fetch_ok, "lastFetchAt": d.last_fetch_at,
                    "lastFetchMsg": d.last_fetch_msg})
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


@router.post("/test/api")
def test_api(body: dict, user=Depends(get_current_user)):
    """真实 HTTP 请求测试 API 连通性（与取数连接器同一链路，所见即所得）。"""
    import httpx
    url = str(body.get("url") or "").strip()
    if not url:
        raise err("BAD_REQUEST", "接口地址不能为空", 400)
    headers = impl._norm_headers(body.get("headers"))
    url = impl._apply_auth(url, headers, body.get("auth") or "", body.get("token") or "")
    method = (body.get("method") or "GET").upper()
    t0 = time.perf_counter()
    try:
        resp = impl._http_request(method, url, headers, 10)
        resp.raise_for_status()
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {str(e)[:180]}"}
    elapsed = int((time.perf_counter() - t0) * 1000)
    try:
        if str(body.get("fmt") or "").upper() == "CSV":
            import csv as _csv
            import io as _io
            rows = list(_csv.DictReader(_io.StringIO(resp.text)))
        else:
            data = resp.json()
            rows = impl._transform(impl._extract(data, body.get("path") or ""), "records")
        fields = sorted({k for r in rows if isinstance(r, dict) for k in r}) if rows else []
        return {"ok": True, "status": resp.status_code, "elapsedMs": elapsed,
                "recordCount": len(rows), "fieldCount": len(fields), "sampleFields": fields[:10]}
    except Exception as e:
        return {"ok": True, "status": resp.status_code, "elapsedMs": elapsed,
                "recordCount": 0, "fieldCount": 0, "warn": f"HTTP 已通，但数据解析失败: {str(e)[:150]}"}


@router.post("/test/db")
def test_db(body: dict, user=Depends(get_current_user)):
    """真实建立数据库连接并执行 SELECT 1（驱动缺失/连接失败都如实返回）。"""
    from sqlalchemy import create_engine, inspect, text
    t = body.get("dbType", "MySQL")
    t0 = time.perf_counter()
    try:
        engine = create_engine(impl.build_db_url(body), pool_pre_ping=True)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        elapsed = int((time.perf_counter() - t0) * 1000)
    except ModuleNotFoundError as e:
        return {"ok": False, "error": f"服务端未安装 {t} 驱动（{impl.DB_DRIVER_HINT.get(t, e.name)}），当前已支持 MySQL / PostgreSQL"}
    except Exception as e:
        return {"ok": False, "error": str(e)[:200]}
    try:
        tables = len(inspect(engine).get_table_names(schema=body.get("schema") or None))
    except Exception:
        tables = None
    return {"ok": True, "elapsedMs": elapsed, "tables": tables}


@router.post("/import/parse")
async def import_parse(file: UploadFile = File(...), enc: str = "UTF-8", head: str = "1",
                       user=Depends(get_current_user)):
    """真实上传并解析文件（csv/xlsx/json），返回字段推断与样例；解析结果暂存待提交。"""
    if user.role not in ("admin", "designer"):
        raise err("FORBIDDEN", "无权限", 403)
    raw = await file.read()
    t0 = time.perf_counter()
    header, rows = impl.parse_file(file.filename, raw, enc, head)
    elapsed = int((time.perf_counter() - t0) * 1000)
    STAGE_DIR.mkdir(parents=True, exist_ok=True)
    staged = f"stage_{uuid4().hex}.json"
    (STAGE_DIR / staged).write_text(
        json.dumps({"fileName": file.filename, "header": header, "rows": rows}, ensure_ascii=False),
        encoding="utf-8")
    fields = []
    for i, h in enumerate(header):
        sample = [(r[i] if i < len(r) else None) for r in rows[:50]]
        fields.append({"name": h, "type": impl.infer_type(sample)})
    sample = []
    for r in rows[:5]:
        vals = (list(r) + [""] * len(header))[: len(header)]
        sample.append({h: str(v) for h, v in zip(header, vals)})
    return {"stagedId": staged, "fileName": file.filename, "sizeBytes": len(raw),
            "rowCount": len(rows), "elapsedMs": elapsed, "fields": fields, "sample": sample}


@router.post("/import/commit")
def import_commit(body: dict, user=Depends(get_current_user), db=Depends(get_db)):
    """把暂存的解析结果真实入库：新建/追加/覆盖数据集（SQLite ds_file_{id} 表）。"""
    if user.role not in ("admin", "designer"):
        raise err("FORBIDDEN", "无权限", 403)
    staged = str(body.get("stagedId") or "")
    path = STAGE_DIR / staged
    if not staged.startswith("stage_") or not path.exists():
        raise err("NOT_FOUND", "暂存文件不存在，请重新上传解析", 404)
    payload = json.loads(path.read_text(encoding="utf-8"))
    header, rows = payload["header"], payload["rows"]
    mode = body.get("mode") or "新建数据集"

    # 主键去重（真实执行）
    dedup = str(body.get("dedup") or "").strip()
    if dedup == "按第一列":
        col = header[0] if header else ""
    elif dedup.startswith("按"):
        col = dedup[1:].strip()
    else:
        col = ""
    if col and col in header:
            idx = header.index(col)
            seen, uniq = set(), []
            for r in rows:
                k = r[idx] if idx < len(r) else None
                if k in seen:
                    continue
                seen.add(k)
                uniq.append(r)
            rows = uniq

    def infer_fields():
        out = []
        for i, h in enumerate(header):
            sample = [(r[i] if i < len(r) else None) for r in rows[:50]]
            ftype = impl.infer_type(sample)
            out.append({"name": h, "type": ftype, "kind": "mes" if ftype in ("整数", "数值") else "dim"})
        return out

    t0 = time.perf_counter()
    if mode == "新建数据集":
        name = str(body.get("name") or "").strip() or payload["fileName"]
        src = Source(tenant_id=user.tenant_id, name=name, type="file",
                     config={"path": payload["fileName"], "enc": body.get("enc") or "UTF-8",
                             "head": body.get("head") or "1",
                             "desc": f"{payload['fileName']} · {len(rows)} 行（真实导入）"})
        db.add(src)
        db.flush()
        d = Dataset(tenant_id=user.tenant_id, source_id=src.id, name=name, fields=infer_fields(),
                    query={"sql": "SELECT 1"}, org_dim_mapping=body.get("orgDimMapping"),
                    group_id=body.get("groupId"))
        db.add(d)
        db.flush()
        d.query = {"sql": f'SELECT * FROM "ds_file_{d.id}"'}
    else:
        d = db.get(Dataset, int(body.get("targetId") or 0))
        if not d or d.tenant_id != user.tenant_id:
            raise err("NOT_FOUND", "目标数据集不存在", 404)
        if d.source and d.source.type != "file":
            raise err("BAD_REQUEST", "追加/覆盖仅支持文件导入类数据集", 400)
        have = {f["name"] for f in (d.fields or [])}
        d.fields = (d.fields or []) + [f for f in infer_fields() if f["name"] not in have]
    inserted = impl.ingest_rows(d.id, header, rows, mode, conn=db.connection())
    elapsed = int((time.perf_counter() - t0) * 1000)
    d.last_fetch_ok = True
    d.last_fetch_at = time.strftime("%Y-%m-%d %H:%M")
    d.last_fetch_msg = f"{len(rows)} 行（导入）"
    db.commit()
    path.unlink(missing_ok=True)  # 用完即删
    return {"datasetId": d.id, "rows": inserted, "elapsedMs": elapsed}


@router.post("/data/fetch")
def fetch_data(body: dict, user=Depends(get_current_user), db=Depends(get_db)):
    """统一取数接口：行级权限在 executor 强制注入（架构 7.4.3）。"""
    d = db.get(Dataset, int(body["datasetId"]))
    if not d:
        raise err("NOT_FOUND", "数据集不存在", 404)
    rows = fetch_rows_for(db, user, d, body.get("params"))
    return {"rows": rows, "fields": d.fields}
