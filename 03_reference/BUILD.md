# 参考成品 · 运行与构建说明（10858）

## 是什么

青禾食堂（虚构连锁，6 店）的**月度损益（P&L）看板**单页应用：1440 宽、明亮暖调、纯 SVG 现场画图。
所有数值来自 `window.__SCENE`（由 `02_inputs/scene.json` 派生），代码里**不硬编码任何金额与比率**。

## 怎么跑（零构建）

```bash
cd 03_reference
python3 -m http.server 8117 --bind 127.0.0.1
# 浏览器开 http://127.0.0.1:8117/index.html
```

也可以直接 `file://` 打开 `index.html`：无 fetch、无 `type=module`、无外链，数据由 `src/data.js` 注入。

| 文件 | 作用 |
|---|---|
| `index.html` | 页面骨架：顶栏（含口径注脚 + 月份范围按钮 + 门店下拉）+ 5 张 KPI 卡 + 4 张图表卡 + 明细表 + `#tooltip` |
| `src/data.js` | `window.__SCENE`：门店表 / 月份表 / 72 条记录 / 口径 / 色板 / 期望锚点（**由 gen_inputs.py 生成，勿手改**） |
| `src/app.js` | 聚合、口径计算、5 个渲染器（KPI / 瀑布 / 折线 / 堆叠 / 进度条 / 明细表）、排序、tooltip、`window.Dashboard` 接口 |
| `src/styles.css` | 版式与配色变量（暖调奶油底 + 白卡）；栅格、卡片、表格、进度条、tooltip |

## 界面怎么用

- 顶栏右上：`近 6 个月` / `近 12 个月` 两枚切换按钮（`aria-pressed` 互斥），旁边是门店下拉（全部门店 + 6 店）。
- KPI 行：营业收入 / 营业成本 / 毛利 / 毛利率 / 预算达成率，卡片内 `data-value` 存原始数值。
- 毛利瀑布 5 柱：营业收入 → −营业成本 → 毛利 → −费用合计 → 经营利润（注脚写明「费用不摊进毛利」）。
- 毛利率走势折线：纵轴按区间截断（1% 间隔，非零基，已在轴标题注明）。
- 费用构成堆叠柱：每月 4 段（房租/人力/水电/营销）。
- 预算达成率进度条：6 店逐行，条宽 = `min(rate,100)%`，文本永远显示真实值（超 100% 不截数）。
- 明细表：点表头排序（数值列首次降序、文本列首次升序，`aria-sort` 同步）。
- 悬停任意瀑布柱 / 折线点 / 堆叠段 / 进度条行 → `#tooltip` 出文案（含口径说明），移开即隐藏。
- 控制台：`Dashboard.setRange('12m')`、`Dashboard.setStore('S03')`、`Dashboard.sortBy('gross_margin_pct','asc')`、`Dashboard.getState()`。

## 自动化验收

```bash
python3 04_rubric/check_reference.py           # 32 条断言，逐条 PASS/FAIL，写 evidence/verify_reference.json
python3 04_rubric/check_reference.py --shots   # 同上 + 重拍 evidence/shots/*.png
bash evidence/run_evidence.sh                  # 起 http.server 连跑两轮 + 落盘（含 date -Is 与 exit）
```

## 依赖

- 运行时：**无**。无 CDN、无 npm、无外部字体（系统 sans 栈）、无 base64 图片、无第三方图标。
- 验收时：Python 3.10+、Playwright（chromium）、Pillow。

## 不做什么（有意留白）

- 无后端、无导出（CSV/PDF）、无权限与多币种，无响应式大改（只有 1440 一档主画幅，窄屏会纵向堆叠）。
- 数据只有 2026 一年 12 个月（近 12 个月即全年）。
- 毛利率折线纵轴非零基；要看零基请读 KPI 与表格。
