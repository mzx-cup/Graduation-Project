# AGENTS.md

> 本文件是本仓库的长期工作约定，供每次进入仓库的编码代理在动手前阅读。它固化了用户在本项目中反复强调的口径、流程和验收要求。若与用户当次指令冲突，以当次指令为准，并明确指出冲突。这里不写易变的进度数字；当前数量与覆盖率以 README 顶部、V3_PROGRESS 文末和运行中的接口为准。

## 1. 项目速览

「城乡之间 · 收入与消费数据研究平台」：Vue 3 + TypeScript + Vite + SCSS + ECharts 前端，FastAPI + SQLite / MySQL 后端，Python + 真实 PySpark 数据管道。

- 正式研究范围：北京、天津、上海、重庆四个直辖市，2013—2025 年。`config/research.json` 是范围与验收口径的配置源；2020—2025 只是近期子区间，不再单列为正式范围。默认进入全正式期，缺失的起止年份不得自动替换。
- 区县基准：`public/geo` 四市官方边界，共 86 个现行区县。区县年度缺口 = 86 区县 × 2013—2025 × 可支配收入/消费支出 × 全体/城镇/农村 = 6,708 格（其中核心四项 4,472 格）。
- 本机默认生产库：`.runtime/research.sqlite3`；如在 `.env` 配置了 MySQL，则实际数据库以配置为准。前端只通过 API 读取已发布数据；接口出错时显示错误/空态，禁止偷偷回退到静态演示数据。
- 核心事实记录按自然键去重；只有已发布的核心事实计入任务数量，派生、辅助、待审记录不计。

## 2. 每次开工前

1. 先 `git status --short` 看工作区。本仓库常有未提交改动：不回滚、不覆盖无关改动，不默认 commit 或 push。
2. 读 [README.md](README.md) 顶部「当前看板与统计范围」和 [V3_PROGRESS.md](V3_PROGRESS.md) 最后几节。进度文档前部的 V2 / S0 / S1 / S2 数字多为历史快照，不能当作当前值。
3. 需要真实当前值时，以运行中的 `/api/health`、`/api/dashboard`、`/api/observations` 或 `main.py --doctor` 为准，不要从旧文档抄数。
4. 按任务读对应材料：区县缺口见 `docs/V3_S2_DISTRICT_GAPS_<日期>.md` 及其 CSV（日期随重算变化）；数据采集与发布历史见 V3_PROGRESS 末尾。
5. 本文件已经写明的规则不必再向用户重复确认；只有业务口径真正有歧义、需要用户决策，或要做本文件之外的破坏性操作时才询问。

## 3. 环境与常用命令（Windows / PowerShell，仓库根目录）

- 一律使用项目解释器 `.venv\Scripts\python.exe`；Python 统一加 `-X utf8`（Windows 默认 GBK 会把中文 JSON/JSONL 读炸）。Node.js 22.12+。
- 启动（会自动构建前端并启动 FastAPI，默认 `http://127.0.0.1:8000/`，自动打开浏览器）：
  `.venv\Scripts\python.exe main.py`
  - 复用本项目旧实例：直接运行 `main.py`；改了后端要重启：`main.py --restart`；后台/远程：`--no-browser`；指定端口：`--port 8001`；环境自检：`--doctor`。
  - 端口被本项目旧进程占用可复用；被其他程序占用会自动换端口，绝不能杀掉不属于本项目的进程。
- 前端单测：`npm test`（Node test，覆盖指标计算与区县地图域逻辑）。
- 构建与类型检查：`npm run build`（即 `vue-tsc -b && vite build`）。改了 `src/` 必须重新构建：后端持续服务 `dist/`，不构建页面就看不到改动。
- 后端完整测试：`.venv\Scripts\python.exe -X utf8 -m pytest -q`。`tests/test_api.py` 固定请求 `http://127.0.0.1:8000`，跑整套前先保证服务在 8000 可用；`tests/test_cleaning.py` 使用真实本地 PySpark。
  - 离线子集：`.venv\Scripts\python.exe main.py --test`（= npm test + pytest，忽略 test_api 与 test_cleaning）。
  - 只改前端或文档时不必重跑全部后端测试，但相关测试必须跑。
