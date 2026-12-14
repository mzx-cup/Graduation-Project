# V3 实施进度与真实测试记录

> 2026-12-13 补充：下文记录 V3 当时的阶段结果。当前 SQLite 看板已支持正式期和历史扩展期切换，实测范围及记录数量见 [README](README.md#当前看板与统计范围)。前端范围切换不代表数据验收或 MySQL 发布已完成。

执行依据：`docs/V3_PLAN.md`。当前阶段：**S0完成；S1阻塞已记录；S2本轮成果已交付，端年结构与最终审定仍未完成**。更新日期：2026-11-26（Asia/Shanghai）。

## 阶段状态

| 阶段 | 状态 | 说明 |
|---|---|---|
| S0 仓库审查 | **完成** | 基线已复现、备份可恢复、差异清单已形成 |
| S1 历史范围与试采 | **本轮已实施，关卡A部分受阻** | 双范围/112历史复核/官方试采/待确认矩阵已交付；四市区县长序列原件不足，未准许批采达标 |
| S2 市级主面板 | **本轮交付，仍有缺口** | 52年度/208总量齐全；2014—2024金额候选齐全；2013/2025结构缺160格，待审892格；尚未发布MySQL |
| S3 区县与补量 | 未正式验收 | S2预采区县草稿622键；区县矩阵未冻结，8000/95%仍未通过 |
| S4 工程发布 | 未开始 | 本次隔离重跑为V2基线验证，不是V3发布 |
| S5 分析模型 | 未开始 | 复现旧模型，不当作V3重训和稳定性验收 |
| S6 前端联动 | 历史联动未开始 | S2已做性能修复和真实浏览器回归；双范围/区县联动仍待S6 |
| S7 交付整理 | 未开始 | 论文素材和最终验收包后续实施 |

## S0 / 实际执行日期：2026-11-26

### 已完成任务

- 完整阅读 `docs/V2_PLAN.md`、`docs/V3_PLAN.md`、根目录README。根目录无同名计划，使用现有真实路径，不复制另造两份文件。
- 审查现有Python/Spark、实际MySQL schema、FastAPI、Vue/Pinia/ECharts及组件、配置和测试；全量盘点数据文件、解析CSV/JSON/JSONL，保留来源与产物SHA256。原件图片/PDF未在S0逐页逐格重审。
- 保留既有架构，未改变主业务代码、发布事实、原始19个CSV、正式验收口径或V3计划原文。
- 因无Git仓库，采用代码/数据压缩备份和数据库逻辑备份；逐文件读回校验压缩包。
- 在独立MySQL测试库实际恢复五张表，行数和全部行内容摘要与原库一致。
- 在备份下隔离工作副本、测试库中实际执行原V2 Spark流程、旧数据重建与验证；没有向活动库发布新版本。
- 输出架构、文件和表盘点、P0/P1/P2遗留清单、回滚步骤与S1交接，见 `docs/V3_S0_AUDIT.md`。

### 实际修改文件与理由

| 文件 | 修改 |
|---|---|
| scripts/s0_baseline.py | 新增可重跑的代码/数据备份、MySQL逻辑备份、实际schema/全数据盘点、隔离恢复验证工具；凭据不写日志或argv |
| scripts/s0_rehearsal.py | 新增隔离V2重跑工具，检查事实内容、模型分组、旧产物、活动库与原数据不变 |
| scripts/s0_risk_probe.py | 新增真实Spark内存探针，记录待审数据、未知指标/单位/统计量仍被V2接受的缺口；不是V3验收通过用例 |
| docs/V3_S0_AUDIT.md | 新增真实架构/数据库/数据/风险和恢复报告 |
| V3_PROGRESS.md | 本阶段执行记录 |
| README.md | 增补S0状态、工具、备份和573/381/192口径说明；保留V2历史结果 |
| .gitignore | 排除backups目录，避免将恢复工件误纳入后续版本管理 |

`outputs/v3/s0/`为生成的盘点与测试证据；`backups/v3_s0/20261126-013540/`为实际备份、恢复与隔离重跑工件。两者未当作新研究数据。

### 真实基线与数据计数

- 活动库：127.0.0.1:3307 / urban_rural_research；版本 `698891f2-e733-47c2-bb76-c78a924de4b3`。
- 实际表行数：fact_observation=573；dataset_snapshot=1；fact_source_version=3331；etl_run=6；quality_issue=0。3331是跨运行来源版本，不能算3331条独立事实。
- V2输入769；正式期候选657；去重84；历史移出112；拒绝0；发布573。此为V2既有运行指标，本轮隔离重跑再次复现。
- 发布573中，市级500、区县试采73。381待逐格复核（结构308、区县73）；192沿用V2已核验标签。本轮未执行新的人工作业将待审变成已核验。
- 正式2020—2025当前发布573，不等于V3最终有效数；按V2已有标签暂估192。正式市级总量96/96；现有消费结构264/384=68.75%包含待审，已核验标签子集64/384=16.67%。不能把100%核心总量覆盖说成所有数据95%通过。
- 拓展2013—2025尚未在当前DB/API独立发布；本次仅盘点归档52个城市年度、历史2013—2019年112个收支候选。112未经S1口径与来源复核，**不加到正式573中宣称685条有效数据**。
- 8000缺口：V2发布口径7427；仅按V2已核验标签暂估7808。全体居民/季度/区县最终准入与完整率期望矩阵仍待冻结，未生成虚假的最终完整率。
- 本阶段新增官方原件：0；未重新联网下载，不沿用历史HTTP403状态当作本日重新实测。网络获取与合法替代来源调查属于S1。

### 实际命令、退出状态与证据

| 实际执行 | 退出状态 / 结果 | 证据 |
|---|---|---|
| `.venv/bin/python scripts/manage.py status` + SQL只读盘点 | 0；MySQL/API/Vue监听，五表计数、当前版本已读取 | outputs/v3/s0/database_inventory.json |
| `.venv/bin/python scripts/s0_baseline.py capture` | 0；工作区、来源、V2产物、SQL及行快照备份；逐文件和备份校验通过 | backups/v3_s0/20261126-013540/backup.json、files.json、database.json |
| `.venv/bin/python scripts/s0_baseline.py verify-restore --path backups/v3_s0/20261126-013540` | 0；恢复到新库，五表全部行摘要匹配 | outputs/v3/s0/restore.log；备份目录restore_verification.json |
| `.venv/bin/python scripts/s0_baseline.py inventory` | 0；19个原始CSV及其余数据已盘点，无CSV/JSON/JSONL解析错误 | outputs/v3/s0/data_inventory.json、baseline_summary.json |
| `npm run build` | 0；vue-tsc与Vite构建通过 | outputs/v3/s0/build-initial.log |
| `.venv/bin/python -m pytest tests -q` | 0；7 passed in 7.16s，真实Spark/API | outputs/v3/s0/pytest-initial.log |
| `python3 scripts/check_data.py` | 0；历史面板/来源SHA/修正锚点/CSV一致性通过 | outputs/v3/s0/data-check.log |
| `python3 scripts/check_source_ocr.py` | 0；328项OCR一致+8项既有人工锚点通过 | outputs/v3/s0/ocr-check.log |
| 首次 `.venv/bin/python scripts/s0_rehearsal.py --backup ...` | **1**；Spark和旧数据验证已完成，旧JSON字节语义全等检查因42处派生浮点尾差失败 | outputs/v3/s0/rehearsal-initial-failure.log、legacy-rebuild-differences.json |
| 第二次同一隔离演练命令 | **0**；仅派生score/weights采用预先明确1e-10绝对误差；事实/来源精确，模型复现通过 | outputs/v3/s0/rehearsal.log；备份目录rehearsal_verification.json、legacy_float_differences.json |
| `.venv/bin/python scripts/s0_risk_probe.py` | 0；诊断记录V2接受待审/未知字典项，拒绝2019；这说明缺口，**不是**这些缺口已修复 | outputs/v3/s0/risk-probe.log、risk_probe.json |

第二次隔离运行ID：`90243576-fd86-48ae-baac-b0390a28c80f`。真实Spark输出573条、模型48观测、k=3、轮廓0.8533853836919065、聚类分组与V2一致。重建旧JSON的原始金额和来源精确相等；42处衍生尾差最大2.842170943040401e-14。保留首次失败，未将其改写成从未失败。

隔离运行使用备份下的工作副本和测试库，当前活动库五表摘要及273个已归档data/public文件哈希保持不变；原版本未被替换。测试库在演练后含新增测试运行记录，恢复应使用不可变SQL备份，而不是复制测试库当前状态。

### 优先遗留问题及未执行项

P0：双研究范围配置尚未贯穿Spark/API/前端；381待审与已核验未分开验收计数；无冻结期望矩阵和严格指标/单位/地区字典；来源冲突自动选主而未显式审定；新增原件获取和口径调查未实施。

P1：数据库历史快照查询、幂等增量迁移、DB/文件发布一致性和故障注入测试；结构分母、缺年差分/空值；模型scaler参数、稳定性和敏感性；前端双范围/阶段/区县联动和带版本导出。

未执行：S1—S7新增功能、网络重采、OCR逐格复核、正式库重新发布、V3最终8000/95%验收、事务故障注入和浏览器交互验收。S0构建/API/Spark通过不能替代这些测试。

### 决策与下一阶段

S0退出条件达成；本阶段没有必须由用户决定才能完成的阻塞。用户已明确允许不同区县、期间、指标真实记录，不再重复请求该口径。

下一步S1按P0顺序：保留2020—2025正式视图，增加2013—2025拓展配置；逐条复核112条历史候选及2013/2019/2022/2025代表年表注；建立标准指标、核验状态、来源可得性与待确认的区县期望矩阵；四市分别真实试采。历史正式纳入8000、全体/季度准入与最终分母按V3计划另行记录依据，不默认已获导师批准，不降低8000/95%标准。

### S0收尾保全检查

实际执行只读五表内容摘要与备份对照、归档文件SHA256对照，退出0。证据：`outputs/v3/s0/final_preservation_check.json`。活动库五表、应用代码/配置、两版计划及273个已归档data/public文件保持不变；备份中原有文件仅README与.gitignore发生本阶段明确记录的增补。新增的S0工具与报告均单独保留。


## S1 / 实际执行日期：2026-11-26

### 已执行与边界

按P0实施，保留原技术架构与正式2020—2025；拓展2013—2025只用于独立审计，不默认获准计入正式8000。详细证据与区县缺表申请清单见 [S1报告](docs/V3_S1_REPORT.md)。

1. 实际创建动手前备份 `backups/v3_s0/20261126-121400/`，本次无活动库发布。
2. 双范围配置、14项采集指标、阶段窗口、禁止待审/派生/重复计目标；新增配置校验、Spark范围参数及 `/api/research/scopes` 元数据。旧业务API/前端仍为正式V2，历史查询未发布；旧pipeline.run的V3严格验收门禁尚待后续修复。
3. 历史112个唯一总量完成8份原件/OCR哈希、表头/元单位/年列/城市行和值核对；6格沿用已有人工例外，非本轮重做人工作业。复核账本SHA：`9a4c47b160cf625edbcf2641dc69e18fe48373076a05b00fbc9732501a3ec688`。新增正式数据0。
4. 真实下载25项证据（包括目录和说明）、5个HTTP403、2个失败，均记录实际URL/时间/异常；没有把403断言为登录问题，没有购买第三方表。重庆调查年鉴目录提示登录及每表2金币，只取得目录不计事实；旧CNKI海外书目404，尚未确认可用授权入口，无需让用户盲目登录。
5. 官方试采北京280、天津131、国家2017结构96、松江全体28，合535候选，511唯一键，相对旧档案最多228潜在新增键；全部待审且在独立trials目录，不触发旧发布。天津2023城镇消费9格未通过OCR，继续留缺；155处来源数值差异待审，原主值不覆盖。
6. 市级可得性草案1456格（正式672），112历史复核+192旧核验+308旧待审+200试采待审+644未取得；区县与全体/季度最终准入分母待确认。矩阵未取得槽位保留空白，不认定官方未发布。
7. 真实Spark范围审计：正式657→573（84重复）、拓展769→685（84重复），已核验标签子集192/304，目标缺口7808/7696，未达8000/95%。381条待审或非已确认市级矩阵记录仍存在，未改UI显示假达标。
8. 新增可双击的`启动项目.command`、HTML在file:打开时的中文运行提示、README启动说明；实际localhost正常加载并完成城市筛选/重置验证。直接file:被浏览器策略阻止，未做该提示页的实际浏览器验收。

### 实际修改与输出

- `config/research.json`、`backend/research.py`、`backend/s1_metadata.py`、`backend/app.py`、`pipeline/cleaning.py`：双范围配置/校验/审计元数据，保留正式默认。
- `pipeline/prepare.py`：允许审计输出到独立路径；出版年从来源推断，未知0，不再一律2026，不将数据年当版次年。
- `pipeline/review_history.py`、`scope_audit.py`、`source_fetch.py`、`pilot_beijing.py`、`pilot_tables.py`、`pilot_songjiang.py`、`build_s1_catalog.py`：历史核对、真实Spark审计、受控下载、OCR候选与去重/冲突/可得性目录。
- `scripts/s1_preservation.py`、`tests/test_research_scopes.py`及原API/Spark测试增补：保全与真实回归。
- `启动项目.command`、`index.html`、README、S1报告和本进度：启动可用性及如实交付。
- `data/raw_v3/s1/`保存原件/目录/OCR/裁图；`data/trials/s1/`保存候选；`data/manifests/`保存逐格历史、535行候选CSV、可得性、来源差异和审计摘要；`outputs/v3/s1/`保存测试日志。

### 真实执行结果

| 执行 | 实际结果 | 证据 |
|---|---|---|
| 动手前s0_baseline capture | 0，代码/数据/SQL备份并读回核验 | backups/v3_s0/20261126-121400/backup.json |
| pipeline.review_history | 0，112唯一历史金额，正式增加0 | historical_review_112.csv、historical_review_summary.json |
| 4类官方采集器，OCR两次/裁行/年列与求和核对 | 0，535候选、511键，全部待审；天津9格拒收 | data/trials/s1/、各raw_v3复核JSON |
| pipeline.build_s1_catalog | 0，可重复用缓存证据生成CSV，155差异保留 | outputs/v3/s1/catalog.log、data/manifests/ |
| pipeline.scope_audit | 0，真实Spark3.5.8，两范围573/685，不发布 | outputs/v3/s1/scope-audit.log、scope_audit.json |
| pytest tests -q | **0，17 passed in 10.37s** | outputs/v3/s1/tests.log |
| npm run build | 0，vue-tsc/Vite通过 | outputs/v3/s1/build.log |
| check_data.py | 0，旧历史面板、SHA、金额和CSV一致 | outputs/v3/s1/data-check.log |
| check_source_ocr.py | 0，328数值及8既有人工锚点一致 | outputs/v3/s1/ocr-check.log |
| compileall backend/pipeline/tests；zsh -n 启动项目.command | 0，Python/启动脚本语法检查通过 | 实际终端执行，无单独日志 |
| s1_preservation.py | 0，五表全部行摘要一致、275原有文件哈希一致 | outputs/v3/s1/preservation.json |
| 本机浏览器localhost | 实际首页加载，取消北京指标变化、重置恢复四市成功 | 本轮浏览器AX记录；未保存截图 |

实际开发失败未掩盖：北京第一次候选置信筛选未取得可用候选，修正为双OCR匹配且仍标待审；国家表整图抽取不足，增加裁行再识别；目录构建字符串/float减法失败，显式数值转换后重跑成功。浏览器checkbox语义选择器首次无匹配，读取当前AX后点击成功；file:因安全策略拒绝访问，未绕过。

### 阶段退出与下一步

S1按“通过关卡A或明确记录阻塞”的要求交付本轮工程和试采；**关卡A未整体通过**，不声称区县批量路径或8000保障已落实。待确认草案固定市级城乡年度14项矩阵，区县名单与适用性不造填，见S1报告具体缺表表格。

后续S2可复用已取得北京/天津/国家表模板，逐格审定、处理精度/修订冲突，补市级长期面板与2025结构；S3先解决重庆调查年鉴原件授权、北京有效原件及天津住户调查表，验证早中近年后再批采。若需要登录，必须先定位有效目标书目/表页，再请用户接管登录；没有绕过权限或要求用户在聊天中提供密码。当前不降低8000或95%标准。


## S2 / 实际执行日期：2026-11-26

详细实现、来源、失败与续跑步骤见 [S2报告](docs/V3_S2_REPORT.md)。本轮不是最终数据验收，不将草稿数显示为已达8000。

### 完成的实际工作

- 动手前真实备份`backups/v3_s0/20261126-130141/`，保留Python/Spark/MySQL/FastAPI/Vue架构、正式2020—2025、目标8000及95%。
- 编写跨阶段URL/SHA采集缓存、实际目录发现、有限重试/90秒传输预算、OCR新图缓存、PDF分页文本缓存、按相关来源和代码/输出指纹续跑及进程锁。已联网取得51个新HTTP证据、复用27个、浏览器快照3个；1个受限、2个失败保留。目录与未解析原件不算数据事实。
- S1的535候选完成SHA、类型/单位/年份/粒度复核；398条有另一来源金额支持。原155差异145处精度兼容、10处超舍入仍待修订依据；全部来源累计256个不同金额版本关系保留，未取平均或覆盖原主值。
- 自动从国家历年实际目录发现45个表，批量抽取1016个结构候选；异常按裁行、官方原生表及原图目读处理。重点原图复核天津2023城镇、上海2022农村、重庆2014城镇3组共27格，并保存逐项金额、原件SHA和原因。
- 正常浏览器可直接读取北京2025官方原页，无需登录：脚本解析8个城乡收入分项及16个城乡消费分项；上海DOM表批量补2021城镇消费缺项。3个快照明确标记非原始HTTP字节，保存获取方式/URL/时间/SHA。没有伪装成HTTP下载成功。
- 核实上海实际目录，记录C0926/C0928不能作为近年农村分类金额的旧线索更正；此前失败请求没有生成已发布事实。
- 取得重庆三册年鉴、武隆两册资料汇编、门头沟两册年鉴；原生解析重庆2023/24区县收支与2022—24市级结构、北京多个区县及门头沟2015起历史收支。扫描册未解析不计量，2023门头沟PDF仍传输失败。
- 实际检查当地2015口径起点、纯收入/现金收入/百分比区、地区别名、綦江不含万盛、农村调查不足50户未汇总发布、空白农村年份；保留问题，不擅删分母或补零。
- 生成52行年度面板、208金额逐项来源、完整1456格矩阵及缺表清单；全部208总量与原档案精确相同。
- 修复前端动态大模糊背景、多层backdrop、鼠标布局读取、屏幕外画布、deep watch与重复resize负担；保留玻璃表面、主题、反光和交互动画，真实浏览器检查筛选/重置/放大/收起。

### 真实数量与未达标

| 口径 | 实际结果 |
|---|---|
| Spark来源版本 | 3261输入/接受，1280重复，1981唯一草稿；预采集排除及解析异常另存，不宣称原件全通过 |
| 正式2020—2025市级 | 608/672槽位有金额；284证据校验子集、324待最终审定、64缺失；96/96收支总量 |
| 拓展2013—2025市级 | 1296/1456槽位有金额；404证据校验子集、892待最终审定、160缺失；208/208收支总量 |
| 中间年份 | 2014—2024每年112/112槽位已取得候选金额，不表示全体逐格审定 |
| 端年缺失 | 2013结构96；2025结构64（上海24、天津24、重庆消费16）；北京2025结构24已齐 |
| 区县 | 622唯一草稿：重庆436、北京158、上海28，未按待冻结区县矩阵验收 |
| 全体居民 | 317草稿，与区县统计有交集，不能相加凑数，不混为城乡 |
| 活动数据库 | **仍573事实/1快照/3331来源版本/6运行/0质量问题，全部行摘要不变** |

284/404沿用旧核验标签并加入本轮直接证据校验；不等于V3最终审核已过。按正式市级证据子集保守计算仍距8000至少7716，区县/全体准入与最终95%分母未冻结；正式与历史范围不混算。

### 真实验证记录

| 执行 | 实际结果 / 证据 |
|---|---|
| `pipeline.acquisition nbs`、`ocr_cache`及原生PDF/DOM采集器 | 成功取得/复用原件，失败URL和原因持久化；acquisition_progress.json/.csv、各候选和异常JSON |
| `pipeline.s2_resume` | 8个处理阶段实际执行；最后Spark3.5.8产CSV/Parquet，未写MySQL；resume-final.log及各阶段日志 |
| 第二次同一续跑命令 | 全部`cached; no re-analysis`，没有新OCR/Spark；resume-cached-final.log |
| `pipeline.report_s2` | 实际生成逐事实进度、160缺格、后续任务；collection_progress_s2.csv、s2_collection_summary.json |
| `pytest tests -q` | **0，33 passed in 6.47s**；outputs/v3/s2/tests.log |
| `npm run build` | 0，vue-tsc/Vite通过；outputs/v3/s2/build.log |
| 旧数据/OCR检查 | 0，328数值和8旧人工锚点/来源SHA一致；data-check.log、ocr-check.log |
| `pip check`、Python编译、zsh脚本语法 | 0；pip-check.log，另两项实际执行无单独日志 |
| `s2_preservation.py` | 0，五表全部行摘要及620个受保护原有文件SHA一致；preservation.json |
| 浏览器性能对照 | 10秒可见概览：帧间隔P95 39.4→16.8ms，超33ms帧65→3；render-probe.json；仅本机单次调度采样 |
| 浏览器交互 | 首页、城市筛选/重置、图表放大/收起正常，检查控制台无error；本轮工具记录，未造截图 |

保留实际开发异常：初次NBS定位/置信不足，未降低核验门槛凑量；改裁行与记录的原图异常核对。首次区县发现遗漏onclick/直接PDF，现已支持；首次长传输停止自有进程并记录后加预算续跑，两册成功、第三册失败。初期索引遗漏旧区县staging导致武隆2024重复下载一次，现扩展索引并增加成功缓存不联网测试，重复原件未加事实数。浏览器工具沙箱初次getAnimations探针不支持，改为显式开发诊断采样，实际结果单独保存。

### 交付文件与后续接续

- 自动采集：`pipeline/acquisition.py`、`ocr_cache.py`、`extract_nbs_s2.py`、`pdf_text_cache.py`、`discover_districts_s2.py`、`collect_*_s2.py`；修正`collect_beijing_2025.py`严格区分城乡/全体。
- 审计/管道：`review_s2.py`、`build_panel_s2.py`、`s2_resume.py`、`report_s2.py`；`backend/s1_metadata.py`为`/api/research/scopes`增补明确离线S2摘要及CSV哈希验证，旧业务API范围未扩大。
- 前端：`App.vue`、`ChartView.vue`、`styles/_performance.scss`、`style.scss`；开发态可选`dev/performanceProbe.ts`，生产构建不加载。
- 依赖：实际安装并锁定pdfplumber0.11.9/pdfminer.six20251230/pypdfium2 5.15.2，用于原生PDF解析；未替换现有架构。
- 结果：`data/processed/v3/s2/`、`data/manifests/*s2*`及acquisition_progress；原件/快照/OCR在`data/raw_v3/s2/`。
- 保全/测试：`scripts/s2_preservation.py`、`tests/test_s2_collection.py`及API用例；所有真实日志在`outputs/v3/s2/`。

下一次先读`docs/V3_S2_REPORT.md`及`s2_collection_summary.json`，运行`.venv/bin/python -m pipeline.s2_resume`验证缓存，然后只处理P0缺口：2013结构96与2025结构64、892条拓展市级待审、来源冲突审定、重庆扫描册定向OCR、天津区县住户表、门头沟2023显式重试、区县/全体矩阵。S4事务发布与S6前端历史联动未实施。无需盲目登录；真正遇到有效目标认证页时按用户要求移交。
