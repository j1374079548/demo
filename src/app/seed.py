"""建库与演示数据 seed（开发期 create_all，交付前接 Alembic）。"""
from sqlalchemy import select, text

from app.core.db import Base, SessionLocal, engine
from app.core.security import hash_password
from app.modules.datasource.models import Dataset, Source
from app.modules.qa.models import Asset, QaComponent, ScreenComp, ScreenPage
from app.modules.system.models import Org, User, UserOrg

# 演示数据：含 地区部/代表处/国家 三层组织字段（权限方案验证）
DEMO_ROWS = [
    {"地区部": "北区", "代表处": "北京代表处", "国家": "中国", "门区": "东门", "客流量": 3200, "票收入": 88000},
    {"地区部": "北区", "代表处": "北京代表处", "国家": "中国", "门区": "南门", "客流量": 2600, "票收入": 71000},
    {"地区部": "北区", "代表处": "东京代表处", "国家": "日本", "门区": "正门", "客流量": 1800, "票收入": 50000},
    {"地区部": "南区", "代表处": "深圳代表处", "国家": "中国", "门区": "主门", "客流量": 4100, "票收入": 112000},
    {"地区部": "南区", "代表处": "新加坡代表处", "国家": "新加坡", "门区": "海湾门", "客流量": 1500, "票收入": 43000},
]


# 公开 API 演示数据源（全部免密钥；transform: zip=并行数组转长表 / kv=键值转记录）
PUBLIC_API_SOURCES = [
    {"source": {"name": "公共假日 API（Nager.Date）", "config": {"desc": "date.nager.at · 免密钥 · 各国公共假日日历"}},
     "dataset": {"name": "中国公共假日 2026",
                 "query": {"url": "https://date.nager.at/api/v3/PublicHolidays/2026/CN"},
                 "fields": [{"name": "date", "kind": "dim"}, {"name": "localName", "kind": "dim"},
                            {"name": "name", "kind": "dim"}, {"name": "global", "kind": "dim"},
                            {"name": "counties", "kind": "dim"}, {"name": "types", "kind": "dim"}]}},
    {"source": {"name": "天气预报 API（Open-Meteo）", "config": {"desc": "api.open-meteo.com · 免密钥 · 逐时气象数据"}},
     "dataset": {"name": "北京逐时天气（未来3天）",
                 "query": {"url": "https://api.open-meteo.com/v1/forecast?latitude=39.9042&longitude=116.4074"
                                    "&hourly=temperature_2m,relative_humidity_2m,wind_speed_10m"
                                    "&timezone=Asia%2FShanghai&forecast_days=3",
                           "dataPath": "hourly", "transform": "zip"},
                 "fields": [{"name": "time", "kind": "dim"}, {"name": "temperature_2m", "kind": "mes"},
                            {"name": "relative_humidity_2m", "kind": "mes"}, {"name": "wind_speed_10m", "kind": "mes"}]}},
    {"source": {"name": "汇率 API（ExchangeRate-API）", "config": {"desc": "open.er-api.com · 免密钥 · 每日汇率"}},
     "dataset": {"name": "人民币汇率（对全球货币）",
                 "query": {"url": "https://open.er-api.com/v6/latest/CNY", "dataPath": "rates", "transform": "kv"},
                 "fields": [{"name": "key", "kind": "dim"}, {"name": "value", "kind": "mes"}]}},
    {"source": {"name": "GitHub 仓库 API", "config": {"desc": "api.github.com · 搜索接口", "headers": {"User-Agent": "smart-report-demo"}}},
     "dataset": {"name": "GitHub 高星仓库 Top15",
                 "query": {"url": "https://api.github.com/search/repositories?q=stars:%3E100000&sort=stars&order=desc&per_page=15",
                           "dataPath": "items"},
                 "fields": [{"name": "full_name", "kind": "dim"}, {"name": "language", "kind": "dim"},
                            {"name": "stargazers_count", "kind": "mes"}, {"name": "forks_count", "kind": "mes"},
                            {"name": "open_issues_count", "kind": "mes"}]}},
]


# 动效素材（type=effect）：编辑器组件库「动效素材」分组，可拖到画布任意位置
EFFECT_ASSETS = [
    {"name": "流光边框", "deco": "glowborder", "value": "", "w": 420, "h": 240},
    {"name": "数字翻牌", "deco": "flipnum", "value": "8642918", "w": 420, "h": 110},
    {"name": "数字滚动", "deco": "countup", "value": "32768", "w": 320, "h": 140},
]


def seed_effect_assets(db) -> list[int]:
    """幂等注册动效素材（按名称去重）。"""
    from sqlalchemy import select
    existing = {a.name for a in db.scalars(select(Asset)).all()}
    ids = []
    for it in EFFECT_ASSETS:
        if it["name"] in existing:
            continue
        a = Asset(name=it["name"], type="effect",
                  config={"deco": it["deco"], "value": it["value"], "w": it["w"], "h": it["h"]})
        db.add(a)
        ids.append(a.name)
    db.commit()
    return ids


def seed_public_apis(db) -> list[int]:
    """幂等注册公开 API 数据源（按数据源名跳过），返回新建数据集 id 列表。"""
    ids = []
    for spec in PUBLIC_API_SOURCES:
        if db.scalar(select(Source).where(Source.name == spec["source"]["name"])):
            continue
        s = Source(tenant_id=1, type="api", **spec["source"])
        db.add(s); db.flush()
        d = Dataset(tenant_id=1, source_id=s.id, **spec["dataset"])
        db.add(d); db.flush()
        ids.append(d.id)
    db.commit()
    return ids


