"""端到端验证：真实 API 测试 / DB 测试 / 文件导入链路（用应用内部 create_token 签发凭据）。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from app.core.security import create_token  # noqa: E402

import httpx

B = "http://127.0.0.1:8100"
H = {"Authorization": "Bearer " + create_token(1, 1)}

with httpx.Client(base_url=B, headers=H, timeout=30) as c:
    print("== health:", c.get("/api/health").json())

    # 1) 真实 API 测试：公开接口（GitHub）
    r = c.post("/api/datasource/test/api", json={
        "url": "https://api.github.com/repos/vuejs/core", "method": "GET", "fmt": "JSON", "path": ""})
    print("== test api ok-case:", r.status_code, r.json())

    # 2) 真实 API 测试：错误地址（应如实返回失败）
    r = c.post("/api/datasource/test/api", json={
        "url": "https://127.0.0.1:9/api/x", "method": "GET", "fmt": "JSON", "path": ""})
    print("== test api fail-case:", r.json().get("ok"), str(r.json().get("error"))[:60])

    # 3) 真实 DB 测试：连一个不存在的 MySQL（应如实失败）
    r = c.post("/api/datasource/test/db", json={
        "dbType": "MySQL", "host": "127.0.0.1", "port": "3307", "schema": "x", "user": "u", "pwd": "p"})
    print("== test db fail-case:", r.json().get("ok"), str(r.json().get("error"))[:80])

    # 4) 文件导入：构造真实 CSV → parse → commit → fetch
    csv = "\n".join([", ".join(["ticket_no", "gate", "price", "enter_time"]),
                     "T001, 东门, 10.5, 2026-12-26 09:14",
                     "T002, 西门, 20.0, 2026-12-26 10:02",
                     "T003, 东门, 10.5, 2026-12-26 11:40",
                     "T001, 东门, 10.5, 2026-12-26 09:14"])  # T001 重复，测去重
    r = c.post("/api/datasource/import/parse?enc=UTF-8&head=1",
               files={"file": ("demo_import.csv", csv.encode("utf-8"), "text/csv")})
    p = r.json()
    print("== parse:", p.get("fileName"), "rows:", p.get("rowCount"), "fields:", [(f["name"], f["type"]) for f in p.get("fields", [])])
    print("   sample0:", p.get("sample", [{}])[0])

    r = c.post("/api/datasource/import/commit", json={
        "stagedId": p["stagedId"], "name": "导入测试数据集", "mode": "新建数据集",
        "dedup": "按第一列", "enc": "UTF-8", "head": "1"})
    commit = r.json()
    print("== commit:", commit)

    ds_id = commit.get("datasetId")
    r = c.post("/api/datasource/data/fetch", json={"datasetId": ds_id})
    rows = r.json().get("rows", [])
    print("== fetch rows:", len(rows), "first:", rows[0] if rows else None)

    # 5) 数据集列表：真实状态字段
    r = c.get("/api/datasource/datasets")
    me = next(d for d in r.json() if d["id"] == ds_id)
    print("== status fields:", me["lastFetchOk"], me["lastFetchAt"], me["lastFetchMsg"])

    # 6) 清理测试数据集
    r = c.delete(f"/api/datasource/datasets/{ds_id}")
    print("== cleanup:", r.json())
