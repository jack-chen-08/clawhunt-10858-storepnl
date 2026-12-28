/* 10858 门店月度损益（P&L）看板 —— 参考实现（零依赖、零网络、纯 SVG 现场绘制）
 * 数值真源：window.__SCENE（由 02_inputs/scene.json 派生，见 src/data.js）
 * 口径（硬约束）：毛利率 =(收入−成本)/收入，费用不摊进毛利；预算达成率 = 实际/预算（单位 %）
 */
(function () {
  "use strict";

  var S = window.__SCENE;
  var P = S.palette;
  var OPEX = S.opex.items;
  var STORES = S.stores;
  var REC = S.records;

  var state = {
    range: S.rules.range_default,     // "6m" | "12m"
    store: S.rules.store_default,     // "all" | S01..S06
    sortCol: "revenue",
    sortDir: "desc"
  };

  var COLS = [
    { key: "store", label: "门店", type: "text" },
    { key: "revenue", label: "营业收入", type: "num" },
    { key: "cost", label: "营业成本", type: "num" },
    { key: "gross", label: "毛利", type: "num" },
    { key: "gross_margin_pct", label: "毛利率", type: "num" },
    { key: "opex_total", label: "费用合计", type: "num" },
    { key: "op", label: "经营利润", type: "num" },
    { key: "budget_rate_pct", label: "预算达成率", type: "num" }
  ];

  var WF_COLOR = { revenue: P.revenue, cost: P.cost, gross: P.gross, opex: P.opex, op: "#4a3b2f" };

  /* ---------------- 通用工具 ---------------- */
  function $(sel, root) { return (root || document).querySelector(sel); }
  function months() { return S.ranges[state.range].months; }
  function rangeLabel() { return S.ranges[state.range].label; }
  function storeName(id) {
    for (var i = 0; i < STORES.length; i++) { if (STORES[i].id === id) { return STORES[i].name; } }
    return "";
  }
  function storeLabel(id) { return state.store === "all" ? "全部门店" : storeName(state.store); }
  function scopeLabel() { return rangeLabel() + " · " + (state.store === "all" ? "全部门店" : storeName(state.store)); }
  function thousands(n) { return String(Math.round(Math.abs(n))).replace(/\B(?=(\d{3})+(?!\d))/g, ","); }
  function fmtMoney(n) { return (n < 0 ? "-¥" : "¥") + thousands(n); }
  function fmtPct(x) { return (Math.round(x * 10) / 10).toFixed(1) + "%"; }
  function fmtWan(n) { return (Math.round(Math.abs(n) / 1000) / 10).toFixed(1) + "万"; }
  function r4(x) { return Math.round(x * 10000) / 10000; }
  function monthShort(m) { return parseInt(m.slice(5), 10) + "月"; }

  /* ---------------- 汇总 ---------------- */
  function agg(store, mlist) {
    var opx = {}, rev = 0, cost = 0, budget = 0, i, k;
    for (i = 0; i < OPEX.length; i++) { opx[OPEX[i].key] = 0; }
    for (i = 0; i < REC.length; i++) {
      var r = REC[i];
      if (mlist.indexOf(r.month) < 0) { continue; }
      if (store !== "all" && r.store !== store) { continue; }
      rev += r.revenue; cost += r.cost; budget += r.budget;
      for (k = 0; k < OPEX.length; k++) { opx[OPEX[k].key] += r.opex[OPEX[k].key]; }
    }
    var opexTotal = 0;
    for (k = 0; k < OPEX.length; k++) { opexTotal += opx[OPEX[k].key]; }
    var gross = rev - cost, op = gross - opexTotal;
    return {
      store: store, months: mlist.length, revenue: rev, cost: cost, budget: budget,
      gross: gross, grossMarginPct: rev ? gross / rev * 100 : 0,
      opex: opx, opexTotal: opexTotal, opexRate: rev ? opexTotal / rev * 100 : 0,
      op: op, opMarginPct: rev ? op / rev * 100 : 0,
      budgetRatePct: budget ? rev / budget * 100 : 0
    };
  }

  function curAgg() { return agg(state.store, months()); }
  function monthlyAgg() { return months().map(function (m) { return agg(state.store, [m]); }); }
  function storeRows() {
    var list = [];
    for (var i = 0; i < STORES.length; i++) {
      if (state.store !== "all" && STORES[i].id !== state.store) { continue; }
      var a = agg(STORES[i].id, months());
      list.push({
        store: STORES[i].id, name: STORES[i].name, city: STORES[i].city,
        revenue: a.revenue, cost: a.cost, gross: a.gross, gross_margin_pct: a.grossMarginPct,
        opex_total: a.opexTotal, op: a.op, budget_rate_pct: a.budgetRatePct,
        budget: a.budget, opexRate: a.opexRate
      });
    }
    return list;
  }
  function sortedRows() {
    var rows = storeRows(), col = state.sortCol, dir = state.sortDir, isText = col === "store";
    rows.sort(function (a, b) {
      var c;
      if (isText) { c = a.name < b.name ? -1 : (a.name > b.name ? 1 : 0); }
      else { c = a[col] - b[col]; }
      if (c === 0) { c = a.store < b.store ? -1 : (a.store > b.store ? 1 : 0); }
      return dir === "asc" ? c : -c;
    });
    return rows;
  }

  /* ---------------- KPI ---------------- */
  function renderKpis() {
    var a = curAgg();
    var defs = [
      { id: "revenue", label: "营业收入", value: a.revenue, text: fmtMoney(a.revenue), sub: "实际收入合计 · " + months().length + " 个月", color: P.revenue },
      { id: "cost", label: "营业成本", value: a.cost, text: fmtMoney(a.cost), sub: "食材 + 包装 + 损耗", color: P.cost },
      { id: "gross", label: "毛利", value: a.gross, text: fmtMoney(a.gross), sub: "收入 − 成本（不含费用）", color: P.gross },
      { id: "margin", label: "毛利率", value: r4(a.grossMarginPct), text: fmtPct(a.grossMarginPct), sub: "（收入 − 成本）÷ 收入", color: P.margin },
      { id: "budget", label: "预算达成率", value: r4(a.budgetRatePct), text: fmtPct(a.budgetRatePct), sub: "实际 " + fmtMoney(a.revenue) + " ÷ 预算 " + fmtMoney(a.budget), color: P.budget }
    ];
    var html = "";
    for (var i = 0; i < defs.length; i++) {
      var d = defs[i];
      html += '<div class="kpi" data-testid="kpi-' + d.id + '" data-value="' + d.value + '" ' +
              'style="--accent:' + d.color + '">' +
              '<div class="kpi-label">' + d.label + '</div>' +
              '<div class="kpi-value">' + d.text + '</div>' +
              '<div class="kpi-sub">' + d.sub + '</div>' +
              "</div>";
    }
    $('[data-testid="kpi-row"]').innerHTML = html;
  }

  /* ---------------- 毛利瀑布 ---------------- */
  function waterfallBars(a) {
    return [
      { key: "revenue", label: "营业收入", value: a.revenue, from: 0, to: a.revenue, kind: "total" },
      { key: "cost", label: "营业成本", value: -a.cost, from: a.revenue, to: a.revenue - a.cost, kind: "delta" },
      { key: "gross", label: "毛利", value: a.gross, from: 0, to: a.gross, kind: "total" },
      { key: "opex", label: "费用合计", value: -a.opexTotal, from: a.gross, to: a.gross - a.opexTotal, kind: "delta" },
      { key: "op", label: "经营利润", value: a.op, from: 0, to: a.op, kind: "total" }
    ];
  }

  function renderWaterfall() {
    var a = curAgg();
    var bars = waterfallBars(a);
    var W = 560, H = 190, padL = 54, padR = 14, padT = 26, padB = 28;
    var top = 0;
    bars.forEach(function (b) { top = Math.max(top, b.from, b.to); });
    var maxV = top * 1.06;
    function y(v) { return padT + (1 - v / maxV) * (H - padT - padB); }
    var slot = (W - padL - padR) / bars.length;
    var bw = Math.min(58, slot * 0.6);
    var s = '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="毛利瀑布">';
    // 网格与基线
    for (var t = 0; t <= 4; t++) {
      var vv = maxV * t / 4, yy = y(vv);
      s += '<line x1="' + padL + '" y1="' + yy.toFixed(1) + '" x2="' + (W - padR) + '" y2="' + yy.toFixed(1) +
           '" stroke="#efe6d8" stroke-width="1"/>';
      s += '<text x="' + (padL - 6) + '" y="' + (yy + 3.5).toFixed(1) + '" font-size="9" fill="#9c8c79" text-anchor="end">' +
           fmtWan(vv) + "</text>";
    }
    s += '<line x1="' + padL + '" y1="' + y(0).toFixed(1) + '" x2="' + (W - padR) + '" y2="' + y(0).toFixed(1) +
         '" stroke="#d7c9b5" stroke-width="1"/>';

    bars.forEach(function (b, i) {
      var xc = padL + slot * i + slot / 2;
      var y0 = y(Math.max(b.from, b.to)), y1 = y(Math.min(b.from, b.to));
      var h = Math.max(1.5, y1 - y0);
      var tip = b.label + "\n" + scopeLabel() + " · 合计\n" + fmtMoney(b.value) +
                (b.key === "cost" || b.key === "opex" ? "\n（扣减项，费用不摊进毛利）" : "");
      s += '<rect class="wf-bar" data-chart="waterfall" data-key="' + b.key + '" data-label="' + b.label +
           '" data-value="' + b.value + '" data-start="' + b.from + '" data-end="' + b.to +
           '" data-tip="' + tip.replace(/"/g, "&quot;") + '" x="' + (xc - bw / 2).toFixed(1) + '" y="' + y0.toFixed(1) +
           '" width="' + bw.toFixed(1) + '" height="' + h.toFixed(1) + '" rx="2.5" fill="' + WF_COLOR[b.key] + '"/>';
      // 连接线
      if (i > 0) {
        s += '<line x1="' + (padL + slot * (i - 1) + slot / 2 + bw / 2).toFixed(1) + '" y1="' + y0.toFixed(1) +
             '" x2="' + (xc - bw / 2).toFixed(1) + '" y2="' + y0.toFixed(1) +
             '" stroke="#c9b89f" stroke-width="1" stroke-dasharray="3 3"/>';
      }
      var lab = (b.value < 0 ? "−" : "") + fmtWan(b.value);
      s += '<text x="' + xc.toFixed(1) + '" y="' + (y0 - 6).toFixed(1) +
           '" font-size="10" font-weight="600" fill="#5a4a3a" text-anchor="middle">' + lab + "</text>";
      s += '<text x="' + xc.toFixed(1) + '" y="' + (H - 9) + '" font-size="10" fill="#7d6f60" text-anchor="middle">' +
           b.label + "</text>";
    });
    s += "</svg>";
    $("#waterfall").innerHTML = s;
    $('[data-testid="waterfall-scope"]').textContent = scopeLabel() + " · 合计 · 单位：元（柱标为万元）";
    $('[data-testid="waterfall-foot"]').textContent =
      "毛利 " + fmtMoney(a.gross) + " = 收入 " + fmtMoney(a.revenue) + " − 成本 " + fmtMoney(a.cost) +
      "；费用合计 " + fmtMoney(a.opexTotal) + " 单独扣减，不进毛利。经营利润 " + fmtMoney(a.op) + "。";
  }

  /* ---------------- 毛利率折线 ---------------- */
  function renderMargin() {
    var ms = monthlyAgg();
    var W = 560, H = 190, padL = 42, padR = 16, padT = 20, padB = 28;
    var vals = ms.map(function (a) { return a.grossMarginPct; });
    var lo = Math.floor(Math.min.apply(null, vals)), hi = Math.ceil(Math.max.apply(null, vals));
    if (hi - lo < 3) { hi = lo + 3; }
    var step = Math.ceil((hi - lo) / 3);
    hi = lo + step * 3;
    function y(v) { return padT + (1 - (v - lo) / (hi - lo)) * (H - padT - padB); }
    function x(i) { return padL + (ms.length === 1 ? 0.5 : i / (ms.length - 1)) * (W - padL - padR); }
    var s = '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="毛利率走势">';
    for (var t = 0; t <= 3; t++) {
      var vv = lo + step * t, yy = y(vv);
      s += '<line x1="' + padL + '" y1="' + yy.toFixed(1) + '" x2="' + (W - padR) + '" y2="' + yy.toFixed(1) +
           '" stroke="#efe6d8" stroke-width="1"/>';
      s += '<text x="' + (padL - 6) + '" y="' + (yy + 3.5).toFixed(1) + '" font-size="9" fill="#9c8c79" text-anchor="end">' +
           vv.toFixed(0) + "%</text>";
    }
    var pts = ms.map(function (a, i) { return x(i).toFixed(1) + "," + y(a.grossMarginPct).toFixed(1); }).join(" ");
    s += '<polyline points="' + pts + '" fill="none" stroke="' + P.margin + '" stroke-width="2.2" stroke-linejoin="round"/>';
    ms.forEach(function (a, i) {
      var cx = x(i), cy = y(a.grossMarginPct);
      var tip = months()[i] + " 毛利率\n" + storeLabel(state.store) + "\n" + fmtPct(a.grossMarginPct) +
            "\n毛利 " + fmtMoney(a.gross) + " / 收入 " + fmtMoney(a.revenue);
      s += '<circle class="pt" data-chart="margin-line" data-month="' + months()[i] + '" data-value="' + r4(a.grossMarginPct) +
           '" data-tip="' + tip.replace(/"/g, "&quot;") + '" cx="' + cx.toFixed(1) + '" cy="' + cy.toFixed(1) +
           '" r="3.4" fill="' + P.margin + '" stroke="#fff" stroke-width="1.2"/>';
      s += '<text x="' + cx.toFixed(1) + '" y="' + (H - 9) + '" font-size="9" fill="#7d6f60" text-anchor="middle">' +
           monthShort(months()[i]) + "</text>";
    });
    s += "</svg>";
    $("#margins").innerHTML = s;
  }

  /* ---------------- 费用构成堆叠柱 ---------------- */
  function renderStack() {
    var ms = monthlyAgg();
    var W = 560, H = 190, padL = 54, padR = 14, padT = 14, padB = 28;
    var maxT = 0;
    ms.forEach(function (a) { maxT = Math.max(maxT, a.opexTotal); });
    maxT = maxT * 1.08 || 1;
    function y(v) { return padT + (1 - v / maxT) * (H - padT - padB); }
    var slot = (W - padL - padR) / ms.length;
    var bw = Math.min(34, slot * 0.62);
    var s = '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="费用构成">';
    for (var t = 0; t <= 3; t++) {
      var vv = maxT * t / 3, yy = y(vv);
      s += '<line x1="' + padL + '" y1="' + yy.toFixed(1) + '" x2="' + (W - padR) + '" y2="' + yy.toFixed(1) +
           '" stroke="#efe6d8" stroke-width="1"/>';
      s += '<text x="' + (padL - 6) + '" y="' + (yy + 3.5).toFixed(1) + '" font-size="9" fill="#9c8c79" text-anchor="end">' +
           fmtWan(vv) + "</text>";
    }
    ms.forEach(function (a, i) {
      var cx = padL + slot * i + slot / 2, acc = 0;
      OPEX.forEach(function (it) {
        var v = a.opex[it.key];
        var yTop = y(acc + v), yBot = y(acc);
        var tip = months()[i] + " · " + it.name + "\n" + storeLabel(state.store) + "\n" + fmtMoney(v) +
                  "\n占当月费用 " + (a.opexTotal ? (v / a.opexTotal * 100).toFixed(1) : "0.0") + "%";
        s += '<rect class="st-seg" data-chart="expense-stack" data-month="' + months()[i] + '" data-item="' + it.key +
             '" data-value="' + v + '" data-tip="' + tip.replace(/"/g, "&quot;") + '" x="' + (cx - bw / 2).toFixed(1) +
             '" y="' + yTop.toFixed(1) + '" width="' + bw.toFixed(1) + '" height="' + Math.max(0.5, yBot - yTop).toFixed(1) +
             '" fill="' + P[it.color] + '"/>';
        acc += v;
      });
      s += '<text x="' + cx.toFixed(1) + '" y="' + (H - 9) + '" font-size="9" fill="#7d6f60" text-anchor="middle">' +
           monthShort(months()[i]) + "</text>";
    });
    s += "</svg>";
    var legend = '<div class="legend">';
    OPEX.forEach(function (it) {
      legend += '<span class="lg"><i style="background:' + P[it.color] + '"></i>' + it.name + "</span>";
    });
    legend += "</div>";
    $("#opex").innerHTML = legend + s;
  }

  /* ---------------- 预算达成率进度条 ---------------- */
  function renderBudget() {
    var ms = months(), html = "";
    for (var i = 0; i < STORES.length; i++) {
      var st = STORES[i], a = agg(st.id, ms);
      var rate = a.budgetRatePct;
      var w = Math.max(0, Math.min(rate, 100));
      var active = state.store === st.id ? "1" : "0";
      var tip = st.name + " · 预算达成率\n" + rangeLabel() + "\n" + fmtPct(rate) +
                "\n实际 " + fmtMoney(a.revenue) + " / 预算 " + fmtMoney(a.budget);
      html += '<div class="brow tip-target" data-active="' + active + '" data-store="' + st.id +
              '" data-rate="' + r4(rate) + '" data-width="' + Math.round(w * 10) / 10 +
              '" data-tip="' + tip.replace(/"/g, "&quot;") + '">' +
              '<div class="bname">' + st.name + "</div>" +
              '<div><div class="btrack"><div class="bfill' + (rate >= 100 ? " over" : "") +
              '" style="width:' + w.toFixed(1) + '%"></div></div>' +
              '<div class="bmeta">实际 ' + fmtMoney(a.revenue) + " / 预算 " + fmtMoney(a.budget) + "</div></div>" +
              '<div class="bval">' + fmtPct(rate) + "</div>" +
              "</div>";
    }
    $("#budgets").innerHTML = html;
  }

  /* ---------------- 明细表 ---------------- */
  function renderHead() {
    var html = "";
    COLS.forEach(function (c) {
      var active = state.sortCol === c.key;
      var sort = active ? (state.sortDir === "asc" ? "ascending" : "descending") : "none";
      var arrow = active ? (state.sortDir === "asc" ? "▲" : "▼") : "";
      html += '<th data-col="' + c.key + '" data-type="' + c.type + '" aria-sort="' + sort +
              '" tabindex="0" title="点击按「' + c.label + '」排序">' + c.label +
              '<span class="arrow">' + arrow + "</span></th>";
    });
    $("#detail-head").innerHTML = html;
  }

  function cellText(row, c) {
    if (c.key === "store") {
      return '<span class="sname">' + row.name + '</span><span class="sid">' + row.store + "</span>";
    }
    if (c.key === "gross_margin_pct" || c.key === "budget_rate_pct") { return fmtPct(row[c.key]); }
    return fmtMoney(row[c.key]);
  }

  function renderBody() {
    var rows = sortedRows(), html = "";
    rows.forEach(function (row) {
      html += '<tr data-store="' + row.store + '"' + (state.store === row.store ? ' class="is-active"' : "") + ">";
      COLS.forEach(function (c) {
        var v = row[c.key];
        var raw = c.type === "text" ? row.store : (c.key === "gross_margin_pct" || c.key === "budget_rate_pct" ? r4(v) : v);
        html += '<td data-col="' + c.key + '" data-value="' + raw + '"' +
                (c.key === "op" ? ' class="num-strong"' : "") + ">" + cellText(row, c) + "</td>";
      });
      html += "</tr>";
    });
    $("#detail-body").innerHTML = html;
  }

  /* ---------------- 控件状态 ---------------- */
  function renderControls() {
    var btns = document.querySelectorAll(".seg button");
    for (var i = 0; i < btns.length; i++) {
      btns[i].setAttribute("aria-pressed", btns[i].getAttribute("data-range") === state.range ? "true" : "false");
    }
    var sel = $('[data-testid="store-filter"]');
    if (sel.options.length === 0) {
      var opts = '<option value="all">全部门店</option>';
      STORES.forEach(function (st) { opts += '<option value="' + st.id + '">' + st.name + "</option>"; });
      sel.innerHTML = opts;
    }
    sel.value = state.store;
  }

  function renderAll() {
    renderControls();
    renderKpis();
    renderWaterfall();
    renderMargin();
    renderStack();
    renderBudget();
    renderHead();
    renderBody();
  }

  /* ---------------- 交互 ---------------- */
  var tipEl = document.getElementById("tooltip");

  function showTip(text, rect) {
    tipEl.textContent = text;
    tipEl.classList.add("show");
    tipEl.setAttribute("aria-hidden", "false");
    var w = tipEl.offsetWidth, h = tipEl.offsetHeight;
    var left = rect.left + rect.width / 2 - w / 2;
    var top = rect.top - h - 10;
    if (left < 6) { left = 6; }
    if (left + w > window.innerWidth - 6) { left = window.innerWidth - w - 6; }
    if (top < 6) { top = rect.bottom + 10; }
    tipEl.style.left = Math.round(left) + "px";
    tipEl.style.top = Math.round(top) + "px";
  }
  function hideTip() {
    tipEl.classList.remove("show");
    tipEl.setAttribute("aria-hidden", "true");
  }

  document.addEventListener("mouseover", function (e) {
    var t = e.target && e.target.closest ? e.target.closest("[data-tip]") : null;
    if (t) { showTip(t.getAttribute("data-tip"), t.getBoundingClientRect()); }
  });
  document.addEventListener("mouseout", function (e) {
    var t = e.target && e.target.closest ? e.target.closest("[data-tip]") : null;
    if (t) { hideTip(); }
  });

  document.addEventListener("click", function (e) {
    var btn = e.target.closest ? e.target.closest(".seg button") : null;
    if (btn) { setRange(btn.getAttribute("data-range")); return; }
    var th = e.target.closest ? e.target.closest("thead th") : null;
    if (th) { sortBy(th.getAttribute("data-col")); }
  });
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Enter" && e.key !== " ") { return; }
    var th = e.target.closest ? e.target.closest("thead th") : null;
    if (th) { e.preventDefault(); sortBy(th.getAttribute("data-col")); }
  });
  document.addEventListener("change", function (e) {
    if (e.target && e.target.getAttribute && e.target.getAttribute("data-testid") === "store-filter") {
      setStore(e.target.value);
    }
  });

  /* ---------------- 对外 API ---------------- */
  function setRange(r) {
    if (!S.ranges[r]) { return false; }
    state.range = r;
    renderAll();
    return true;
  }
  function setStore(id) {
    if (id !== "all") {
      var ok = false;
      for (var i = 0; i < STORES.length; i++) { if (STORES[i].id === id) { ok = true; } }
      if (!ok) { return false; }
    }
    state.store = id;
    renderAll();
    return true;
  }
  function sortBy(col, dir) {
    var def = null;
    for (var i = 0; i < COLS.length; i++) { if (COLS[i].key === col) { def = COLS[i]; } }
    if (!def) { return false; }
    if (state.sortCol === col && !dir) {
      state.sortDir = state.sortDir === "asc" ? "desc" : "asc";
    } else {
      state.sortCol = col;
      state.sortDir = dir || (def.type === "text" ? "asc" : "desc");
    }
    renderHead();
    renderBody();
    return state.sortDir;
  }
  function getState() {
    var a = curAgg();
    return {
      range: state.range, rangeLabel: rangeLabel(), store: state.store, storeLabel: storeLabel(state.store),
      months: months().length, monthList: months().slice(),
      kpis: {
        revenue: a.revenue, cost: a.cost, gross: a.gross, marginPct: r4(a.grossMarginPct),
        opexTotal: a.opexTotal, op: a.op, opMarginPct: r4(a.opMarginPct), budget: a.budget,
        budgetRatePct: r4(a.budgetRatePct)
      },
      sort: { col: state.sortCol, dir: state.sortDir },
      rows: storeRows().length, ready: true
    };
  }
  function getRows() { return sortedRows(); }
  function getWaterfall() { return waterfallBars(curAgg()); }
  function getMarginSeries() {
    var ms = months();
    return monthlyAgg().map(function (a, i) { return { month: ms[i], value: r4(a.grossMarginPct) }; });
  }
  function getExpenseSeries() {
    var ms = months();
    return monthlyAgg().map(function (a, i) { return { month: ms[i], opex: a.opex, total: a.opexTotal }; });
  }
  function getBudgetRates() {
    var ms = months();
    return STORES.map(function (st) { return { store: st.id, name: st.name, rate: r4(agg(st.id, ms).budgetRatePct) }; });
  }

  window.Dashboard = {
    ready: true, version: "1.0",
    setRange: setRange, setStore: setStore, sortBy: sortBy,
    getState: getState, getRows: getRows, getWaterfall: getWaterfall,
    getMarginSeries: getMarginSeries, getExpenseSeries: getExpenseSeries, getBudgetRates: getBudgetRates,
    refresh: renderAll
  };

  renderAll();
  window.Dashboard.ready = true;
})();
