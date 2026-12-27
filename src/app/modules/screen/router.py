"""asset + screen 域 API：素材 CRUD、图片上传、报告 CRUD、发布快照、分享链接、播放取数。"""
import time
from pathlib import Path

from fastapi import APIRouter, Depends, UploadFile, File
from sqlalchemy import select

from app.common.deps import get_current_user
from app.core.cache import cache
from app.core.db import get_db
from app.core.exceptions import err
from app.core.security import create_token
from app.modules.qa.models import Asset, ScreenComp, ScreenPage, ScreenPublish

router = APIRouter(prefix="/api", tags=["asset+screen"])

UPLOAD_DIR = Path(__file__).resolve().parents[4] / "data" / "uploads"


# ---------- 素材 ----------
@router.get("/assets")
def list_assets(user=Depends(get_current_user), db=Depends(get_db)):
    rows = db.scalars(select(Asset).where(Asset.tenant_id == user.tenant_id)).all()
    return [{"id": a.id, "name": a.name, "type": a.type, "config": a.config} for a in rows]


@router.post("/assets")
def create_asset(body: dict, user=Depends(get_current_user), db=Depends(get_db)):
    if user.role not in ("admin", "designer"):
        raise err("FORBIDDEN", "无权限", 403)
    a = Asset(tenant_id=user.tenant_id, name=body["name"], type=body["type"], config=body.get("config") or {})
    db.add(a)
    db.commit()
    return {"id": a.id}


@router.put("/assets/{aid}")
def update_asset(aid: int, body: dict, user=Depends(get_current_user), db=Depends(get_db)):
    if user.role not in ("admin", "designer"):
        raise err("FORBIDDEN", "无权限", 403)
    a = db.get(Asset, aid)
    if not a or a.tenant_id != user.tenant_id:
        raise err("NOT_FOUND", "素材不存在", 404)
    if body.get("name"):
        a.name = str(body["name"]).strip()
    if body.get("type"):
        a.type = body["type"]
    if "config" in body and isinstance(body["config"], dict):
        a.config = body["config"]
    db.commit()
    return {"id": a.id}


@router.delete("/assets/{aid}")
def delete_asset(aid: int, user=Depends(get_current_user), db=Depends(get_db)):
    if user.role not in ("admin", "designer"):
        raise err("FORBIDDEN", "无权限", 403)
    a = db.get(Asset, aid)
    if a:
        db.delete(a)
        db.commit()
    return {"ok": True}


@router.post("/assets/upload")
async def upload_asset(file: UploadFile = File(...), user=Depends(get_current_user), db=Depends(get_db)):
    """上传图片素材：存到 data/uploads，登记为 type=image 素材（报告编辑器可拖拽使用）。"""
    if user.role not in ("admin", "designer"):
        raise err("FORBIDDEN", "无权限", 403)
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise err("FILE_TOO_LARGE", "图片不能超过 10MB", 400)
    ext = Path(file.filename or "img.png").suffix.lower() or ".png"
    if ext not in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"):
        raise err("BAD_TYPE", "仅支持 png/jpg/gif/webp/svg", 400)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    fname = f"{int(time.time() * 1000)}{ext}"
    (UPLOAD_DIR / fname).write_bytes(content)
    name = Path(file.filename or "图片素材").stem
    a = Asset(tenant_id=user.tenant_id, name=name, type="image",
              config={"url": f"/uploads/{fname}", "size": len(content)})
    db.add(a)
    db.commit()
    return {"id": a.id, "url": f"/uploads/{fname}", "name": a.name}


# ---------- 报告 ----------
@router.get("/pages")
def list_pages(user=Depends(get_current_user), db=Depends(get_db)):
    rows = db.scalars(select(ScreenPage).where(ScreenPage.tenant_id == user.tenant_id)).all()
    return [{"id": p.id, "name": p.name, "status": p.status, "version": p.publish_version,
             "canvas": p.canvas} for p in rows]


@router.post("/pages")
def create_page(body: dict, user=Depends(get_current_user), db=Depends(get_db)):
    if user.role not in ("admin", "designer"):
        raise err("FORBIDDEN", "无权限", 403)
    p = ScreenPage(tenant_id=user.tenant_id, name=body["name"], canvas=body.get("canvas") or {"width": 1600, "height": 900})
    db.add(p)
    db.commit()
    return {"id": p.id}


