#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""10858「青禾食堂」连锁门店月度损益（P&L）看板 —— 输入素材生成器（唯一真源）。

用法：
    python3 02_inputs/tools/gen_inputs.py            # 写 scene.json / data.json / data.csv / palette.json / data.js
    python3 02_inputs/tools/gen_inputs.py --frames   # 另用 Playwright 截 4 张参照图（需 chromium）
全部数值由固定种子 random.Random(1085801) 生成，**合成数据，非真实财务数据**；
不依赖任何外部素材、网络或真实客户数据。改设计稿 = 改本文件 → 重跑，不会出现三处不一致。
"""
import argparse
import csv
import json
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
INPUTS = os.path.dirname(HERE)
PKG = os.path.dirname(INPUTS)
REF = os.path.join(PKG, "03_reference")

SEED = 1085801
DATA_NOTE = "合成数据，非真实财务数据"

PALETTE = {
    "cream": "#fdf8f0", "card": "#ffffff", "line": "#e8dfd2", "ink": "#332a22",
    "muted": "#7d6f60", "revenue": "#3a7ca5", "cost": "#d9694a", "gross": "#3f9a6d",
    "opex": "#b4744a", "margin": "#7b5ea7", "budget": "#c9a227", "budget_over": "#2f8f5b",
    "rent": "#8a6f4d", "labor": "#3a7ca5", "utility": "#5aa6a0", "marketing": "#d9a05b",
}
OPEX_ITEMS = [
    {"key": "rent", "name": "房租", "color": "rent"},
    {"key": "labor", "name": "人力", "color": "labor"},
    {"key": "utility", "name": "水电", "color": "utility"},
    {"key": "marketing", "name": "营销", "color": "marketing"},
]
MONTHS = ["2026-%02d" % m for m in range(1, 13)]
SEASON = [0.94, 0.86, 0.97, 1.00, 1.03, 1.06, 1.10, 1.08, 1.02, 0.99, 1.03, 1.14]

# 门店台账（虚构）：base=月均收入基准，cost_rate=营业成本率，budget_factor=预算松紧
STORES = [
    {"id": "S01", "name": "望江路店", "city": "合肥", "base": 620000, "cost_rate": 0.58,
     "rent": 78000, "labor_rate": 0.120, "budget_factor": 0.98, "seats": 96},
    {"id": "S02", "name": "经三路店", "city": "合肥", "base": 480000, "cost_rate": 0.61,
     "rent": 62000, "labor_rate": 0.130, "budget_factor": 1.04, "seats": 72},
    {"id": "S03", "name": "文华路店", "city": "合肥", "base": 390000, "cost_rate": 0.62,
     "rent": 52000, "labor_rate": 0.138, "budget_factor": 1.09, "seats": 60},
    {"id": "S04", "name": "金桥店", "city": "合肥", "base": 540000, "cost_rate": 0.59,
     "rent": 68000, "labor_rate": 0.125, "budget_factor": 0.96, "seats": 84},
    {"id": "S05", "name": "花园路店", "city": "合肥", "base": 300000, "cost_rate": 0.64,
     "rent": 41000, "labor_rate": 0.145, "budget_factor": 1.06, "seats": 48},
    {"id": "S06", "name": "滨河店", "city": "合肥", "base": 430000, "cost_rate": 0.60,
     "rent": 55000, "labor_rate": 0.132, "budget_factor": 1.01, "seats": 66},
]

RANGES = {
    "6m": {"label": "近 6 个月", "months": MONTHS[-6:]},
    "12m": {"label": "近 12 个月", "months": MONTHS[:]},
}

RULES = {
    "currency": "人民币元（整数元）",
    "gross": "gross = revenue - cost",
    "gross_margin_pct": "gross_margin_pct = (revenue - cost) / revenue * 100  # 口径：不含费用；费用不摊进毛利",
    "opex_total": "opex_total = rent + labor + utility + marketing",
    "operating_profit": "op = gross - opex_total",
    "operating_margin_pct": "operating_margin_pct = op / revenue * 100",
    "budget_rate_pct": "budget_rate_pct = revenue / budget * 100  # 单位是 %，实际/预算",
    "round_money": "金额四舍五入到整数元，显示千分位 ¥1,234,567",
    "round_pct": "所有比率保留 1 位小数（四舍五入），显示如 38.4%",
    "waterfall_bars": ["营业收入", "营业成本", "毛利", "费用合计", "经营利润"],
    "sort_rule": "明细表默认按 收入 降序；首次点数值列→降序、首次点文本列→升序；再点同列反向",
    "range_default": "6m",
    "store_default": "all",
}

WATERFALL = [
    {"key": "revenue", "label": "营业收入", "sign": 1},
    {"key": "cost", "label": "营业成本", "sign": -1},
    {"key": "gross", "label": "毛利", "sign": 1},
    {"key": "opex", "label": "费用合计", "sign": -1},
    {"key": "op", "label": "经营利润", "sign": 1},
]


def gen_records():
    rng = random.Random(SEED)
    recs = []
    for s in STORES:
        for mi, month in enumerate(MONTHS):
            rev = s["base"] * SEASON[mi] * (1 + rng.uniform(-0.035, 0.035))
            rev = int(round(rev / 10.0) * 10)
            cost = int(round(rev * s["cost_rate"] * (1 + rng.uniform(-0.02, 0.02))))
            budget = int(round(s["base"] * SEASON[mi] * s["budget_factor"] * (1 + rng.uniform(-0.01, 0.01))))
            rent = int(round(s["rent"] * (1.03 if mi >= 6 else 1.0)))
            labor = int(round(rev * s["labor_rate"] * (1 + rng.uniform(-0.04, 0.04))))
            util = int(round(rev * 0.019 * (1.12 if mi in (6, 7) else 1.0) * (1 + rng.uniform(-0.05, 0.05))))
            mkt = int(round(s["base"] * 0.016 * (1 + rng.uniform(-0.25, 0.25))))
            recs.append({"store": s["id"], "month": month, "revenue": rev, "cost": cost,
                         "budget": budget,
                         "opex": {"rent": rent, "labor": labor, "utility": util, "marketing": mkt}})
    return recs


def r1(x):
    """1 位小数、四舍五入（正数）。"""
    from decimal import Decimal, ROUND_HALF_UP
    return float(Decimal(repr(x)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def agg(recs, store, months):
    ms = set(months)
    rows = [r for r in recs if r["month"] in ms and (store == "all" or r["store"] == store)]
    rev = sum(r["revenue"] for r in rows)
    cost = sum(r["cost"] for r in rows)
    budget = sum(r["budget"] for r in rows)
    opex = {it["key"]: sum(r["opex"][it["key"]] for r in rows) for it in OPEX_ITEMS}
    opex_total = sum(opex.values())
    gross = rev - cost
    op = gross - opex_total
    return {
        "store": store, "months": len(months), "revenue": rev, "cost": cost, "budget": budget,
        "gross": gross, "gross_margin_pct": r1(gross / rev * 100) if rev else 0.0,
        "opex": opex, "opex_total": opex_total,
        "op": op, "operating_margin_pct": r1(op / rev * 100) if rev else 0.0,
        "budget_rate_pct": r1(rev / budget * 100) if budget else 0.0,
    }


def build_expect(recs):
    """关键判读点（设计稿与 rubric 的对照表；参考实现必须逐条对上）。"""
    e = {}
    e["default_6m_all"] = agg(recs, "all", RANGES["6m"]["months"])
    e["full_12m_all"] = agg(recs, "all", RANGES["12m"]["months"])
    e["s03_6m"] = agg(recs, "S03", RANGES["6m"]["months"])
    e["s05_6m"] = agg(recs, "S05", RANGES["6m"]["months"])
    e["monthly_margin_6m_all"] = {}
    for m in RANGES["6m"]["months"]:
        a = agg(recs, "all", [m])
        e["monthly_margin_6m_all"][m] = a["gross_margin_pct"]
    return e


def build_scene(recs):
    return {
        "schema": "clawhunt.b1.pnl-dashboard/1",
        "task_id": 10858,
        "title": "青禾食堂 · 连锁门店月度损益（P&L）看板（B1 Visual Coding · 财务报表 · 中等）",
        "data_note": DATA_NOTE,
        "brand": "青禾食堂（虚构连锁快餐品牌）",
        "months": MONTHS,
        "ranges": RANGES,
        "stores": [{"id": s["id"], "name": s["name"], "city": s["city"], "seats": s["seats"]} for s in STORES],
        "opex": {"items": OPEX_ITEMS, "total_rule": RULES["opex_total"]},
        "records": recs,
        "rules": RULES,
        "waterfall": WATERFALL,
        "palette": PALETTE,
        "canvas": {"w": 1440, "h": 900},
        "expect": build_expect(recs),
    }


def write_all():
    recs = gen_records()
    scene = build_scene(recs)
    with open(os.path.join(INPUTS, "scene.json"), "w", encoding="utf-8") as fh:
        json.dump(scene, fh, ensure_ascii=False, indent=2)
    with open(os.path.join(INPUTS, "data.json"), "w", encoding="utf-8") as fh:
        json.dump({"note": DATA_NOTE, "months": MONTHS, "stores": scene["stores"],
                   "columns": ["store", "month", "revenue", "cost", "budget",
                               "rent", "labor", "utility", "marketing"],
                   "rows": recs}, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(INPUTS, "data.csv"), "w", encoding="utf-8", newline="") as fh:
        fh.write("# %s —— 由 02_inputs/tools/gen_inputs.py 固定种子(%d)生成\n" % (DATA_NOTE, SEED))
        w = csv.writer(fh)
        w.writerow(["月份", "门店编号", "门店名称", "营业收入", "营业成本", "预算收入",
                    "房租", "人力", "水电", "营销"])
        name = {s["id"]: s["name"] for s in STORES}
        for r in recs:
            w.writerow([r["month"], r["store"], name[r["store"]], r["revenue"], r["cost"],
                        r["budget"], r["opex"]["rent"], r["opex"]["labor"],
                        r["opex"]["utility"], r["opex"]["marketing"]])
    with open(os.path.join(INPUTS, "palette.json"), "w", encoding="utf-8") as fh:
        json.dump({"task_id": 10858, "note": "配套 scene.json 的色板（明亮暖调，非暗色）",
                   "palette": PALETTE, "opex_colors": {it["key"]: PALETTE[it["color"]]
                                                       for it in OPEX_ITEMS}},
                  fh, ensure_ascii=False, indent=2)
    js = ("// 由 02_inputs/tools/gen_inputs.py 生成，勿手改（真源 = 02_inputs/scene.json）\n"
          "// %s\n" % DATA_NOTE +
          "window.__SCENE = " + json.dumps(scene, ensure_ascii=False, indent=1) + ";\n")
    os.makedirs(os.path.join(REF, "src"), exist_ok=True)
    with open(os.path.join(REF, "src", "data.js"), "w", encoding="utf-8") as fh:
        fh.write(js)

    d = scene["expect"]["default_6m_all"]
    ops = [agg(recs, "all", [m])["operating_margin_pct"] for m in MONTHS]
    neg = [s["id"] for s in STORES if agg(recs, s["id"], MONTHS)["op"] <= 0]
    print("records=%d stores=%d months=%d opex_items=%d" % (len(recs), len(STORES), len(MONTHS), len(OPEX_ITEMS)))
    print("default_6m_all: revenue=%d cost=%d gross=%d margin=%.1f%% opex=%d op=%d budgetRate=%.1f%%"
          % (d["revenue"], d["cost"], d["gross"], d["gross_margin_pct"], d["opex_total"],
             d["op"], d["budget_rate_pct"]))
    print("store_budget_rates_6m=%s" % {s["id"]: agg(recs, s["id"], RANGES["6m"]["months"])["budget_rate_pct"]
                                        for s in STORES})
    print("monthly_operating_margin=%s" % ops)
    print("negative_operating_profit_stores=%s" % (neg or "none"))


def frames():
    from playwright.sync_api import sync_playwright
    out_dir = os.path.join(INPUTS, "参考图")
    os.makedirs(out_dir, exist_ok=True)
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        pg = br.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        pg.goto("file://" + os.path.join(REF, "index.html"))
        pg.wait_for_function("() => window.Dashboard && window.Dashboard.ready === true")
        pg.wait_for_timeout(250)
        pg.screenshot(path=os.path.join(out_dir, "01_总览_近6月_全部门店.png"), full_page=True)
        pg.select_option('[data-testid="store-filter"]', "S03")
        pg.wait_for_timeout(150)
        pg.screenshot(path=os.path.join(out_dir, "02_门店筛选_文华路店_近6月.png"), full_page=True)
        pg.select_option('[data-testid="store-filter"]', "all")
        pg.click('[data-testid="range-12m"]')
        pg.wait_for_timeout(150)
        pg.screenshot(path=os.path.join(out_dir, "03_近12月_全部门店.png"), full_page=True)
        pg.click('[data-testid="range-6m"]')
        pg.wait_for_timeout(120)
        bar = pg.locator('[data-chart="waterfall"] .wf-bar').first
        bar.hover()
        pg.wait_for_timeout(150)
        pg.screenshot(path=os.path.join(out_dir, "04_hover_瀑布提示.png"))
        pg.mouse.move(5, 5)
        br.close()
    print("frames ->", out_dir)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", action="store_true")
    a = ap.parse_args()
    write_all()
    if a.frames:
        frames()