def _migrate() -> None:
    """轻量迁移：create_all 不会给已有表补新列，这里手工补。"""
    from sqlalchemy import inspect, text
    insp = inspect(engine)
    cols = [c["name"] for c in insp.get_columns("ds_dataset")]
    with engine.begin() as conn:
        if "group_id" not in cols:
            conn.execute(text("ALTER TABLE ds_dataset ADD COLUMN group_id INTEGER"))
        if "last_fetch_ok" not in cols:
            conn.execute(text("ALTER TABLE ds_dataset ADD COLUMN last_fetch_ok BOOLEAN"))
            conn.execute(text("ALTER TABLE ds_dataset ADD COLUMN last_fetch_at VARCHAR(32)"))
            conn.execute(text("ALTER TABLE ds_dataset ADD COLUMN last_fetch_msg VARCHAR(256)"))


def init_db() -> None:
    Base.metadata.create_all(engine)
    _migrate()
    with SessionLocal() as db:
        if not db.scalar(select(User).limit(1)):
            pass  # 全新库，继续完整初始化
        seed_effect_assets(db)
        if db.scalar(select(User).limit(1)):
            return  # 已初始化（动效素材已补齐）
        # 组织树
        region_a = Org(level=1, name="北区"); region_b = Org(level=1, name="南区")
        db.add_all([region_a, region_b]); db.flush()
        oa1 = Org(level=2, name="北京代表处", parent_id=region_a.id); oa2 = Org(level=2, name="东京代表处", parent_id=region_a.id)
        ob1 = Org(level=2, name="深圳代表处", parent_id=region_b.id); ob2 = Org(level=2, name="新加坡代表处", parent_id=region_b.id)
        db.add_all([oa1, oa2, ob1, ob2]); db.flush()
        c1 = Org(level=3, name="中国", parent_id=oa1.id); c2 = Org(level=3, name="日本", parent_id=oa2.id)
        c3 = Org(level=3, name="中国", parent_id=ob1.id); c4 = Org(level=3, name="新加坡", parent_id=ob2.id)
        db.add_all([c1, c2, c3, c4]); db.flush()
        for o in db.scalars(select(Org)).all():
            o.path = f"/{o.parent_id}/{o.id}" if o.parent_id else f"/{o.id}"
        # 用户
        admin = User(username="admin", password=hash_password("admin123"), display_name="管理员", role="admin")
        wang = User(username="wang", password=hash_password("wang123"), display_name="北区经理", role="viewer")
        li = User(username="li", password=hash_password("li123"), display_name="北京代表", role="viewer")
        db.add_all([admin, wang, li]); db.flush()
        db.add_all([UserOrg(user_id=wang.id, org_id=region_a.id), UserOrg(user_id=li.id, org_id=oa1.id)])
        # 演示数据源与数据集（file 类型：内存演示表）
        src = Source(name="园区客流演示库", type="file", config={})
        db.add(src); db.flush()
        d = Dataset(source_id=src.id, name="各门区客流",
                    query={"sql": "SELECT * FROM demo_flow"}, fields=[{"name": k, "kind": "dim"} for k in
                    ["地区部", "代表处", "国家", "门区"]] + [{"name": "客流量", "kind": "mes"}, {"name": "票收入", "kind": "mes"}],
                    org_dim_mapping={"region": "地区部", "office": "代表处", "country": "国家"})
        db.add(d); db.flush()
        # 第二个演示数据集（与首个共享维度「代表处」「门区」，用于多表关联/多条件关联演示）
        d2 = Dataset(source_id=src.id, name="票务核对明细",
                     query={"sql": "SELECT * FROM demo_flow"},
                     fields=[{"name": "代表处", "kind": "dim"}, {"name": "门区", "kind": "dim"}, {"name": "票种", "kind": "dim"},
                             {"name": "票收入", "kind": "mes"}, {"name": "客流量", "kind": "mes"}])
        db.add(d2); db.flush()
        # 演示表（SQLite 主库内，file 连接器直接查）
        cols = list(DEMO_ROWS[0].keys())
        conn = db.connection()
        conn.execute(text(f'CREATE TABLE IF NOT EXISTS demo_flow ({", ".join(f"\"{c}\"" for c in cols)})'))
        existing = conn.execute(text("SELECT COUNT(*) FROM demo_flow")).scalar()
        if not existing:
            for r in DEMO_ROWS:
                vals = ", ".join(f"'{r[c]}'" if isinstance(r[c], str) else str(r[c]) for c in cols)
                conn.execute(text(f"INSERT INTO demo_flow VALUES ({vals})"))
        # 组件与报告
        comp = QaComponent(name="各门区客流量", type="bar", dataset_id=d.id,
                           config={"dim": "门区", "mes": "客流量", "agg": "sum"})
        comp2 = QaComponent(name="客流总量", type="metric", dataset_id=d.id,
                            config={"mes": "客流量", "agg": "sum"})
        db.add_all([comp, comp2]); db.flush()
        page = ScreenPage(name="园区客流监控大屏", canvas={"width": 1600, "height": 900, "bg": "#0b1e3d"})
        db.add(page); db.flush()
        db.add_all([ScreenComp(page_id=page.id, instance_type="qa", ref_id=comp.id,
                               config={"x": 80, "y": 120, "w": 700, "h": 420, "title": "各门区客流量"}),
                    ScreenComp(page_id=page.id, instance_type="qa", ref_id=comp2.id,
                               config={"x": 80, "y": 20, "w": 320, "h": 80, "title": "客流总量"})])
        db.add(Asset(name="科技蓝背景", type="background", config={"css": "linear-gradient(135deg,#0b1e3d,#123a5e)"}))
        seed_public_apis(db)  # 公开 API 演示数据源
        db.commit()