@router.get("/pages/{pid}")
def get_page(pid: int, user=Depends(get_current_user), db=Depends(get_db)):
    """页面详情（含组件实例列表），报告编辑器回填用。"""
    p = db.get(ScreenPage, pid)
    if not p:
        raise err("NOT_FOUND", "报告不存在", 404)
    comps = db.scalars(select(ScreenComp).where(ScreenComp.page_id == pid)).all()
    return {"id": p.id, "name": p.name, "status": p.status, "version": p.publish_version,
            "canvas": p.canvas,
            "comps": [{"id": c.id, "instanceType": c.instance_type, "refId": c.ref_id,
                       "config": c.config} for c in comps]}


@router.put("/pages/{pid}")
def update_page(pid: int, body: dict, user=Depends(get_current_user), db=Depends(get_db)):
    p = db.get(ScreenPage, pid)
    if not p:
        raise err("NOT_FOUND", "报告不存在", 404)
    if "name" in body:
        p.name = body["name"]
    if "canvas" in body:
        p.canvas = body["canvas"]
    if "comps" in body:  # 全量替换组件实例（引用+覆盖模型）
        db.query(ScreenComp).filter_by(page_id=pid).delete()
        for it in body["comps"]:
            db.add(ScreenComp(page_id=pid, instance_type=it["instanceType"],
                              ref_id=int(it["refId"]), config=it.get("config") or {}))
    db.commit()
    return {"id": pid}


@router.delete("/pages/{pid}")
def delete_page(pid: int, user=Depends(get_current_user), db=Depends(get_db)):
    if user.role not in ("admin", "designer"):
        raise err("FORBIDDEN", "无权限", 403)
    p = db.get(ScreenPage, pid)
    if p:
        db.query(ScreenComp).filter_by(page_id=pid).delete()
        db.delete(p)
        db.commit()
    return {"ok": True}


@router.post("/pages/{pid}/publish")
def publish_page(pid: int, user=Depends(get_current_user), db=Depends(get_db)):
    if user.role not in ("admin", "designer"):
        raise err("FORBIDDEN", "无权限", 403)
    p = db.get(ScreenPage, pid)
    if not p:
        raise err("NOT_FOUND", "报告不存在", 404)
    comps = db.scalars(select(ScreenComp).where(ScreenComp.page_id == pid)).all()
    p.publish_version += 1
    p.status = "published"
    snapshot = {"page": {"id": p.id, "name": p.name, "canvas": p.canvas, "version": p.publish_version},
                "comps": [{"instanceType": c.instance_type, "refId": c.ref_id, "config": c.config} for c in comps]}
    db.add(ScreenPublish(page_id=pid, version=p.publish_version, snapshot=snapshot, published_by=user.username))
    db.commit()
    cache.set(f"snapshot:{pid}:{p.publish_version}", snapshot, 3600)
    return {"version": p.publish_version}


@router.post("/pages/{pid}/share")
def share_page(pid: int, user=Depends(get_current_user), db=Depends(get_db)):
    """生成带 token 的公开访问链接（30 天有效，播放器只读）。"""
    p = db.get(ScreenPage, pid)
    if not p:
        raise err("NOT_FOUND", "报告不存在", 404)
    if p.status != "published":
        raise err("NOT_PUBLISHED", "请先发布报告再分享", 400)
    import jwt as pyjwt
    from app.core.config import settings
    payload = {"sub": str(user.id), "tenant": user.tenant_id,
               "exp": int(time.time()) + 30 * 24 * 3600}
    token = pyjwt.encode(payload, settings.jwt_secret, algorithm="HS256")
    return {"url": f"/player/{pid}?_t={token}", "expireDays": 30}


@router.get("/pages/{pid}/snapshot")
def get_snapshot(pid: int, user=Depends(get_current_user), db=Depends(get_db)):
    """播放器只读最新快照（缓存优先，架构 5）。"""
    p = db.get(ScreenPage, pid)
    if not p or p.status != "published":
        raise err("NOT_FOUND", "报告未发布", 404)
    snap = cache.get(f"snapshot:{pid}:{p.publish_version}")
    if not snap:
        row = db.scalar(select(ScreenPublish).where(ScreenPublish.page_id == pid)
                        .order_by(ScreenPublish.version.desc()))
        snap = row.snapshot
        cache.set(f"snapshot:{pid}:{p.publish_version}", snap, 3600)
    return snap