- 接口类型：API schema 变化后运行 `npm run api:types`（`scripts/sync_api.py`）重新生成 `src/generated/`，不要手改生成文件。
- 区县缺口重算（只读生产库，会写 docs 下带当天日期的报告与 CSV）：`.venv\Scripts\python.exe -X utf8 scripts/district_gap_report.py --outdir docs`。
- 若构建报 esbuild 删除临时文件 access denied，或 Spark 写 `%TEMP%` 失败：属于受限环境而非源码问题。把 `TEMP`/`TMP` 指向仓库内 `.runtime/build-tmp` / `.runtime/spark-tmp`（Spark 侧已在 `pipeline/spark_io.py` 处理）再跑；不要为环境问题改业务源码。

## 4. 代码地图

| 位置 | 职责 |
| --- | --- |
| `src/` | Vue 3 组件与状态；`src/domain/districtMap.ts` 是区县地图纯域逻辑（别名归并、覆盖、推荐年份）；`src/api.ts`、`src/store.ts`、`src/generated/` 负责接口与类型。 |
| `backend/` | FastAPI（`app.py`）、SQLite/MySQL（`database.py`）、本地 Ollama 问答与研究分析；不要破坏既有接口字段语义。 |
| `pipeline/` | 官方原件采集、原生文本 / HTML 解析、去重、Spark 清洗与发布（真实 PySpark）。 |
| `scripts/` | 缺口报告、数据检查、审计与保全等可复用脚本。 |
| `tests/` | 前端 Node tests 与 pytest；API 集成测试请求本机 8000。 |
| `docs/`、`README.md`、`V3_PROGRESS.md` | 阶段报告、缺口报告、计划与总入口文档。 |
| `public/geo/` | 四市官方区县边界 GeoJSON，是区县覆盖率的分母。 |
| `.runtime/`、`data/warehouse/`、`backups/`、`outputs/` | 被 git 忽略的运行产物、备份与证据；正式库在 `.runtime/research.sqlite3`。 |

## 5. 数据规则（硬约束，任何任务都适用）

- 缺测一律不补 0、不插值、不推算、不虚构、不用占位数字。地图缺测区县灰色显示，整城无数据时显示正式空态并说明；表格/图表缺项留空或显示「—」，不能把缺失读成 0。
- 只接受真实官方来源（统计局、统计年鉴、统计公报等官方站点/原件）。每个值要能回溯到：官方 URL、原件 SHA-256、页/表/行列位置。原件归档到 `data/warehouse/<批次>/originals/` 或既有证据目录。
- 新核验只信原件原生信息：PDF 文本层按坐标定位、HTML `td` DOM 行列、Excel 原生单元格。禁止用 OCR 猜读、人工转录或模型记忆补值；乱码、扫描件、定位不唯一即拒收。历史上已归档的 OCR 只属于既有 V2 证据，不是新值的核验依据。
- 必须做算术与口径校验：分项合计须与打印总计一致（官方四舍五入误差要在文档中写明，例如 ≤1 元）。出现无法解释的不一致（如分项合计与印刷总计不等）时，整列/整条拒绝入库并记录 warning；不擅改官方数值、不择优挑子项、不用合计倒推分项。
- 自然键去重：同自然键同值不重复写；同键不同值不覆盖已发布事实，只记录冲突/修订警告（例如年鉴修订版）。是否替换须有明确依据并留痕。批内主键与自然键也必须唯一。
- 口径与别名：现行区县分母只取 `public/geo`。重庆旧称按 `REGION_ALIASES` 归并，`src/domain/districtMap.ts` 与 `scripts/district_gap_report.py` 中的映射必须同步。同一区县同年新旧名同时出现时去重并优先保留标准名。非标准行政单元（如綦江区（不含万盛）、万盛经开区、两江新区等口径不同记录）保留在事实库中，但不计入地图色块和覆盖率。
- 不把区县分项（如消费构成）冒充「区县总量覆盖」；地图覆盖只统计可支配收入、消费支出两项总量。市级结构图口径与区县事实表不混。
- `targetRows=8000` 数量达标不等于 `minimumCompleteness=95%` 达标；对外表述必须分别报告数量与结构完整率，缺多少说多少。

## 6. 数据变更流程（增量补数/发布必须走）

固定顺序：**只读盘点 → 备份 → 归档官方原件 → 隔离测试站核验 → 正式站事务发布 → 快照刷新与接口/页面复核 → 同步文档与缺口报告**。

