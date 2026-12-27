# -*- coding: utf-8 -*-
"""后端冒烟测试：登录→数据源→数据集→组件→报告→发布→权限隔离 全链路（架构 P1 闭环）。"""
import json
import httpx

BASE = "http://127.0.0.1:8100"
results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))


c = httpx.Client(timeout=15)

# 1 健康
r = c.get(f"{BASE}/api/health")
check("health", r.status_code == 200, r.text[:80])

# 2 登录三种角色
tokens = {}
for u, p in [("admin", "admin123"), ("wang", "wang123"), ("li", "li123")]:
    r = c.post(f"{BASE}/api/system/auth/login", json={"username": u, "password": p})
    check(f"login:{u}", r.status_code == 200, r.text[:80])
    tokens[u] = r.json().get("token", "")

H = lambda u: {"Authorization": f"Bearer {tokens[u]}"}

# 3 组织树与缓存后端
r = c.get(f"{BASE}/api/system/orgs", headers=H("admin"))
check("orgs", r.status_code == 200 and len(r.json()) >= 9, f"orgs={len(r.json())}")

# 4 数据集与组件
r = c.get(f"{BASE}/api/datasource/datasets", headers=H("admin"))
dss = r.json()
check("datasets", len(dss) >= 1, str(dss)[:60])
ds_id = dss[0]["id"]

r = c.get(f"{BASE}/api/qa/components", headers=H("admin"))
comps = r.json()
check("components", len(comps) >= 2, str(comps)[:60])
bar_comp = next((x for x in comps if x["type"] == "bar"), None)
metric_comp = next((x for x in comps if x["type"] == "metric"), None)

# 5 admin 渲染：全部 5 行数据
r = c.post(f"{BASE}/api/qa/components/{bar_comp['id']}/render", headers=H("admin"), json={})
opt = r.json().get("option", {})
check("render:admin", r.status_code == 200 and r.json().get("rowCount") == 5,
      f"rows={r.json().get('rowCount')} cats={opt.get('xAxis', {}).get('data')}")

# 6 权限隔离：wang(北区=北京+东京代表处) / li(北京代表处)
r = c.post(f"{BASE}/api/qa/components/{bar_comp['id']}/render", headers=H("wang"), json={})
w_rows = r.json().get("rowCount")
w_cats = r.json().get("option", {}).get("xAxis", {}).get("data", [])
check("scope:wang", r.status_code == 200 and w_rows == 3, f"rows={w_rows} cats={w_cats}")  # 北区3行

r = c.post(f"{BASE}/api/qa/components/{bar_comp['id']}/render", headers=H("li"), json={})
l_rows = r.json().get("rowCount")
l_cats = r.json().get("option", {}).get("xAxis", {}).get("data", [])
check("scope:li", r.status_code == 200 and l_rows == 2, f"rows={l_rows} cats={l_cats}")  # 北京2行

# 7 指标卡（每个人总数不同）
r = c.post(f"{BASE}/api/qa/components/{metric_comp['id']}/render", headers=H("admin"), json={})
check("metric:admin", r.json()["option"]["value"] == 13200, str(r.json()["option"]))
r = c.post(f"{BASE}/api/qa/components/{metric_comp['id']}/render", headers=H("wang"), json={})
check("metric:wang", r.json()["option"]["value"] == 7600, str(r.json()["option"]))  # 3200+2600+1800

# 8 新建报告→加组件→发布→快照
r = c.post(f"{BASE}/api/pages", headers=H("admin"), json={"name": "冒烟测试大屏"})
pid = r.json()["id"]
comps_all = c.get(f"{BASE}/api/qa/components", headers=H("admin")).json()
r = c.put(f"{BASE}/api/pages/{pid}", headers=H("admin"),
          json={"comps": [{"instanceType": "qa", "refId": bar_comp["id"],
                           "config": {"x": 60, "y": 80, "w": 640, "h": 400, "title": "各门区客流"}}]})
check("page:update", r.status_code == 200, r.text[:80])
r = c.post(f"{BASE}/api/pages/{pid}/publish", headers=H("admin"))
check("publish", r.status_code == 200 and r.json()["version"] == 1, r.text[:80])
r = c.get(f"{BASE}/api/pages/{pid}/snapshot", headers=H("wang"))
check("snapshot", r.status_code == 200 and r.json().get("comps"), r.text[:80])

# 9 sqlglot 防注入：db 数据集 DDL 应被拒
r = c.post(f"{BASE}/api/datasource/sources", headers=H("admin"),
           json={"name": "元库直连", "type": "db", "config": {}})
src_id = r.json()["id"]
r = c.post(f"{BASE}/api/datasource/datasets", headers=H("admin"),
           json={"sourceId": src_id, "name": "注入测试",
                 "query": {"sql": "DROP TABLE demo_flow",
                           "url": "sqlite:///./smart_report.db"}})
ds_bad = r.json()["id"]
r = c.post(f"{BASE}/api/datasource/data/fetch", headers=H("admin"),
           json={"datasetId": ds_bad, "params": {}})
check("sqlguard", r.status_code == 400, r.text[:80])

# 10 前端未构建时根路径提示
r = c.get(f"{BASE}/")
check("root:api-only", r.status_code == 200 and "hint" in r.json(), r.text[:60])

fails = [x for x in results if not x[1]]
for name, ok, detail in results:
    print(("PASS " if ok else "FAIL ") + name + ("  | " + detail if detail and not ok else ""))
print(f"\nSUMMARY: {len(results) - len(fails)}/{len(results)} passed")
if fails:
    raise SystemExit(1)
