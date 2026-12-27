"""数据源连接器（策略模式）：api / db / file。开发期实现最小可用面。"""
import csv
import io
import json

from app.core.exceptions import err

try:
    import sqlglot
except ImportError:  # 开发期可缺省，交付前补齐
    sqlglot = None


def fetch_api(config: dict, query: dict) -> list[dict]:
    """公开/鉴权 REST API 通用取数。
    query 支持：url（必填）、dataPath（点路径取嵌套对象，如 hourly / rates / items）、
    transform（records=直接数组 | zip=并行数组转长表 | kv=键值对象转记录）。"""
    import httpx
    try:
        resp = httpx.get(query["url"], headers=config.get("headers") or {}, timeout=15)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:  # 外部 API 稳定性兜底（架构风险④）
        raise err("SOURCE_FAIL", f"API 数据源调用失败: {e}", 502)
    for part in (query.get("dataPath") or "").split("."):
        if part and isinstance(data, dict):
            data = data.get(part)
    mode = query.get("transform") or "records"
    if mode == "zip":  # 并行数组（如 Open-Meteo hourly）→ 记录长表
        if not isinstance(data, dict):
            return []
        length = max((len(v) for v in data.values() if isinstance(v, list)), default=0)
        return [{k: (v[i] if isinstance(v, list) and i < len(v) else None) for k, v in data.items()}
                for i in range(length)]
    if mode == "kv":  # 键值对象（如汇率 rates）→ [{key,value}]
        if not isinstance(data, dict):
            return []
        return [{"key": k, "value": v} for k, v in data.items()]
    return data if isinstance(data, list) else data.get("rows", data.get("data", []))


def validate_select(sql: str) -> str:
    """sqlglot 校验：只放行单条 SELECT（架构 7.1/7.3 红线）。"""
    if sqlglot is None:
        return sql
    statements = sqlglot.parse(sql)
    if len(statements) != 1 or statements[0].key != "select":
        raise err("SQL_FORBIDDEN", "仅允许单条 SELECT 查询")
    return sql


def fetch_db(config: dict, query: dict) -> list[dict]:
    from sqlalchemy import create_engine, text
    engine = create_engine(query.get("url") or config.get("url"))
    sql = validate_select(query["sql"])
    with engine.connect() as conn:
        result = conn.execute(text(sql))
        return [dict(r._mapping) for r in result]


def save_file_csv(dataset_id: int, content: str) -> list[str]:
    """CSV 导入：解析出字段名与行，存入元库 SQLite 表（开发期实现）。"""
    from app.core.db import engine
    reader = csv.reader(io.StringIO(content))
    rows = list(reader)
    if not rows:
        raise err("IMPORT_EMPTY", "文件为空")
    header = [h.strip() for h in rows[0]]
    table = f"ds_file_{dataset_id}"
    from sqlalchemy import text as T
    cols = ", ".join(f'"{c}" TEXT' for c in header)
    with engine.begin() as conn:
        conn.execute(T(f'DROP TABLE IF EXISTS "{table}"'))
        conn.execute(T(f'CREATE TABLE "{table}" ({cols})'))
        for r in rows[1:]:
            vals = ", ".join(f"'{str(v).replace(chr(39), chr(39)*2)}'" for v in (r + [""] * len(header))[: len(header)])
            conn.execute(T(f'INSERT INTO "{table}" VALUES ({vals})'))
    return header


def fetch_file(dataset_id: int, query: dict) -> list[dict]:
    from sqlalchemy import create_engine, text
    from app.core.config import settings
    engine = create_engine(settings.database_url.replace("///./", "///"))
    sql = validate_select(query["sql"])
    with engine.connect() as conn:
        return [dict(r._mapping) for r in conn.execute(text(sql))]
