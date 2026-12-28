# 10858 · B1 Visual Coding · 财务报表 · 数据看板 · 中等

**场景**：青禾食堂（虚构连锁，6 店）**连锁门店月度损益（P&L）看板** —— 月度收入 / 营业成本 /
毛利 / 毛利率 / 费用构成（房租·人力·水电·营销）/ 门店对比 / 预算达成率。
**复杂度**：中等 —— 真实但不堆长度（一个多月度切换、门店下拉、毛利瀑布、毛利率折线、费用堆叠柱、
预算进度条、可点列排序的明细表、hover tooltip、三条口径陷阱断言）。

![总览](02_inputs/参考图/01_总览_近6月_全部门店.png)

## 目录

| 部分 | 内容 |
|---|---|
| `01_requirement/原始需求.md` | 三轮真实委托口吻（财务总监微信 → 追加需求 → 口径定稿）+ 平台验收标准 |
| `02_inputs/` | `scene.json`（数值真源）、`data.json` / `data.csv`（同源平铺）、`palette.json`、`设计稿_损益看板.md`、`REPRO.md`、`tools/gen_inputs.py`、`参考图/` 4 张 |
| `03_reference/` | 参考成品：`index.html` + `src/{app.js,data.js,styles.css}`（纯静态、零依赖、file:// 直开）+ `BUILD.md` |
| `04_rubric/` | `rubric.md`（27 行是/否判据，视觉 25 / 功能 35 / 定量 40）+ `check_reference.py`（32 条机器断言，真跑 Chromium） |
| `05_license/` | `LICENSE`（MIT + 授权 AI 训练/改写）、`来源说明.md` |
| `evidence/` | `verify_run.txt`（含 `date -Is`、两轮 exit、SUMMARY）、`verify_reference.{txt,json}`、`verify_sources.txt`、`negatives.txt`、`shots/` 5 张、`run_evidence.sh` |
| 根 | `README.md`、`RUN_LOG.md`、`verify_sources.py`、`make_manifest.py`、`source-manifest.json`、`.gitignore` |

## 数值锚点（从 scene.json 独立复算，可核对）

| 视图 | 营业收入 | 毛利率 | 预算达成率 |
|---|---|---|---|
| 近 6 个月 · 全部门店（默认） | ¥17,551,490 | 39.8% | 98.4% |
| 近 12 个月 · 全部门店 | ¥33,624,490 | 39.7% | 98.2% |
| 近 6 个月 · 文华路店（S03） | ¥2,469,220 | 37.9% | 91.4% |

6 个月逐月毛利率（`scene.json.expect.monthly_margin_6m`）：07 40.1 / 08 39.7 / 09 39.3 / 10 39.9 / 11 39.9 / 12 39.6（9 月最低、7 月最高）。
各店 6 个月预算达成率：102.8 / 95.5 / 91.4 / 103.8 / 93.4 / 99.7（%），有 2 家超 100%。

## 三条口径陷阱（题眼）

1. **毛利率 =（收入 − 成本）/ 收入**，费用**不摊**进毛利；费用合计另扣得经营利润
   （Q3/Q4 双查：毛利必须严格等于收入−成本，且毛利率必须 ≠ 含费用口径 10.8%）。
2. **预算达成率 = 实际 / 预算 × 100**，单位是 %（98.4%，不是 0.98 也不是 1.02 倍）——Q5。
3. 金额整数元 + 千分位（`¥17,551,490`）、比率 1 位小数（`39.8%`）——Q12 用正则逐格查。

## 复跑（≈ 20 秒）

```bash
cd pkg
python3 02_inputs/tools/gen_inputs.py     # ① 数值真源 + data.js（固定种子 10858，逐字节可复现）
python3 04_rubric/check_reference.py      # ② 32 条断言 → 期望 32/32 passed，exit 0
bash evidence/run_evidence.sh             # ③ 两轮 + 清单自校验，重写 evidence/verify_run.txt
python3 verify_sources.py                 # ④ 期望 MANIFEST OK（checked=36 bad=0）
```

## 断言分布

- **V 视觉 6 条**：V1 五区块齐备 / V2 无横向溢出+KPI 首屏 / V3 唯一色数 / V4 明亮暖调（亮度 236.7、均值 RGB 239.8>238.4>232.1）/ V5 控制台 0 error + 0 外链 / V6 内联 SVG 且无 img·canvas、tooltip 初始隐藏
- **F 功能 8 条**：F1 默认态 / F2 范围切换往返 / F3 门店下拉 7 项 + 单店联动 / F4 数值列排序 / F5 文本列排序 / F6 瀑布 hover tooltip / F7 折线点与堆叠段 tooltip / F8 `getState()` 契约
- **Q 定量 18 条**：Q1–Q5 KPI 与三条口径陷阱 / Q6–Q7 瀑布 5 柱符号与累计几何 / Q8 堆叠逐月求和 / Q9 折线逐点 + x 等距 / Q10 进度条 6 店 + 截宽不截数 / Q11 明细表 6×8 逐格 / Q12 格式正则 / Q13 单店复算 / Q14–Q15 12 个月 / Q16–Q17 排序单调且不动 KPI / Q18 合成数据声明 + 反串案

## 授权与数据

- 全部**自产**，无第三方图片/字体/开源库/CDN/npm；`README` 与页面均声明**合成数据，非真实财务数据**。
- 授权 AI 训练与评测，允许改写、再加工、再分发（见 `05_license/LICENSE` 附加授权）。
- 与同批 **10851（应收账款账龄）** 严格区隔：本包零账龄/应收/回款/坏账词，Q18 专查串案。

## 机器验收（拿一个新实现来打分）

```bash
python3 04_rubric/check_reference.py    # 默认跑本包 03_reference；换实现只需替换 03_reference
```

`check_reference.py` 只吃「`window.Dashboard.ready === true` + 页面 data-testid / data-* 契约」，
不读你的源码，因此对任何符合设计稿契约的实现都可用。契约见 `02_inputs/设计稿_损益看板.md` §6。
