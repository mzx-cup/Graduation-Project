# 城乡之间 · 收入与消费数据研究平台

Vue 3 + TypeScript + Vite + SCSS + ECharts，FastAPI + SQLite / MySQL，Python + **真实 PySpark 3.5.8** 数据管道。正式研究期为四大直辖市 2020—2025 年。前端现在通过 API 读取数据库；不会在服务出错时偷偷回退到静态演示数据。

[V4 分析与答辩操作手册](docs/V4_GUIDE.md) · `python main.py --doctor` 检查环境 · `python main.py --test` 执行离线测试。

## 当前看板与统计范围

默认进入 2020—2025 正式研究期。历史扩展窗口以接口发布范围为准。指标卡默认只计算所选城市齐全的年份，也可选择首尾共有城市或逐年可用城市。缺失的起止年份不会被自动替换。数据表及分城市趋势保留各城市实际观测。

2026-12-13 本机 SQLite 快照 `c5e81ae0-7d47-4814-890d-49a86887104f` 的核对结果如下。新机器、其他数据库或重新发布后的结果可能不同。

| 口径 | 正式期 2020—2025 | 历史扩展 2013—2025 |
| --- | ---: | ---: |
| 指标事实记录，含不同频率 | 4,479 | 6,808 |
| 市级四项收支齐全的城市年度观测 | 24 / 24 | 33 / 52 |
| 汇总面板中的四项收支值 | 96 / 96 | 132 / 208 |

城市年度覆盖率只衡量市级汇总面板。8000 条目标按研究配置的合格记录口径另行验收。接口 `/api/dashboard` 的 `meta.coreCells` 表示面板实际收支格数，`targetCoreCells` 表示可选全窗口目标格数。展示默认值不会改写已发布快照。

运行 `npm test` 检查指标计算。启动服务后，运行 `python -m pytest -q tests/test_dashboard_view.py tests/test_research_scopes.py tests/test_api.py` 检查快照、研究范围、导出和接口。

## V2 历史基线（供首次初始化和复现）

- 清洗后 **573 条真实指标事实记录**，其中市级收支及结构 500 条、重庆区县收入试采 73 条。**尚未达到 8000 条**。
- 核心城乡年度收支 96/96，覆盖率 100%；六年城乡八类消费结构 264/384，覆盖率 **68.75%**。不能据核心覆盖率声称整体达到任务书 95%。
- 24 条城市年度汇总、48 条城市年度城乡模型观测，均不等于独立住户样本。已按用户确认，采用“不同区县、期间、指标的真实记录”计数，见 `config/research.json`。
- Spark 处理 769 条输入：112 条研究期外历史记录移出，84 个重复来源版本去重，保留 573 条。原始 19 个 CSV 未改动。
- Spark MLlib KMeans 对 48 条观测进行探索性聚类；比较 k=2/3/4，固定随机种子42，实际选择 k=3，轮廓系数约0.853。它不是预测准确率。
- 新增结构数据经过整表/裁行 OCR 多次一致、总额定位和分类求和校验；仍有逐格人工复核工作，核验状态保留在数据库和导出文件中。官方来源与算术一致不能保证所有取数均无误。

完整进展、8000 条扩充方案及未完成项见 [第二版计划](docs/V2_PLAN.md)。

## 在本机启动
```powershell
python main.py
```

首次运行需要安装 Python 依赖和 Node.js 22.12+。当前机器已经具备启动依赖。入口会检查并构建前端、启动 FastAPI，然后自动打开浏览器。使用 `Ctrl+C` 停止。首页为 http://127.0.0.1:8000/，数据工程为 http://127.0.0.1:8000/#/pipeline，上传与清洗和 2026 年预测在数据工程页签内，API 文档为 http://127.0.0.1:8000/docs。

### 端口被占用时

启动前 `main.py` 会先探测 `API_PORT`（默认 8000），按情况自动处理，不会再直接报 `[Errno 10048]`：

