"""system 域：登录、用户上下文、组织树与授权、权限解析（架构 7.4）。"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select

from app.common.deps import get_current_user
from app.core.cache import cache
from app.core.db import get_db
from app.core.exceptions import err
from app.core.security import create_token, verify_password
from app.modules.system.models import Org, User, UserOrg

router = APIRouter(prefix="/api/system", tags=["system"])


@router.post("/auth/login")
def login(body: dict, db=Depends(get_db)):
    user = db.scalar(select(User).where(User.username == body.get("username", "")))
    if not user or not verify_password(body.get("password", ""), user.password):
        raise err("AUTH_FAIL", "用户名或密码错误", 401)
    return {"token": create_token(user.id, user.tenant_id),
            "user": {"id": user.id, "username": user.username, "name": user.display_name, "role": user.role}}


@router.get("/auth/me")
def me(user=Depends(get_current_user)):
    return {"id": user.id, "username": user.username, "name": user.display_name, "role": user.role}


@router.get("/orgs")
def org_tree(user=Depends(get_current_user), db=Depends(get_db)):
    """组织维度树（授权管理用）。"""
    rows = db.scalars(select(Org).order_by(Org.level, Org.id)).all()
    return [{"id": o.id, "level": o.level, "name": o.name, "parentId": o.parent_id} for o in rows]


@router.post("/orgs/grant")
def grant(body: dict, user=Depends(get_current_user), db=Depends(get_db)):
    """用户 × 组织节点授权（管理员）。"""
    if user.role != "admin":
        raise err("FORBIDDEN", "仅管理员可授权", 403)
    uid, org_id = int(body["userId"]), int(body["orgId"])
    if not db.get(UserOrg, None) or True:
        exists = db.query(UserOrg).filter_by(user_id=uid, org_id=org_id).first()
        if not exists:
            db.add(UserOrg(user_id=uid, org_id=org_id))
            db.commit()
    cache.delete_prefix(f"scope:{uid}:")
    return {"ok": True}


def resolve_scope(db, user: User) -> dict | None:
    """解析用户可见组织值集合 {region:[], office:[], country:[]}；admin 返回 None=全部。
    结果缓存（授权变更即失效，架构 7.4.4）。"""
    if user.role == "admin":
        return None
    key = f"scope:{user.id}:v1"
    hit = cache.get(key)
    if hit is not None:
        return hit
    orgs = {o.id: o for o in db.scalars(select(Org)).all()}
    grants = db.scalars(select(UserOrg).where(UserOrg.user_id == user.id)).all()
    scope: dict[str, set] = {"region": set(), "office": set(), "country": set()}
    key_of_level = {1: "region", 2: "office", 3: "country"}
    for g in grants:
        node = orgs.get(g.org_id)
        if not node:
            continue
        # 授权节点 = 自身 + 全部子孙（path 前缀匹配）
        subtree = [o for o in orgs.values() if o.id == node.id or o.path.startswith(node.path + "/")]
        for o in subtree:
            scope[key_of_level[o.level]].add(o.name)
    result = {k: sorted(v) for k, v in scope.items()}
    cache.set(key, result, 300)
    return result
