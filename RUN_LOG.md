# RUN_LOG · 10858 门店月度损益看板（实测台账）

日期：2026-12-28（Asia/Shanghai）｜环境：WSL2 Ubuntu / Python 3.13.18 / Playwright 1.66.0 / Chromium headless /
Pillow；参考成品运行时零依赖（纯静态 HTML+JS，`file://` 直开）。

## 1. 建包与实测步骤

| # | 动作 | 命令 | 结果 |
|---|---|---|---|
| 1 | 造数值真源 | `python3 02_inputs/tools/gen_inputs.py` | exit 0；`6 店 × 12 月 = 72 条`，`scene.json` 24 KB，`data.js` 20.8 KB |
| 2 | 实例化参考成品 | `python3 02_inputs/tools/gen_inputs.py --frames` | 4 张参考图落 `02_inputs/参考图/`（1440 宽整页） |
| 3 | 首跑验收器 | `python3 04_rubric/check_reference.py` | **31/32**（F7 判红，见 §3 第 2 条） |
| 4 | 修完复跑 | 同上 | **32/32 passed**，exit 0 |
| 5 | 负例自测 ×2 | 见 `evidence/negatives.txt` | neg1 26/32（6 红）、neg2 28/32（4 红），均 exit 1 |
| 6 | 证据落盘 | `bash evidence/run_evidence.sh` | 两轮均 `exit=0`、`32/32`；http.server 4 条请求全 200；`verify_sources exit=0` |
| 7 | 清单自校验 | `python3 verify_sources.py` | `checked=36 bad=0`、`missing=0 mismatch=0 extra=0`、`MANIFEST OK` |
| 8 | 视觉实测 | `evidence/verify_reference.json` → `pixels` | 唯一色数 **10226**、平均亮度 **236.7**、均值 RGB **239.8 / 238.4 / 232.1**（R>G>B） |

页面几何实测：`1440×900` 视口下 `scrollWidth=1440`（**无横向溢出**），`scrollHeight=1090`（纵向需滚 190 px，
看板含明细表属正常；断言只查无横向溢出 + KPI 行与瀑布卡在首屏，口径写进 rubric R02）。

## 2. 断言分布（32 条）

- **V 视觉 6**（V1–V6）：五区块齐备 / 无横向溢出+KPI 首屏 / 唯一色数 ≥24 / 明亮暖调 / 0 console error 0 外链 / 内联 SVG + tooltip 初始隐藏
- **F 功能 8**（F1–F8）：默认态 / 6m↔12m 往返 / 门店下拉 7 项与单店联动 / 数值列排序 / 文本列排序 / 瀑布 hover / 折线点+堆叠段 hover / `getState()` 契约
- **Q 定量 18**（Q1–Q18）：Q1–Q5 KPI 与三条口径陷阱；Q6–Q7 瀑布符号与累计几何；Q8 堆叠逐月求和；Q9 折线逐点+等距；Q10 进度条 6 店+截宽不截数；Q11 明细 6×8 逐格；Q12 格式正则；Q13 单店复算；Q14–Q15 12 个月；Q16–Q17 排序单调且不动 KPI；Q18 合成数据声明+反串案

对应 `04_rubric/rubric.md` 27 行是/否判据：视觉 25 / 功能 35 / 定量 40 = 100。

## 3. 本轮真修掉的问题（都是实测逼出来的）

1. **折线纵轴刻度被四舍五入成不等距**：原用 `lo..hi` 均分 4 档再 `toFixed(0)`，刻度成了 37/39/40/42（步长不等，图看起来歪）。改成整数步长 `step=ceil((hi-lo)/3); hi=lo+step*3`，刻度严格等距（实测 39/40/41/42）。
2. **F7 断言写错了判据**：用「文本含『月』」判折线 tooltip，但月份串是 `2026-09`，`月` 字不出现 → 31/32。改为断言含 `2026-09` 与 `%`。
3. **证据循环漂移（两次踩）**：`verify_run.txt` 里嵌过 `git rev-parse HEAD` 与 `verify_sources` 的完整输出——提交后 sha 必变、清单重算后内容又变，`verify_sources` 永远 mismatch。改为：`verify_run.txt` 落到「封版」后只写 stdout / 单独的 `verify_sources.txt`（自引用豁免），并由脚本末尾自动重打清单。
4. **暖调余量太薄**：底色 `#fdf8f0` 时均值 RGB 只差 0.3（`239.8/239.5/234.8`），判据 `R>G>B` 很脆。底色改 `#fdf2e2` + 表格斑马行 `#fffaf3`，余量放大到 1.4（`239.8/238.4/232.1`）。
5. **页面过高**：图表区 `H=214` 时整页 1147 px，压到 `H=190` → 1090 px；并把「画幅」口径明确定成「1440×900 无横向溢出 + KPI/瀑布首屏可见」，不再假装一屏装完。
6. **`make_manifest.py` 触发缓存目录报错**：`import verify_sources` 生成 `__pycache__/`，被 `verify_sources` 自己的「残留缓存目录」检查判红（exit 1）。加 `sys.dont_write_bytecode = True` 并在 import 前生效，`rm -rf __pycache__` 后复跑通过。

## 4. 负例（改坏副本 → 必须判红）

| 负例 | 改法（副本内一行） | 结果 | 红掉的断言 |
|---|---|---|---|
| neg1 | `grossMarginPct` 改用 `gross − opex`（费用摊进毛利） | **26/32**，exit 1 | Q4 Q9 Q11 Q13 Q14 Q15 |
| neg2 | `budgetRatePct` 用 `rev/budget`（倍数而非 ×100） | **28/32**，exit 1 | Q5 Q10 Q11 Q13 |

明细见 `evidence/negatives.txt`；副本建在 `/tmp/neg1`、`/tmp/neg2`，不动本包、不动清单。

## 5. 复跑命令

```bash
cd ~/work/b5/won/10858/pkg
python3 02_inputs/tools/gen_inputs.py            # 期望 exit 0，scene.json 逐字节可复现
python3 04_rubric/check_reference.py --shots     # 期望 32/32 passed，exit 0，刷 evidence/shots/ 5 张
bash evidence/run_evidence.sh                    # 两轮 + http.server 日志 + 重打清单 + verify_sources
python3 verify_sources.py                        # 期望 checked=36 bad=0 / MANIFEST OK
```

清零复原：删 `02_inputs/scene.json`、`data.json`、`data.csv`、`palette.json`、`03_reference/src/data.js`
后跑第 1 条，逐字节复原（无时间戳字段参与）。
