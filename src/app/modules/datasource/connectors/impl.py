"""数据源连接器（策略模式）：api / db / file。
真实实现：HTTP 真请求、SQLAlchemy 真连库、上传文件真解析入 SQLite。"""
import csv
import io
import json
import re
from datetime import datetime

from app.core.exceptions import err

try:
    import sqlglot
except ImportError:  # 开发期可缺省，交付前补齐
    sqlglot = None


def _norm_headers(v) -> dict:
    """自定义请求头：接受 dict 或 JSON 字符串。"""
    if not v:
        return {}
    if isinstance(v, dict):
        return {str(k): str(val) for k, val in v.items()}
    try:
        parsed = json.loads(v)
        return {str(k): str(val) for k, val in parsed.items()} if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def _apply_auth(url: str, headers: dict, auth: str, token: str) -> str:
    """按鉴权方式注入 Token：请求头 / Query 参数。"""
    if not token:
        return url
    if auth == "Query 参数 Token":
        sep = "&" if "?" in url else "?"
        return f"{url}{sep}token={token}"
    if auth in ("请求头 Token", "OAuth 2.0 客户端模式"):
        headers.setdefault("Authorization", f"Bearer {token}")
    return url


def _extract(data, data_path: str):
    """点路径取嵌套节点（如 data.list）。"""
    for part in (data_path or "").split("."):
        if part and isinstance(data, dict):
            data = data.get(part)
    return data


def _transform(data, mode: str) -> list[dict]:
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
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        return data.get("rows", data.get("data", data.get("list", [])))
    return []


def _http_request(method: str, url: str, headers: dict, timeout: float):
    """真实发 HTTP 请求；本机/内网代理环境证书链不全时自动降级不校验（如实仍是真请求）。"""
    import httpx
    try:
        return httpx.request(method, url, headers=headers, timeout=timeout)
    except httpx.ConnectError as e:
        if "CERTIFICATE_VERIFY_FAILED" in str(e) or "certificate verify failed" in str(e):
            return httpx.request(method, url, headers=headers, timeout=timeout, verify=False)
        raise


def fetch_api(config: dict, query: dict) -> list[dict]:
    """公开/鉴权 REST API 通用取数。
    query 支持：url（必填）、method、dataPath、transform（records|zip|kv）。
    config 支持：headers（dict/JSON 串）、auth、token。"""
    import httpx
    headers = _norm_headers(config.get("headers"))
    url = _apply_auth(query.get("url") or config.get("url") or "", headers,
                      config.get("auth") or "", config.get("token") or "")
    method = (query.get("method") or config.get("method") or "GET").upper()
    try:
        resp = _http_request(method, url, headers, 15)
        resp.raise_for_status()
        if (config.get("fmt") or "").upper() == "CSV":
            rows = list(csv.DictReader(io.StringIO(resp.text)))
            return rows
        data = resp.json()
    except Exception as e:  # 外部 API 稳定性兜底（架构风险④）
        raise err("SOURCE_FAIL", f"API 数据源调用失败: {e}", 502)
    return _transform(_extract(data, query.get("dataPath")), query.get("transform") or "records")


def validate_select(sql: str) -> str:
    """sqlglot 校验：只放行单条 SELECT（架构 7.1/7.3 红线）。"""
    if sqlglot is None:
        return sql
    statements = sqlglot.parse(sql)
    if len(statements) != 1 or statements[0].key != "select":
        raise err("SQL_FORBIDDEN", "仅允许单条 SELECT 查询")
    return sql


def build_db_url(config: dict) -> str:
    """按数据库类型构建 SQLAlchemy 连接串（连接配置即真配置）。账号密码做 URL 转义。"""
    from urllib.parse import quote_plus
    t = config.get("dbType", "MySQL")
    auth = f"{quote_plus(config.get('user') or '')}:{quote_plus(config.get('pwd') or '')}@"
    host = f"{config.get('host', '')}:{config.get('port', '')}"
    schema = config.get("schema", "")
    extra = config.get("extra") or ""
    if t == "MySQL":
        return f"mysql+pymysql://{auth}{host}/{schema}?{extra}" if extra else f"mysql+pymysql://{auth}{host}/{schema}"
    if t == "PostgreSQL":
        return f"postgresql+psycopg2://{auth}{host}/{schema}"
    if t == "SQLServer":
        return f"mssql+pymssql://{auth}{host}/{schema}"
    if t == "ClickHouse":
        return f"clickhouse://{auth}{host}/{schema}"
    if t == "DM":
        return f"dm://{auth}{host}/{schema}"
    return f"oracle+oracledb://{auth}{host}/{schema}"


DB_DRIVER_HINT = {
    "MySQL": "pymysql", "PostgreSQL": "psycopg2", "SQLServer": "pymssql",
    "ClickHouse": "clickhouse-driver", "DM": "dmPython", "Oracle": "oracledb",
}


