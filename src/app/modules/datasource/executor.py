"""查询执行器：统一入口——连接器取数 + 行级权限过滤 + 缓存（架构 7.4.3/6.2）。
权限指纹进入缓存 key，不同权限范围互不串数据。"""
import hashlib
import json

from app.core.cache import cache
from app.core.config import settings
from app.core.exceptions import err
from app.modules.datasource.connectors import impl
from app.modules.system.router import resolve_scope

_LEVEL_ORDER = ["country", "office", "region"]  # 细 → 粗


def _filter_rows(rows: list[dict], mapping: dict | None, scope: dict | None) -> list[dict]:
    """行级权限过滤（白名单原则：值不在可见集合即隐藏）。"""
    if not mapping or scope is None:
        return rows
    for dim in _LEVEL_ORDER:
        field = mapping.get(dim)
        if field and dim in scope and scope[dim]:
            allowed = set(scope[dim])
            return [r for r in rows if str(r.get(field, "")) in allowed]
    return [] if mapping else rows


def fetch_rows_for(db, user, dataset, params: dict | None = None) -> list[dict]:
    """带用户的取数入口（播放器/预览统一走这里）。取数结果真实记录到数据集状态。"""
    params = params or {}
    scope = resolve_scope(db, user)
    fp_source = json.dumps({"s": scope, "p": params, "d": dataset.id}, sort_keys=True, ensure_ascii=False)
    key = f"data:{dataset.id}:{hashlib.sha1(fp_source.encode()).hexdigest()}"
    hit = cache.get(key)
    if hit is not None:
        return hit

    src_type = dataset.source.type if dataset.source else "file"
    from datetime import datetime
    try:
        if src_type == "api":
            rows = impl.fetch_api(dataset.source.config or {}, dataset.query or {})
        elif src_type == "db":
            rows = impl.fetch_db(dataset.source.config or {}, dataset.query or {})
        else:  # file
            rows = impl.fetch_file(dataset.id, dataset.query or {"sql": f'SELECT * FROM "ds_file_{dataset.id}"'})
    except Exception as e:
        # 真实失败状态落库（预览/渲染都能看到异常标记）
        dataset.last_fetch_ok = False
        dataset.last_fetch_at = datetime.now().strftime("%Y-%m-%d %H:%M")
        dataset.last_fetch_msg = str(e)[:200]
        db.commit()
        raise
    dataset.last_fetch_ok = True
    dataset.last_fetch_at = datetime.now().strftime("%Y-%m-%d %H:%M")
    dataset.last_fetch_msg = f"{len(rows)} 行"
    db.commit()

    rows = _filter_rows(rows, dataset.org_dim_mapping, scope)
    cache.set(key, rows, max(60, settings.data_expire_seconds))
    return rows
