#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""10858 青禾食堂 · 门店月度损益看板 —— 参考成品验收器（32 条具名断言）

分组：V 视觉 6 条 / F 功能 8 条 / Q 定量 18 条。
真跑：本地 http.server（127.0.0.1 随机端口）起 03_reference，Chromium headless 1440×900，
真截图取像素（色数/亮度），真悬停取 tooltip，逐条与 02_inputs/scene.json 独立复算值对拍。

用法：
    python3 04_rubric/check_reference.py            # 跑全部断言，写 evidence/verify_reference.{txt,json}
    python3 04_rubric/check_reference.py --shots    # 顺便重拍 evidence/shots/*.png

退出码：0 = 全部通过；1 = 有断言失败；2 = 环境缺失（Playwright/Chromium 不可用，不伪造结果）。
"""
import argparse
import json
import os
import re
import sys
import threading
import time
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # .../pkg
REF_DIR = os.path.join(ROOT, "03_reference")
EVID = os.path.join(ROOT, "evidence")
SCENE = json.load(open(os.path.join(ROOT, "02_inputs", "scene.json"), encoding="utf-8"))

VIEW_W, VIEW_H = 1440, 900
RESULTS = []


# --------------------------------------------------------------------------- #
# 真源复算（与前端独立：同一份 scene.json，Python 侧重新算一遍再对拍）
# --------------------------------------------------------------------------- #
def r1(x):
    return float(Decimal(str(x)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def agg(store, months):
    ms = set(months)
    opex = {it["key"]: 0 for it in SCENE["opex"]["items"]}
    rev = cost = budget = 0
    for r in SCENE["records"]:
        if r["month"] not in ms:
            continue
        if store != "all" and r["store"] != store:
            continue
        rev += r["revenue"]
        cost += r["cost"]
        budget += r["budget"]
        for k in opex:
            opex[k] += r["opex"][k]
    opex_total = sum(opex.values())
    gross = rev - cost
    op = gross - opex_total
    return {
        "revenue": rev, "cost": cost, "budget": budget, "gross": gross,
        "margin_pct": gross / rev * 100, "opex": opex, "opex_total": opex_total,
        "op": op, "op_margin_pct": op / rev * 100, "budget_rate_pct": rev / budget * 100,
    }


def months_of(key):
    return SCENE["ranges"][key]["months"]


def store_name(sid):
    for s in SCENE["stores"]:
        if s["id"] == sid:
            return s["name"]
    return sid


# --------------------------------------------------------------------------- #
# 断言登记
# --------------------------------------------------------------------------- #
def check(aid, group, desc, ok, detail=""):
    RESULTS.append({"id": aid, "group": group, "desc": desc, "ok": bool(ok), "detail": str(detail)[:400]})
    print("[%s] %-4s %s%s" % ("PASS" if ok else "FAIL", aid, desc, "" if ok else "  << " + str(detail)[:300]), flush=True)


def close(a, b, tol):
    return abs(float(a) - float(b)) <= tol


# --------------------------------------------------------------------------- #
# 服务参考实现
# --------------------------------------------------------------------------- #
class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    handler = partial(QuietHandler, directory=REF_DIR)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, "http://127.0.0.1:%d/index.html" % srv.server_address[1]


JS_KPI = """(k) => { const e = document.querySelector('[data-testid="kpi-'+k+'"]');
  if (!e) return null; const v = e.querySelector('.kpi-value');
  return {value: e.dataset.value === undefined ? null : parseFloat(e.dataset.value), text: v ? v.textContent.trim() : ''}; }"""
JS_WF = """() => [...document.querySelectorAll('[data-chart="waterfall"] .wf-bar')].map(e => ({
  key: e.dataset.key, value: parseFloat(e.dataset.value), start: parseFloat(e.dataset.start), end: parseFloat(e.dataset.end),
  tip: e.dataset.tip || ''}))"""
JS_PTS = """() => [...document.querySelectorAll('[data-chart="margin-line"] circle.pt')].map(e => ({
  month: e.dataset.month, value: parseFloat(e.dataset.value), cx: parseFloat(e.getAttribute('cx')), tip: e.dataset.tip || ''}))"""
JS_SEGS = """() => [...document.querySelectorAll('[data-chart="expense-stack"] rect.st-seg')].map(e => ({
  month: e.dataset.month, item: e.dataset.item, value: parseFloat(e.dataset.value)}))"""
JS_BROW = """() => [...document.querySelectorAll('.brow')].map(e => ({
  store: e.dataset.store, rate: parseFloat(e.dataset.rate), width: parseFloat(e.dataset.width),
  active: e.dataset.active, text: e.textContent.replace(/\\s+/g, ' ').trim()}))"""
JS_ROWS = """() => [...document.querySelectorAll('tbody tr')].map(tr => ({
  store: tr.dataset.store,
  cells: [...tr.querySelectorAll('td')].map(td => ({
    col: td.dataset.col, value: td.dataset.value === undefined ? null : parseFloat(td.dataset.value),
    text: td.textContent.replace(/\\s+/g, ' ').trim()}))}))"""
JS_TH = """() => [...document.querySelectorAll('thead th')].map(th => ({col: th.dataset.col, sort: th.getAttribute('aria-sort'),
  text: th.textContent.trim()}))"""
JS_TIP = """() => { const t = document.querySelector('[data-testid="tooltip"]');
  if (!t) return {exists: false}; const cs = getComputedStyle(t);
  const r = t.getBoundingClientRect();
  return {exists: true, visible: cs.display !== 'none' && cs.visibility !== 'hidden' && parseFloat(cs.opacity) > 0.05,
    text: t.textContent.trim(), rect: [r.left, r.top, r.width, r.height]}; }"""


def reset(pg):
    """回到默认视图（近 6 个月 / 全部门店 / 按收入降序）。"""
    pg.evaluate("() => { window.Dashboard.setStore('all'); window.Dashboard.setRange('6m'); window.Dashboard.sortBy('revenue', 'desc'); }")
    pg.wait_for_timeout(60)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", action="store_true", help="重拍 evidence/shots/*.png")
    args = ap.parse_args()
    os.makedirs(EVID, exist_ok=True)
    stamp = datetime.now().astimezone().isoformat(timespec="seconds")
    print("10858 门店月度损益看板 · 参考成品验收  %s" % stamp)
    print("ref = %s" % REF_DIR)

    try:
        from playwright.sync_api import sync_playwright
        from PIL import Image, ImageStat
    except Exception as e:  # 环境缺失必须如实报告，不许伪造
        print("DEGRADED: 缺少 playwright/Pillow，无法真跑：%r" % (e,))
        with open(os.path.join(EVID, "verify_reference.txt"), "w", encoding="utf-8") as f:
            f.write("date=%s\nstatus=DEGRADED\nreason=%r\n" % (stamp, e))
        return 2

    srv, url = serve()
    shots_dir = os.path.join(EVID, "shots")
    os.makedirs(shots_dir, exist_ok=True)
    console, bad_requests, all_requests = [], [], []

    with sync_playwright() as pw:
        try:
            br = pw.chromium.launch(args=["--force-color-profile=srgb"])
        except Exception as e:
            print("DEGRADED: Chromium 启动失败：%r" % (e,))
            with open(os.path.join(EVID, "verify_reference.txt"), "w", encoding="utf-8") as f:
                f.write("date=%s\nstatus=DEGRADED\nreason=%r\n" % (stamp, e))
            srv.shutdown()
            return 2
        pg = br.new_page(viewport={"width": VIEW_W, "height": VIEW_H}, device_scale_factor=1)
        pg.on("console", lambda m: console.append("%s:%s" % (m.type, m.text)) if m.type in ("error", "warning") else None)
        pg.on("pageerror", lambda e: console.append("pageerror:%s" % e))
        pg.on("request", lambda r: (all_requests.append(r.url),
                                    bad_requests.append(r.url) if not (r.url.startswith("http://127.0.0.1") or r.url.startswith("data:")) else None))
        pg.goto(url)
        pg.wait_for_function("() => window.Dashboard && window.Dashboard.ready === true")
        pg.wait_for_timeout(250)

        M6, M12 = months_of("6m"), months_of("12m")
        A6, A12, A_S03 = agg("all", M6), agg("all", M12), agg("S03", M6)

        # ---------------- 页面快照（首屏真截图，取像素） ----------------
        shot_bytes = pg.screenshot()  # 视口 1440×900
        img = Image.open(__import__("io").BytesIO(shot_bytes)).convert("RGB")
        stat = ImageStat.Stat(img)
        mean_rgb = stat.mean
        brightness = sum(mean_rgb) / 3.0
        uniq_colors = len(img.getcolors(maxcolors=4_000_000) or [])

        # ===================== V 视觉（6 条） =====================
        dom = pg.evaluate("""() => ({
          kpis: ['revenue','cost','gross','margin','budget'].filter(k => document.querySelector('[data-testid="kpi-'+k+'"]')).length,
          wf: document.querySelectorAll('[data-chart="waterfall"] .wf-bar').length,
          pts: document.querySelectorAll('[data-chart="margin-line"] circle.pt').length,
          segs: document.querySelectorAll('[data-chart="expense-stack"] rect.st-seg').length,
          brow: document.querySelectorAll('.brow').length,
          th: document.querySelectorAll('thead th').length,
          svg: document.querySelectorAll('svg').length,
          img: document.querySelectorAll('img').length,
          canvas: document.querySelectorAll('canvas').length,
          ext: [...document.querySelectorAll('script[src],link[href],img[src]')].filter(e => {
              const u = e.getAttribute('src') || e.getAttribute('href') || ''; return /^https?:|^\\/\\//.test(u); }).length,
          legend: document.querySelectorAll('.legend .lg').length,
          note: (document.body.innerText || '').includes('合成数据，非真实财务数据')
        })""")
        check("V1", "视觉", "五大区块齐备：KPI 5 卡 / 瀑布 5 柱 / 折线 6 点 / 堆叠 24 段 / 预算条 6 行 / 表头 8 列",
              dom["kpis"] == 5 and dom["wf"] == 5 and dom["pts"] == 6 and dom["segs"] == 24 and dom["brow"] == 6 and dom["th"] == 8,
              json.dumps(dom, ensure_ascii=False))

        lay = pg.evaluate("""() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth,
          kpiBottom: Math.max(...[...document.querySelectorAll('.kpi')].map(e => e.getBoundingClientRect().bottom)),
          wfBottom: document.querySelector('[data-chart="waterfall"]').getBoundingClientRect().bottom,
          sh: document.documentElement.scrollHeight})""")
        check("V2", "视觉", "1440×900 无横向溢出（scrollWidth≤1440），KPI 行与瀑布图在首屏（bottom≤900）",
              lay["sw"] <= VIEW_W and lay["iw"] == VIEW_W and lay["kpiBottom"] <= VIEW_H and lay["wfBottom"] <= VIEW_H,
              "scrollWidth=%s innerWidth=%s kpiBottom=%.1f wfBottom=%.1f scrollHeight=%s" % (
                  lay["sw"], lay["iw"], lay["kpiBottom"], lay["wfBottom"], lay["sh"]))

        check("V3", "视觉", "首屏真截图唯一色数 ≥ 24（非单色/非纯线框）", uniq_colors >= 24, "colors=%d" % uniq_colors)

        check("V4", "视觉", "明亮暖调：平均亮度 ≥ 200 且 R>G>B（非暗色大屏风）",
              brightness >= 200 and mean_rgb[0] > mean_rgb[1] > mean_rgb[2],
              "brightness=%.1f meanRGB=(%.1f,%.1f,%.1f)" % (brightness, *mean_rgb))

        check("V5", "视觉", "运行期零控制台错误/警告、零页外请求（全部资源同源 127.0.0.1）",
              len(console) == 0 and len(bad_requests) == 0,
              "console=%s bad=%s" % (console[:3], bad_requests[:3]))

        tip0 = pg.evaluate(JS_TIP)
        check("V6", "视觉", "图表现场内联 SVG（≥3 个）、无 <img>/<canvas>、无外链资源、tooltip 初始隐藏",
              dom["svg"] >= 3 and dom["img"] == 0 and dom["canvas"] == 0 and dom["ext"] == 0 and tip0["exists"] and not tip0["visible"],
              "svg=%s img=%s canvas=%s ext=%s tip0=%s" % (dom["svg"], dom["img"], dom["canvas"], dom["ext"], tip0))

        # ===================== F 功能（8 条） =====================
        pressed = pg.evaluate("""() => [...document.querySelectorAll('[data-range]')].map(b => [b.dataset.range, b.getAttribute('aria-pressed')])""")
        sel0 = pg.eval_on_selector('[data-testid="store-filter"]', "e => e.value")
        check("F1", "功能", "默认态：近 6 个月（aria-pressed 互斥）、全部门店、折线 6 点、堆叠 24 段",
              dict(pressed) == {"6m": "true", "12m": "false"} and sel0 == "all" and dom["pts"] == 6 and dom["segs"] == 24,
              "pressed=%s store=%s pts=%s segs=%s" % (pressed, sel0, dom["pts"], dom["segs"]))

        pg.click('[data-testid="range-12m"]')
        pg.wait_for_timeout(120)
        p12 = pg.evaluate("() => document.querySelectorAll('[data-chart=\"margin-line\"] circle.pt').length")
        s12 = pg.evaluate("() => document.querySelectorAll('[data-chart=\"expense-stack\"] rect.st-seg').length")
        rev12 = pg.evaluate(JS_KPI, "revenue")["value"]
        pressed12 = pg.evaluate("""() => [...document.querySelectorAll('[data-range]')].map(b => [b.dataset.range, b.getAttribute('aria-pressed')])""")
        pg.click('[data-testid="range-6m"]')
        pg.wait_for_timeout(120)
        p6 = pg.evaluate("() => document.querySelectorAll('[data-chart=\"margin-line\"] circle.pt').length")
        s6 = pg.evaluate("() => document.querySelectorAll('[data-chart=\"expense-stack\"] rect.st-seg').length")
        rev6 = pg.evaluate(JS_KPI, "revenue")["value"]
        check("F2", "功能", "范围切换 6m→12m→6m：点数 12/48 段→回 6/24，KPI 随之变化，aria-pressed 互斥",
              p12 == 12 and s12 == 48 and p6 == 6 and s6 == 24 and dict(pressed12) == {"6m": "false", "12m": "true"}
              and abs(rev12 - A12["revenue"]) < 1 and abs(rev6 - A6["revenue"]) < 1,
              "12m pts=%s segs=%s rev=%s | back pts=%s segs=%s rev=%s" % (p12, s12, rev12, p6, s6, rev6))

        opts = pg.evaluate("""() => [...document.querySelectorAll('[data-testid="store-filter"] option')].map(o => [o.value, o.textContent.trim()])""")
        pg.select_option('[data-testid="store-filter"]', "S03")
        pg.wait_for_timeout(120)
        rows_s03 = pg.evaluate(JS_ROWS)
        brow_s03 = pg.evaluate(JS_BROW)
        check("F3", "功能", "门店下拉 7 项（全部门店+6 店）；选 S03 后明细表 1 行、进度条仍 6 行且仅 S03 高亮",
              len(opts) == 7 and opts[0][0] == "all" and [o[0] for o in opts[1:]] == [s["id"] for s in SCENE["stores"]]
              and all(store_name(s["id"]) in o[1] for s, o in zip(SCENE["stores"], opts[1:]))
              and len(rows_s03) == 1 and rows_s03[0]["store"] == "S03" and len(brow_s03) == 6
              and [b["active"] for b in brow_s03].count("1") == 1
              and [b["store"] for b in brow_s03 if b["active"] == "1"] == ["S03"],
              "opts=%s rows=%d active=%s" % ([o[0] for o in opts], len(rows_s03), [(b["store"], b["active"]) for b in brow_s03]))
        reset(pg)

        # 数值列排序
        pg.click('thead th[data-col="gross_margin_pct"]')
        pg.wait_for_timeout(100)
        th_d = pg.evaluate(JS_TH)
        rows_d = pg.evaluate(JS_ROWS)
        mar_d = [c["value"] for r in rows_d for c in r["cells"] if c["col"] == "gross_margin_pct"]
        pg.click('thead th[data-col="gross_margin_pct"]')
        pg.wait_for_timeout(100)
        th_a = pg.evaluate(JS_TH)
        rows_a = pg.evaluate(JS_ROWS)
        mar_a = [c["value"] for r in rows_a for c in r["cells"] if c["col"] == "gross_margin_pct"]
        arrow_d = [t for t in th_d if t["col"] == "gross_margin_pct"][0]
        check("F4", "功能", "点「毛利率」表头：首次降序（aria-sort=descending+▼），再点升序（ascending+▲），行序反向",
              arrow_d["sort"] == "descending" and "▼" in arrow_d["text"]
              and [t for t in th_a if t["col"] == "gross_margin_pct"][0]["sort"] == "ascending"
              and "▲" in [t for t in th_a if t["col"] == "gross_margin_pct"][0]["text"]
              and mar_d == sorted(mar_d, reverse=True) and mar_a == sorted(mar_a)
              and len(mar_d) == 6 and mar_d != mar_a,
              "desc=%s asc=%s" % (mar_d, mar_a))

        # 文本列排序
        pg.evaluate("() => window.Dashboard.sortBy('revenue','desc')")
        pg.click('thead th[data-col="store"]')
        pg.wait_for_timeout(100)
        th_s1 = pg.evaluate(JS_TH)
        names1 = [r["cells"][0]["text"] for r in pg.evaluate(JS_ROWS)]
        pg.click('thead th[data-col="store"]')
        pg.wait_for_timeout(100)
        names2 = [r["cells"][0]["text"] for r in pg.evaluate(JS_ROWS)]
        exp_asc = sorted([store_name(s["id"]) for s in SCENE["stores"]])
        check("F5", "功能", "点「门店」表头：首次升序、再点降序；按门店名 Unicode 码位序（可跨环境复算）",
              [t for t in th_s1 if t["col"] == "store"][0]["sort"] == "ascending"
              and all(exp_asc[i] in names1[i] for i in range(6))
              and all(exp_asc[5 - i] in names2[i] for i in range(6)),
              "asc=%s desc=%s" % (names1, names2))
        reset(pg)

        # 悬停提示
        pg.hover('[data-chart="waterfall"] .wf-bar:nth-of-type(1)')
        pg.wait_for_timeout(150)
        tip1 = pg.evaluate(JS_TIP)
        pg.mouse.move(4, 4)
        pg.wait_for_timeout(120)
        tip2 = pg.evaluate(JS_TIP)
        money_txt = "¥%s" % format(A6["revenue"], ",")
        check("F6", "功能", "悬停瀑布首柱→tooltip 可见且含「营业收入」与 ¥17,551,490；移开→隐藏",
              tip1["visible"] and "营业收入" in tip1["text"] and money_txt in tip1["text"] and tip1["rect"][0] >= 0
              and not tip2["visible"],
              "tip=%r rect=%s hidden_after=%s" % (tip1["text"][:80], tip1["rect"], not tip2["visible"]))

        pg.hover('[data-chart="margin-line"] circle.pt:nth-of-type(3)')
        pg.wait_for_timeout(120)
        tip_pt = pg.evaluate(JS_TIP)
        pg.mouse.move(4, 4)
        pg.wait_for_timeout(80)
        pg.hover('[data-chart="expense-stack"] rect.st-seg:nth-of-type(2)')
        pg.wait_for_timeout(120)
        tip_st = pg.evaluate(JS_TIP)
        pg.mouse.move(4, 4)
        pg.wait_for_timeout(80)
        item_names = [it["name"] for it in SCENE["opex"]["items"]]
        check("F7", "功能", "悬停折线点→含月份与毛利率百分比；悬停堆叠段→含费用项名（房租/人力/水电/营销）",
              tip_pt["visible"] and "2026-09" in tip_pt["text"] and "%" in tip_pt["text"]
              and tip_st["visible"] and any(n in tip_st["text"] for n in item_names),
              "pt=%r seg=%r" % (tip_pt["text"][:60], tip_st["text"][:60]))

        st = pg.evaluate("() => window.Dashboard.getState()")
        need = ["range", "rangeLabel", "store", "storeLabel", "months", "monthList", "kpis", "sort", "rows"]
        kpi_need = ["revenue", "cost", "gross", "marginPct", "opexTotal", "op", "opMarginPct", "budget", "budgetRatePct"]
        kpi_dom = {k: pg.evaluate(JS_KPI, k)["value"] for k in ["revenue", "cost", "gross", "margin", "budget"]}
        check("F8", "功能", "window.Dashboard.getState() 契约字段齐备（9 顶层 + 9 KPI）且与 DOM data-value 一致",
              all(k in st for k in need) and all(k in st["kpis"] for k in kpi_need)
              and st["range"] == "6m" and st["store"] == "all" and st["months"] == 6 and len(st["monthList"]) == 6
              and abs(st["kpis"]["revenue"] - kpi_dom["revenue"]) < 0.5 and abs(st["kpis"]["cost"] - kpi_dom["cost"]) < 0.5
              and abs(st["kpis"]["marginPct"] - kpi_dom["margin"]) < 0.05
              and abs(st["kpis"]["budgetRatePct"] - kpi_dom["budget"]) < 0.05,
              json.dumps(st, ensure_ascii=False)[:300])

        # ===================== Q 定量（18 条） =====================
        k_rev = pg.evaluate(JS_KPI, "revenue")
        check("Q1", "定量", "默认 KPI 营业收入 == scene 6 个月全店复算 17,551,490（容差 0.5 元）",
              close(k_rev["value"], A6["revenue"], 0.5) and k_rev["text"] == "¥17,551,490", str(k_rev))

        k_cost = pg.evaluate(JS_KPI, "cost")
        check("Q2", "定量", "默认 KPI 营业成本 == scene 复算 10,571,854（容差 0.5 元）",
              close(k_cost["value"], A6["cost"], 0.5) and k_cost["text"] == "¥10,571,854", str(k_cost))

        k_gross = pg.evaluate(JS_KPI, "gross")
        opex_in_gross = A6["revenue"] - A6["cost"] - A6["opex_total"]
        check("Q3", "定量", "口径陷阱①：毛利 = 收入 − 成本（严格相等 6,979,636），且 ≠ 收入−成本−费用（费用不摊进毛利）",
              close(k_gross["value"], k_gross["value"], 0) and abs(k_gross["value"] - A6["gross"]) < 0.5
              and abs(k_gross["value"] - opex_in_gross) > 1000
              and abs((k_rev["value"] - k_cost["value"]) - k_gross["value"]) < 0.5,
              "gross=%s expect=%s opex_in_gross=%s" % (k_gross["value"], A6["gross"], opex_in_gross))

        k_mar = pg.evaluate(JS_KPI, "margin")
        bad_mar = opex_in_gross / A6["revenue"] * 100
        check("Q4", "定量", "口径陷阱②：毛利率 =(收入−成本)/收入×100=39.7666（容差 0.001），且 ≠ 含费用口径（10.8%），文本 39.8%",
              close(k_mar["value"], A6["margin_pct"], 0.001) and abs(k_mar["value"] - bad_mar) > 5
              and k_mar["text"] == "%.1f%%" % r1(A6["margin_pct"]),
              "margin=%s bad=%s text=%s" % (k_mar["value"], bad_mar, k_mar["text"]))

        k_bud = pg.evaluate(JS_KPI, "budget")
        check("Q5", "定量", "口径陷阱③：预算达成率 = 实际/预算×100=98.4075（单位 %，非小数/倍数），文本 98.4% 带 %",
              close(k_bud["value"], A6["budget_rate_pct"], 0.001) and k_bud["text"].endswith("%")
              and k_bud["text"] == "%.1f%%" % r1(A6["budget_rate_pct"]),
              str(k_bud))

        wf = pg.evaluate(JS_WF)
        wf_exp = [("revenue", A6["revenue"]), ("cost", -A6["cost"]), ("gross", A6["gross"]),
                  ("opex", -A6["opex_total"]), ("op", A6["op"])]
        ok6 = len(wf) == 5 and all(w["key"] == k and abs(w["value"] - v) < 0.5 for w, (k, v) in zip(wf, wf_exp))
        check("Q6", "定量", "瀑布 5 柱顺序与符号：(+收入, −成本, +毛利, −费用合计, +经营利润) 逐柱等于复算值",
              ok6, [(w["key"], w["value"]) for w in wf])

        geo_exp = {"revenue": (0, A6["revenue"]), "cost": (A6["revenue"], A6["gross"]), "gross": (0, A6["gross"]),
                   "opex": (A6["gross"], A6["op"]), "op": (0, A6["op"])}
        ok7 = all(abs(w["start"] - geo_exp[w["key"]][0]) < 0.5 and abs(w["end"] - geo_exp[w["key"]][1]) < 0.5 for w in wf)
        check("Q7", "定量", "瀑布几何：每柱 data-start/data-end 按累计口径衔接（成本从收入降到毛利，费用从毛利降到经营利润）",
              ok7, [(w["key"], w["start"], w["end"]) for w in wf])

        segs = pg.evaluate(JS_SEGS)
        per_month = {}
        for s in segs:
            per_month.setdefault(s["month"], []).append(s)
        ok8 = sorted(per_month) == sorted(M6) and all(
            len(v) == 4 and abs(sum(x["value"] for x in v) - agg("all", [m])["opex_total"]) < 1.0
            and sorted(x["item"] for x in v) == sorted(it["key"] for it in SCENE["opex"]["items"])
            for m, v in per_month.items())
        check("Q8", "定量", "堆叠柱 6 月×4 段，每月 4 段之和 == 该月全店费用合计（逐月对拍，容差 1 元）",
              ok8, {m: sum(x["value"] for x in v) for m, v in per_month.items()})

        pts = pg.evaluate(JS_PTS)
        ok9 = [p["month"] for p in pts] == M6 and all(
            close(p["value"], agg("all", [p["month"]])["margin_pct"], 0.05) for p in pts) and len(pts) == 6
        dx = [pts[i + 1]["cx"] - pts[i]["cx"] for i in range(len(pts) - 1)]
        ok9b = all(d > 0 for d in dx) and (max(dx) - min(dx)) < 0.3
        check("Q9", "定量", "折线 6 点：月份 2026-07…12，逐点值 == 各月毛利率（容差 0.05pp），x 等距递增",
              ok9 and ok9b, "vals=%s dx=%s" % ([round(p["value"], 2) for p in pts], [round(d, 2) for d in dx]))

        brow = pg.evaluate(JS_BROW)
        ok10 = len(brow) == 6
        det = []
        for b, s in zip(brow, SCENE["stores"]):
            a = agg(s["id"], M6)
            exp_w = min(a["budget_rate_pct"], 100.0)
            ok10 &= (b["store"] == s["id"] and abs(b["rate"] - a["budget_rate_pct"]) < 0.05
                     and abs(b["width"] - exp_w) < 0.2 and s["name"] in b["text"]
                     and ("%.1f%%" % r1(a["budget_rate_pct"])) in b["text"])
            det.append((b["store"], round(b["rate"], 2), round(b["width"], 2)))
        check("Q10", "定量", "预算进度条 6 店：rate == 各店实际/预算×100（容差 0.05），条宽 = min(rate,100)，超 100% 文本仍显示真实值（103.8%）",
              ok10, det)

        rows = pg.evaluate(JS_ROWS)
        cols = ["store", "revenue", "cost", "gross", "gross_margin_pct", "opex_total", "op", "budget_rate_pct"]
        ok11, bad_cells = len(rows) == 6, []
        for r in rows:
            a = agg(r["store"], M6)
            cmap = {c["col"]: c for c in r["cells"]}
            if [c["col"] for c in r["cells"]] != cols or store_name(r["store"]) not in cmap["store"]["text"]:
                ok11 = False
                bad_cells.append(("cols", r["store"]))
                continue
            for col, key, tol in [("revenue", "revenue", 0.5), ("cost", "cost", 0.5), ("gross", "gross", 0.5),
                                  ("opex_total", "opex_total", 0.5), ("op", "op", 0.5),
                                  ("gross_margin_pct", "margin_pct", 0.06), ("budget_rate_pct", "budget_rate_pct", 0.06)]:
                if not close(cmap[col]["value"], a[key], tol):
                    ok11 = False
                    bad_cells.append((r["store"], col, cmap[col]["value"], round(a[key], 2)))
        check("Q11", "定量", "明细表 6 行×8 列逐格对拍：金额=复算（严格），比率=复算（容差 0.06pp）",
              ok11, bad_cells)

        money_re = re.compile(r"^-?¥\d{1,3}(,\d{3})*$")
        pct_re = re.compile(r"^\d+\.\d%$")
        fmt_bad = []
        for r in rows:
            for c in r["cells"]:
                if c["col"] in ("revenue", "cost", "gross", "opex_total", "op"):
                    if not money_re.match(c["text"]):
                        fmt_bad.append((c["col"], c["text"]))
                elif c["col"] in ("gross_margin_pct", "budget_rate_pct"):
                    if not pct_re.match(c["text"]):
                        fmt_bad.append((c["col"], c["text"]))
        check("Q12", "定量", "数字格式：金额千分位 ¥1,234,567、比率一位小数 12.3%（明细表 48 格全量正则）",
              len(fmt_bad) == 0, fmt_bad[:4])

        pg.select_option('[data-testid="store-filter"]', "S03")
        pg.wait_for_timeout(120)
        k_s03 = {k: pg.evaluate(JS_KPI, k) for k in ["revenue", "cost", "gross", "margin", "budget"]}
        ok13 = (close(k_s03["revenue"]["value"], A_S03["revenue"], 0.5) and close(k_s03["cost"]["value"], A_S03["cost"], 0.5)
                and close(k_s03["gross"]["value"], A_S03["gross"], 0.5)
                and close(k_s03["margin"]["value"], A_S03["margin_pct"], 0.05)
                and close(k_s03["budget"]["value"], A_S03["budget_rate_pct"], 0.05))
        check("Q13", "定量", "单店筛选 S03：KPI 收入/成本/毛利/毛利率/预算达成率 == 该店 6 个月复算（2,469,220 / 37.9% / 91.4%）",
              ok13, {k: v["value"] for k, v in k_s03.items()})
        reset(pg)

        pg.click('[data-testid="range-12m"]')
        pg.wait_for_timeout(120)
        k12 = pg.evaluate(JS_KPI, "revenue")
        m12 = pg.evaluate(JS_KPI, "margin")
        check("Q14", "定量", "近 12 个月全店：KPI 收入 == 33,624,490（≠ 6 个月值），毛利率 39.7%",
              close(k12["value"], A12["revenue"], 0.5) and k12["text"] == "¥33,624,490"
              and close(m12["value"], A12["margin_pct"], 0.05) and abs(k12["value"] - A6["revenue"]) > 1000,
              "%s / %s" % (k12, m12))

        pts12 = pg.evaluate(JS_PTS)
        segs12 = pg.evaluate(JS_SEGS)
        pm12 = {}
        for s in segs12:
            pm12.setdefault(s["month"], []).append(s)
        ok15 = ([p["month"] for p in pts12] == M12 and len(pts12) == 12
                and all(close(p["value"], agg("all", [p["month"]])["margin_pct"], 0.05) for p in pts12)
                and sorted(pm12) == sorted(M12) and len(segs12) == 48
                and all(len(v) == 4 and abs(sum(x["value"] for x in v) - agg("all", [m])["opex_total"]) < 1.0
                        for m, v in pm12.items()))
        check("Q15", "定量", "近 12 个月：折线 12 点逐月对拍、堆叠 12 组 48 段逐月求和 == 全店费用合计",
              ok15, "pts=%d segs=%d" % (len(pts12), len(segs12)))
        reset(pg)

        pg.click('thead th[data-col="gross_margin_pct"]')
        pg.wait_for_timeout(100)
        rows_d = pg.evaluate(JS_ROWS)
        mar_d = [c["value"] for r in rows_d for c in r["cells"] if c["col"] == "gross_margin_pct"]
        pg.click('thead th[data-col="gross_margin_pct"]')
        pg.wait_for_timeout(100)
        mar_a = [c["value"] for r in pg.evaluate(JS_ROWS) for c in r["cells"] if c["col"] == "gross_margin_pct"]
        check("Q16", "定量", "排序单调性：毛利率降序时逐行非增、升序时逐行非减（6 行真值，非视觉观感）",
              mar_d == sorted(mar_d, reverse=True) and mar_a == sorted(mar_a) and len(mar_a) == 6,
              "desc=%s asc=%s" % (mar_d, mar_a))

        kpi_after = pg.evaluate(JS_KPI, "revenue")["value"]
        wf_after = pg.evaluate(JS_WF)[0]["value"]
        rows_after = len(pg.evaluate(JS_ROWS))
        check("Q17", "定量", "反规避：排序只改行序——KPI 收入、瀑布首柱、行数均不变（排序不得触及筛选/汇总）",
              close(kpi_after, A6["revenue"], 0.5) and close(wf_after, A6["revenue"], 0.5) and rows_after == 6,
              "kpi=%s wf=%s rows=%s" % (kpi_after, wf_after, rows_after))
        reset(pg)

        body = pg.evaluate("() => document.body.innerText")
        forbidden = ["账龄", "应收", "回款", "坏账", "催收", "周转天数"]
        hits = [w for w in forbidden if w in body]
        check("Q18", "定量", "合规：页面含「合成数据，非真实财务数据」声明；且不含账龄/应收/回款/坏账等串案词（与同批 10851 严格区分）",
              ("合成数据，非真实财务数据" in body) and not hits, "forbidden_hits=%s" % hits)

        # ---------------- 留证截图 ----------------
        if args.shots:
            reset(pg)
            pg.screenshot(path=os.path.join(shots_dir, "ref_01_6m_all.png"), full_page=True)
            pg.select_option('[data-testid="store-filter"]', "S03")
            pg.wait_for_timeout(150)
            pg.screenshot(path=os.path.join(shots_dir, "ref_02_6m_S03.png"), full_page=True)
            reset(pg)
            pg.click('[data-testid="range-12m"]')
            pg.wait_for_timeout(150)
            pg.screenshot(path=os.path.join(shots_dir, "ref_03_12m_all.png"), full_page=True)
            reset(pg)
            pg.hover('[data-chart="waterfall"] .wf-bar:nth-of-type(1)')
            pg.wait_for_timeout(180)
            pg.screenshot(path=os.path.join(shots_dir, "ref_04_hover.png"))
            pg.mouse.move(4, 4)
            reset(pg)
            pg.screenshot(path=os.path.join(shots_dir, "ref_05_viewport_6m.png"))
            pg.mouse.move(4, 4)

        br.close()
    srv.shutdown()

    passed = sum(1 for r in RESULTS if r["ok"])
    total = len(RESULTS)
    summary = ("SUMMARY: passed %d/%d | failed %d | V=%d F=%d Q=%d | browser=chromium-headless viewport=%dx%d "
               "| date=%s" % (
                   passed, total, total - passed,
                   sum(1 for r in RESULTS if r["ok"] and r["group"] == "视觉"),
                   sum(1 for r in RESULTS if r["ok"] and r["group"] == "功能"),
                   sum(1 for r in RESULTS if r["ok"] and r["group"] == "定量"),
                   VIEW_W, VIEW_H, stamp))
    print(summary)

    os.makedirs(EVID, exist_ok=True)
    with open(os.path.join(EVID, "verify_reference.json"), "w", encoding="utf-8") as f:
        json.dump({"task_id": 10858, "date": stamp, "viewport": [VIEW_W, VIEW_H], "passed": passed, "total": total,
                   "browser": "chromium-headless", "results": RESULTS,
                   "pixels": {"unique_colors": uniq_colors, "brightness": round(brightness, 1),
                              "mean_rgb": [round(x, 1) for x in mean_rgb]},
                   "summary": summary}, f, ensure_ascii=False, indent=1)
    with open(os.path.join(EVID, "verify_reference.txt"), "w", encoding="utf-8") as f:
        f.write("10858 门店月度损益看板 · 参考成品验收\n")
        f.write("date=%s\nref=%s\nbrowser=chromium-headless viewport=%dx%d\n\n" % (stamp, REF_DIR, VIEW_W, VIEW_H))
        for r in RESULTS:
            f.write("[%s] %-4s %s (%s)\n" % ("PASS" if r["ok"] else "FAIL", r["id"], r["desc"], r["detail"]))
        f.write("\n" + summary + "\n")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