1. 先备份要改的库/文件到 `.runtime/backups` 或既有备份目录并记录哈希；只读盘点不得写生产库。
2. 原件落盘并记录 URL、SHA-256、页/表定位。去重与逐格核验在测试站完成：用唯一的 `.runtime/trial-<批次>-<日期>/trial.sqlite3`，绝不把写代码指向正式库。
3. trial 后必须 verify：官方域名与原件哈希一致；表头、年份列、行标签与数值逐格对应；算术校验通过；自然键与主键零重复；批次计数与暂存行一致；`etl_run` / `fact_source_version` 齐全；测试库保留旧快照且正式库仍未变化。任一项不符即停，不得 promote。
4. promote 用事务写入正式站，保留 `release:<旧快照ID>` 和批次记录；发布成功后才继续。
5. 发布后复核：`pragma integrity_check=ok`、自然键重复 0；`/api/health`、`/api/dashboard`（`datasetVersion`、`cleanedRows`、`coreFactRows`、`targetReached`、`imputedRows`）和 `/api/observations` 抽查新增记录与应拒绝记录；涉及前端时重新构建并打开页面确认。
6. 覆盖发生变化就重跑 `scripts/district_gap_report.py`（生成新日期文件时同步 README 里的链接），并更新 README 顶部当前数字、在 V3_PROGRESS 末尾追加带日期的小节。一次性诊断脚本留在 `.runtime/tmp`；可复用的脚本进 `scripts/` 或 `pipeline/`。

## 7. 前端与交互约定

- 改 `src/` 后的验证顺序：`npm test` → `npm run build` → 重新加载真实浏览器页面核对。只跑单测不算页面生效；后端改动要 `main.py --restart` 后再验证接口。
- 页面验证要看真实浏览器：当前服务实际 URL（默认 `http://127.0.0.1:8000/`，区县地图为 `#/district-map`）、控制台无 error、关键数据来自当前快照。不要只用 curl 或单测就声称 UI 正常。
- 区县地图规则（`src/domain/districtMap.ts`）：图层按钮显示各图层覆盖区县数；覆盖计数先于图形呈现；仅当当前年份有值区县数不足总数一半（`currentCount * 2 < total`）时才自动定位到覆盖最多的年份；并列时选年份更大者，不依赖数组顺序；手动切年或回放会清除自动定位提示；缺测区县灰色，无数据城市给空态说明；保留明细表、逐年历史曲线、AI 分析入口与来源说明；新加控件必须同时写样式，不留裸控件；尊重系统的「减少动态效果」。
- 重试按钮不能用同值重赋值（`@click="city = city"` 不会触发 watch）；新增 reload 计数器并加入 watch 依赖，例如 `watch([city, reload, 数据版本])`。
- 延续现有液态玻璃、主题、减少动画等视觉能力；不无故删功能、不改数据口径；数值标签、缺失态和覆盖率必须真实。

## 8. 边界与安全

- 未经用户明确要求，不做：删除/重建正式库、清空数据、改研究范围或验收口径、批量改写已发布事实、git commit/push、删除原始证据或日志、覆盖快照。
- 不动 `.env` 及其中的秘密；不在输出里打印密码或连接串。被忽略的目录（`.runtime/`、`dist/`、`backups/`、`data/warehouse/`、`outputs/` 等）不要提交。
- 清理临时目录前先用 `git ls-files`、`git check-ignore`、`.git/info/exclude` 逐项确认，并解析出绝对路径；只删确认未被跟踪的工具产物，不删 `task_plan.md`、`progress.md`、`findings.md` 等规划文档；拿不准就保留。需要移动/删除时先备份并校验哈希。
- 不因权限、临时目录等环境问题改业务源码；先隔离 `TEMP`/`TMP` 或换可控目录验证。不改与当前需求无关的文件，不顺手重排或格式化。

## 9. 交付标准

- 改了代码：相关测试、类型检查/构建通过，并完成真实页面或接口读回验证。
- 改了数据：第 6 节流程走完，接口实测值、数据库计数、文档三者一致；未填的缺口如实列出。
- 最终回复用中文，简洁说明：改了什么、怎么验证的（命令与真实结果）、还剩什么未完成或有什么风险。失败或没做的事直接说，不承诺未验证的结果。
- 进度记录：只在 `V3_PROGRESS.md` 末尾追加带日期的新小节，不改写历史小节；README 顶部是当前口径，数据或功能改变必须同步。本文件只放长期稳定规则，不写流水账和易变数字。
