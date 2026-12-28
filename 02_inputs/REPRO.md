# 复现说明 · 10858 门店月度损益看板

全部素材由 `02_inputs/tools/gen_inputs.py` **一条命令、固定种子**生成，没有手改过的中间文件，
没有联网抓取、没有模型出图。

## 三步复现（≈ 20 秒）

```bash
cd pkg
python3 02_inputs/tools/gen_inputs.py        # ① 写数值真源与派生素材
python3 04_rubric/check_reference.py         # ② 32 条断言，期望 exit 0
python3 verify_sources.py                    # ③ 清单 ↔ 磁盘双向校验，期望 MANIFEST OK
```

① 的期望尾行：

```
records=72 stores=6 months=12 opex_items=4
default_6m_all: revenue=17551490 cost=10571854 gross=6979636 margin=39.8% opex=5079859 op=1899777 budgetRate=98.4%
store_budget_rates_6m={'S01': 102.8, 'S02': 95.5, 'S03': 91.4, 'S04': 103.8, 'S05': 93.4, 'S06': 99.7}
monthly_operating_margin=[9.5, 8.1, 10.1, 10.4, 10.7, 10.4, 11.6, 11.0, 9.5, 10.2, 10.7, 11.7]
negative_operating_profit_stores=none
```

## 素材生成方式

| 素材 | 生成方式 | 备注 |
|---|---|---|
| `scene.json`（24 KB） | `gen_inputs.py` 的 `scene()`：6 店 × 12 月 = 72 条记录 + 口径 + 色板 + 期望锚点 | **数值唯一真源**；手改无效，改参数后重跑 |
| `data.json` / `data.csv`（16 KB / 5 KB） | 由 `scene.json` 的同一份 `records` 平铺导出 | 给数据分析/CSV 侧用；CSV 首行为 `# 合成数据，非真实财务数据` 注释行 |
| `palette.json` | `gen_inputs.py` 的 `PALETTE` 常量 | 与 `scene["palette"]` 同值 |
| `设计稿_损益看板.md` | 手写（数值锚点来自 `scene["expect"]`） | 描述画幅/栅格/组件/交互/口径/格式 |
| `参考图/*.png`（4 张） | `gen_inputs.py --frames`：Playwright 打开 `03_reference/index.html` 实拍 | 1440 宽，整页 |
| `03_reference/src/data.js` | `gen_inputs.py` 由 `scene.json` 派生（`window.__SCENE = …`） | **派生物，勿手改** |

## 重拍参考图

```bash
python3 02_inputs/tools/gen_inputs.py --frames
# -> 02_inputs/参考图/01_总览_近6月_全部门店.png
#    02_inputs/参考图/02_门店筛选_文华路店_近6月.png
#    02_inputs/参考图/03_近12月_全部门店.png
#    02_inputs/参考图/04_hover_瀑布提示.png
```

## 环境要求

- 生成与校验：Python 3.10+；`check_reference.py` 需要 Playwright（chromium）与 Pillow。
- **参考成品运行时零依赖**：无 CDN、无 npm、无 fetch、无 module，`file://` 直开即可。

## 确定性

- `random.Random(10858)` 固定种子；遍历顺序固定（先门店后月份），同机重跑**逐字节一致**。
- 无时间戳参与数值：`scene.json` 内不含生成时间，故重跑后 sha256 不变（改完记得重打 manifest）。
- 校验口径统一在 `scene.json` 的 `rules` 里：毛利率不含费用、预算达成率单位为 %、比率 1 位小数。

## 改了东西之后要做什么

```bash
python3 02_inputs/tools/gen_inputs.py              # 重生成 scene/data/palette/data.js
python3 04_rubric/check_reference.py --shots       # 重跑断言 + 重拍 evidence/shots
bash evidence/run_evidence.sh                      # 两轮复跑落盘（含 date -Is）
python3 - <<'PY'                                    # 重打 source-manifest.json
import hashlib, json, os
# 见 verify_sources.py 的 walk_files() 排除口径（.git / __pycache__ / *.log / *.pyc /
# source-manifest.json 与 evidence/verify_sources.txt）
PY
python3 verify_sources.py                          # 期望 MANIFEST OK
```
