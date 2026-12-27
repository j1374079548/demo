"""charting：问答组件 config → ECharts option（可序列化，AI schema 冻结对象）。"""
from app.core.exceptions import err

AGGS = {"sum": sum, "avg": lambda xs: sum(xs) / len(xs) if xs else 0,
        "max": max, "min": min, "count": len}


def aggregate(rows: list[dict], config: dict) -> tuple[list, list]:
    """按维度分组聚合。config: {dim, mes, agg}。"""
    agg = AGGS.get(config.get("agg", "sum"), sum)
    dim, mes = config.get("dim"), config.get("mes")
    groups: dict = {}
    for r in rows:
        groups.setdefault(str(r.get(dim, "-")), []).append(r)
    cats, vals = [], []
    for k in sorted(groups):
        cats.append(k)
        if mes:
            nums = [float(r.get(mes) or 0) for r in groups[k]]
            vals.append(round(agg(nums), 2) if nums else 0)
        else:
            vals.append(len(groups[k]))
    return cats, vals


def build_option(ctype: str, config: dict, rows: list[dict]) -> dict:
    cats, vals = aggregate(rows, config)
    base = {"tooltip": {"trigger": "axis"}, "grid": {"left": 40, "right": 16, "top": 30, "bottom": 28}}
    if ctype == "metric":
        total = vals[-1] if vals else 0
        return {"type": "metric", "value": total, "name": config.get("mes") or "指标"}
    if ctype == "line":
        return {**base, "type": "line", "xAxis": {"type": "category", "data": cats},
                "yAxis": {"type": "value"}, "series": [{"type": "line", "data": vals, "smooth": True}]}
    if ctype == "bar":
        return {**base, "type": "bar", "xAxis": {"type": "category", "data": cats},
                "yAxis": {"type": "value"}, "series": [{"type": "bar", "data": vals}]}
    if ctype == "pie":
        return {"type": "pie", "series": [{"type": "pie", "data": [{"name": c, "value": v} for c, v in zip(cats, vals)]}]}
    if ctype == "table":
        cols = [f.get("name") for f in (config.get("fields") or [])][:8]
        if not cols and rows:
            cols = list(rows[0].keys())[:8]
        return {"type": "table", "columns": cols, "rows": [{c: r.get(c) for c in cols} for r in rows[:50]]}
    raise err("CHART_TYPE", f"不支持的图表类型 {ctype}")