- 该端口上跑着**本项目的旧实例**：直接复用，提示 `该项目已在运行` 并结束，不重复启动服务。
- 端口被**其他程序**占用：打印占用进程与命令行，然后自动改用下一个空闲端口（如 8001）并提示实际地址。
- 想**结束旧实例重新启动**（改了后端代码时用）：`python main.py --restart`。
- 想**指定端口**：`python main.py --port 8001`，等价于在 `.env` 里设置 `API_PORT=8001`。

只有属于本项目的进程（命令行含 `main.py`、`backend.app:app`）会被自动结束，其他程序一律不动。

### 浏览器自动打开

服务就绪后会调用系统默认浏览器打开页面，控制台打印 `已在默认浏览器中打开。`。如果这台机器的 URL 关联有问题、调不起浏览器，会再退回 Windows 的 `start` 方式；仍然失败时打印 `未能自动打开浏览器，请手动访问：<地址>`，复制该地址即可，不影响服务本身。用 `python main.py --no-browser` 可以完全关掉这个动作（例如在后台或远程终端里启动）。

### 新机器安装与数据库配置

```powershell
python -m pip install -r backend/requirements.lock.txt
```

默认使用 `.runtime/research.sqlite3`，首次启动从项目自带的 V2 清洗产物初始化正式研究看板。需要 MySQL 时，将 `.env.example` 复制为 `.env`，填入运行中的 MySQL 连接及密码。已有带 MySQL 密码的配置也会继续选择 MySQL。正式 Spark 作业需要相应的 Python、PySpark 和 Java 环境。可在 .env 中通过 SPARK_JAVA_HOME 指定 JDK 17，并用 SPARK_PYTHON 指定工作进程解释器。Windows 端的 Parquet 写出使用 PyArrow，清洗、去重与聚类由 Spark 执行。开发前端时可另开终端运行 `npm run dev`，Vite 默认转发到本机 8000 端口。

### 上传与清洗