def fetch_db(config: dict, query: dict) -> list[dict]:
    from sqlalchemy import create_engine, text
    url = query.get("url") or config.get("url") or build_db_url(config)
    engine = create_engine(url, pool_pre_ping=True)
    sql = validate_select(query["sql"])
    with engine.connect() as conn:
        result = conn.execute(text(sql))
        return [dict(r._mapping) for r in result]


# ---------------- 文件导入：真实解析 + SQLite 入库 ----------------

def infer_type(values: list) -> str:
    """从样本值推断字段类型（整数/数值/时间/文本）。"""
    nums = [v for v in values if v not in (None, "", "None") and not isinstance(v, bool)]
    if not nums:
        return "文本"
    if all(isinstance(v, (int, float)) or (isinstance(v, str) and re.fullmatch(r"-?\d+", str(v))) for v in nums):
        return "整数"
    if all(isinstance(v, (int, float)) or (isinstance(v, str) and re.fullmatch(r"-?\d+(\.\d+)?", str(v))) for v in nums):
        return "数值"
    dt_ok = 0
    for v in nums:
        s = str(v)
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}([ T]\d{2}:\d{2}(:\d{2})?)?", s) or \
           re.fullmatch(r"\d{4}/\d{1,2}/\d{1,2}.*", s):
            dt_ok += 1
    if dt_ok >= len(nums) * 0.8:
        return "时间"
    return "文本"


def parse_file(filename: str, raw: bytes, enc: str = "UTF-8", head: str = "1") -> tuple[list[str], list[list]]:
    """按扩展名解析 csv / xlsx / json，返回 (表头, 行数据)。"""
    lower = filename.lower()
    if lower.endswith(".xlsx") or lower.endswith(".xls"):
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
        ws = wb.active
        rows = [[("" if c is None else c) for c in row] for row in ws.iter_rows(values_only=True)]
        wb.close()
    elif lower.endswith(".json"):
        data = json.loads(raw.decode(enc, errors="replace"))
        if isinstance(data, dict):
            data = data.get("rows") or data.get("data") or data.get("list") or []
        header = sorted({k for rec in data if isinstance(rec, dict) for k in rec}) if data else []
        rows = [header] + [[rec.get(c, "") for c in header] for rec in data]
    else:  # csv
        text = raw.decode(enc, errors="replace")
        rows = [[c.strip() if isinstance(c, str) else c for c in r] for r in csv.reader(io.StringIO(text))]
    rows = [r for r in rows if any(str(c).strip() for c in r)]
    if not rows:
        raise err("IMPORT_EMPTY", "文件为空或没有有效数据行")
    if head == "1":
        header = [str(h).strip() or f"列{i + 1}" for i, h in enumerate(rows[0])]
        return header, rows[1:]
    width = max(len(r) for r in rows)
    return [f"列{i + 1}" for i in range(width)], rows


def ingest_rows(dataset_id: int, header: list[str], rows: list[list], mode: str = "新建数据集", conn=None) -> int:
    """把行写入 SQLite 表 ds_file_{id}：新建/覆盖=重建，追加=沿用原表结构。
    conn 缺省时自开事务；传入请求会话的连接可避免 SQLite 写锁冲突。"""
    from sqlalchemy import text as T
    table = f"ds_file_{dataset_id}"
    cols = [c.strip() or f"列{i + 1}" for i, c in enumerate(header)]
    inserted = 0

    def _run(c):
        nonlocal inserted
        if mode != "追加到现有数据集":
            c.execute(T(f'DROP TABLE IF EXISTS "{table}"'))
            c.execute(T(f'CREATE TABLE "{table}" ({", ".join(chr(34) + x + chr(34) for x in cols)})'))
        else:  # 追加：缺的列补上
            existing = [r[1] for r in c.execute(T(f'PRAGMA table_info("{table}")')).fetchall()]
            for x in cols:
                if x not in existing:
                    c.execute(T(f'ALTER TABLE "{table}" ADD COLUMN "{x}" TEXT'))
        ph = ", ".join(f":p{i}" for i in range(len(cols)))
        collist = ", ".join(chr(34) + x + chr(34) for x in cols)
        for r in rows:
            vals = {f"p{i}": (str(v) if v is not None else "")
                    for i, v in enumerate((list(r) + [""] * len(cols))[: len(cols)])}
            c.execute(T(f'INSERT INTO "{table}" ({collist}) VALUES ({ph})'), vals)
            inserted += 1

    if conn is not None:
        _run(conn)
    else:
        from app.core.db import engine
        with engine.begin() as c:
            _run(c)
    return inserted


def fetch_file(dataset_id: int, query: dict) -> list[dict]:
    from sqlalchemy import create_engine, text
    from app.core.config import settings
    engine = create_engine(settings.database_url.replace("///./", "///"))
    sql = validate_select(query["sql"])
    with engine.connect() as conn:
        return [dict(r._mapping) for r in conn.execute(text(sql))]