- 接受 UTF-8 或 GB18030 的 CSV，以及 XLSX 首张工作表。单文件 5 MB、20,000 行、200 个序列。可从页面下载模板。
- 年度表需要年份和数值列，可带城市、区县、城乡、指标与单位。Ollama 用表头和少量样例识别字段。Python 将字段映射应用到整表，统一年份和数值格式，去掉完全重复的记录并报告无法核实的数值。同一组合下每年一条记录。
- 清洗阶段会在页面自动更新。任务结果和字段映射保存在 `upload_cleaning_job`，清洗记录保存在 `uploaded_dataset`。入库后自动刷新 ECharts 和结果表，也可重新打开历史数据。正式看板使用已发布的研究事实。
- 预测以 2026 年前至少三年实际观测做线性回归，展示预测值和相对最后一个训练年度的变化。2026 年及之后的实测值可同图展示。
- [Ollama Windows 下载](https://ollama.com/download/windows)。模型默认 `qwen2.5:1.5b`，可在 `.env` 中用 `OLLAMA_MODEL` 换成已安装的标签。Ollama 默认使用回环地址 `127.0.0.1:11434`（本机端口被占用或保留时，可在 `.env` 中设置 `OLLAMA_PORT`），负责上传时的字段识别，也可以解读选定序列。模型服务不可用时任务会提示失败。

```powershell
ollama pull qwen2.5:1.5b
```

## 数据与复现

```bash
# 重建第一版核验档案（不会写 MySQL）
python3 scripts/build_data.py
python3 scripts/check_data.py
python3 scripts/check_source_ocr.py

# 使用已保存 OCR 证据重建新增结构与区县试采
.venv/bin/python -m pipeline.collect_nbs_structure
.venv/bin/python -m pipeline.collect_district_pilot

# 执行真实 Spark -> Parquet / CSV -> MySQL 发布
.venv/bin/python -m pipeline.run
```

macOS 可从已存官方 URL 清单重新下载和运行 Vision OCR：

```bash
.venv/bin/python -m pipeline.acquire_nbs --download
```

下载失败不会补造数据。2026年四个目标表链接本次没有成功取得，不能据此认定2025年结构未发布。北京2025年官方消费结构已找到网址，但 HTTP 下载403，`pipeline.collect_beijing_2025` 尚未成功，**未计入当前结果**。重庆调查年鉴已找到详细区县结构目录，但部分第三方下载需要登录或付费，未购买也未计数。详见计划书。

输出：

- `data/processed/v2/facts_clean.csv`：当前真实清洗结果，UTF-8 BOM，含单位、口径、来源、核验状态和版本。
- `data/processed/v2/quality.json`、`clustering.json`：实际质量与模型结果。
- `data/warehouse/<运行ID>/`：每次运行 Parquet、CSV、拒绝记录、质量与模型结果。
- `data/raw_v2/`：新增官方原件、OCR、接受行和待复核记录。
- `data/staging/`：采集器输出的规范候选记录，不代表已经通过 Spark 入库。
- MySQL `fact_observation` 保存当前去重事实；`fact_source_version` 保存各次来源版本；`quality_issue` 保存问题；`etl_run` 保存运行过程；`dataset_snapshot` 保存分析快照。

原始第一版数据与304项核验日志见 `data/processed/DATA_REPORT.md`。网页下载区明确标注第一版档案，历史52条评分不用于第二版24条定标。

## 页面与验证

保留液态玻璃、光标反光、主题和减少动画设置、图表放大、高清PNG、城市年份筛选及导出。新增数据工程、实际清洗按钮、阶段耗时、数据库事实查询和导出、结构年度切换（缺项留空）、真实聚类及四条附证据的研究建议。

```bash
npm run build
.venv/bin/python -m pytest tests -q
```

测试包括真实 Spark 对缺失/非有限值/期间错配的拒绝、去重与城市边界，以及当前运行 API 与 MySQL 快照、筛选、分页、CSV和聚类结果一致性。API 集成测试需要本机8000服务处于运行状态。测试合成数据仅在内存中，不写入研究数据库。

## V3 阶段执行

已按 `docs/V3_PLAN.md` 完成 S0 基线盘点与保全；此处不表示 V3 数据或功能已完成。阶段记录见 [V3_PROGRESS.md](V3_PROGRESS.md)，代码/数据库/遗留问题审查见 [S0审查报告](docs/V3_S0_AUDIT.md)。

S0备份为 `backups/v3_s0/20261126-013540/`；已实际恢复到独立MySQL测试库，并在隔离代码副本重跑原Spark作业。活动库与原19个CSV保持不变。S1将支持2013—2025历史拓展，同时保留2020—2025正式口径；S0未更改正式年份。

注意：此阶段的573条是V2发布数，包含381条待逐格复核，不能视为V3最终验收通过数。S0沿用V2已核验标签的子集为192条，仍需后续按V3审核标准复查。

```bash
# 只读盘点当前数据与实际schema
.venv/bin/python scripts/s0_baseline.py inventory --path outputs/v3/s0
# 后续阶段动手前建立新的代码/数据/数据库备份
.venv/bin/python scripts/s0_baseline.py capture
```

恢复脚本仅允许恢复到新的S0测试库，拒绝覆盖活动库或已存在的测试库。`.env`不归档，当前配置须单独保留；详细恢复步骤见S0审查报告。


## S1 双范围与真实试采（2026-11-26）

配置默认正式范围仍为 **2020—2025**；离线 Spark 可选 **2013—2025** 拓展范围。
`GET /api/research/scopes` 提供配置、历史复核与试采摘要。该接口描述研究配置与采集进度。当前发布范围和实际观测请以 `/api/dashboard`、`/api/observations` 为准。

112 条历史总量已完成原件哈希、表头/年份/单位、既有 OCR 和人工例外的复用核对，未计入正式目标。官方试采535行、511个唯一候选事实、相对旧库及历史档案最多228个新增键，均待逐格审定，未发布。正式已核验标签子集仍192条；8000目标未达。

详情、访问失败、区县缺口与复现步骤见 [S1报告](docs/V3_S1_REPORT.md) 和 [阶段进度](V3_PROGRESS.md)。候选CSV为 `data/manifests/pilot_candidates.csv`，缺失矩阵为 `data/manifests/availability.csv`。采集矩阵为待确认草案，不是已获批准的最终验收分母。


## S2 本轮成果与前端性能修复（2026-11-26）

正式范围仍2020—2025；活动MySQL和页面仍读取原573条V2快照。S2独立草稿1981个唯一事实，包含待审/全体/区县，**不是1981条已发布或8000达标**。

- 2013—2025共52城市年度、208收支总量齐全；2014—2024市级14指标城乡金额候选齐全。
- 市级有金额1296/1456格，404为可复用证据校验子集，892待最终审定；尚缺2013结构96、2025结构64。北京2025结构24已补齐。
- 区县草稿622键（重庆436、北京158、上海28），准入矩阵待确认。正式市级证据子集284，尚未达到8000/95%。
- 自动采集支持跨阶段URL/SHA缓存、断点续采、失败清单、PDF原生表与OCR缓存；相同输入/代码/输出的已完成阶段会跳过。原始文件与浏览器快照的获取方式分别标注。
- 前端减少动态背景模糊和重复画布工作，保持玻璃表面/反光/动画。本机10秒对照帧间隔P95从39.4ms降至16.8ms，功能筛选与放大回归通过；不是所有设备的性能承诺。

```bash
# 重放已保存的真实证据；指纹相同会直接命中缓存
.venv/bin/python -m pipeline.s2_resume
.venv/bin/python -m pipeline.report_s2
```

[完整S2报告](docs/V3_S2_REPORT.md)、[逐阶段真实记录](V3_PROGRESS.md)。

- 年度面板：`data/processed/v3/s2/municipal_panel_2013_2025.csv`
- 逐格来源/状态：`data/processed/v3/s2/municipal_availability.csv`
- 逐事实采集进度：`data/manifests/collection_progress_s2.csv`
- 来源版本差异：`data/processed/v3/s2/all_source_conflicts.csv`
- 续跑/缺口摘要：`data/manifests/s2_collection_summary.json`

新增PDF依赖已进入`backend/requirements.lock.txt`，新环境按原安装步骤安装即可。macOS Vision只用于需要新增OCR时；已归档OCR可直接跨平台解析。`/api/research/scopes`的`s2`字段明确是离线草稿及SHA校验，业务API历史查询、V3事务发布和前端双范围仍在后续阶段实施。

区县地图使用阿里云 DataV GeoAtlas 的四个直辖市区县边界（public/geo），与已发布事实按城市及区县名匹配。灰色标示缺测。地图边界与研究统计期可能不同，出现区划更名时需核对口径。

### 本地数据问答

顶栏 AI 伙伴（可在显示与动效设置中切换为悬浮伙伴）可流式对话，支持正式研究及已清洗的上传数据。正式研究默认使用看板城市和年份筛选，提问中明确写出的城市或年份会覆盖相应筛选。支持市级收支、已发布区县记录、部分结构指标及 2026 年线性外推。精确查值和单序列两年比较由后端直接查询或计算。

聊天模型由 OLLAMA_CHAT_MODEL 配置，清洗仍使用 OLLAMA_MODEL。省略聊天模型时使用 OLLAMA_MODEL。后端通过本机 Ollama 端口生成回复。Vulkan 运行库可用时，通过 OLLAMA_VULKAN=1 启用独显。

#### Windows 项目解释器

如果电脑安装了多个 Python，请在 PyCharm 中将项目解释器设为 .venv\Scripts\python.exe。main.py 在检测到该环境时会自动用它启动。依赖应安装进同一个解释器。

    py -3.13 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r backend/requirements.lock.txt
    .\.venv\Scripts\python.exe main.py

#### 深度分析

悬浮窗的「深度分析」默认开启。项目通过 OLLAMA_THINKING_MODEL 选择支持思考的模型，例如 qwen3:4b，普通对话仍用 OLLAMA_CHAT_MODEL。请先向本地 Ollama 下载相应标签。深度回答适合排序、同比、城乡差距、收支关系与缺测分析；界面可展开后端核算的数据表。等待时间会随模型、上下文和问题复杂度变化。
