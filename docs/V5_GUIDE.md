# 城乡之间 · 交互分析与文献核查

## 答辩演示路线

1. 进入 [我的仪表盘](http://127.0.0.1:8000/#/dashboard)，对比 2020—2025 年农村收入趋势与城乡收入比。切换为联动城市，点击上海。确认所有卡片和表格使用同一选择，再重置筛选。切换到单一城市后，排名只在这一个城市内计算。
2. 编辑布局，拖动手柄或用箭头调整顺序。切换半宽和整行，保存命名视图。布局自动保存在本浏览器，命名视图额外保存筛选。切换发布版本后旧视图不能直接恢复。
3. 进入 [数据与来源](http://127.0.0.1:8000/#/data)，拖动指标表头或右边线。透视模式勾选全部显示指标，交换行列。行均值按可用观测等权计算。比值均值不能解释为合计值之比。勾选行仅作用于当前探索，不写入命名视图。
4. 让小蓝画“上海 2021 到 2024 年农村收入折线图”，预览后应用。再依次输入“再加天津”“换成柱状图”，每次应用后再继续。点击沿用提示可退出。整页解读读取仪表盘各图序列，单张图解读从各卡片进入。
5. 在 [文献检索](http://127.0.0.1:8000/#/library) 查“农村居民人均可支配收入”，点击原页核对。检索采用 SQLite FTS5 三字符索引及词组匹配，短词可能漏检。每次最多展示六个不同文档页。PDF 元数据标题可能是排版文件名，请以原件封面为准。模型引用编号对应本次返回列表，需人工复核。扫描图片和表格列错位会影响结果。
6. 在仪表盘底部用累计指数 110 演示购买力。假设期初价格为 100，期末价格累计上涨 10%，期末名义值除以 1.1。该假设不构成各市实际 CPI 证据。

## 重现与维护

在项目根目录激活已有 Python 虚拟环境。首次安装前端依赖运行 `npm ci`，正常启动仍用 `python main.py`。

| 操作 | 命令 |
| --- | --- |
| 原始 PDF 新增或变更后重建本机索引 | `python -X utf8 scripts/index_research_pdfs.py` |
| 接口模型变更后生成 TypeScript 声明 | `npm run api:types` |
| 校验接口声明 | `npm run api:types -- --check` |
| 检查已有 Python 依赖 | `uv pip check` |
| 静态检查 | `uvx --from ruff==0.14.10 ruff check backend/library.py backend/chart_plan.py scripts/index_research_pdfs.py scripts/sync_api.py tests/test_library.py` |
| 离线测试与生产构建 | `python main.py --test` 和 `npm run build` |
| 本地服务、Spark 测试 | 见 [上一版指南](V4_GUIDE.md) |

本地索引位于 `.runtime/research-pages.db`，不随源码分发。更换原件后重建并刷新文献页。原始 PDF 与当前发布数据独立，检索结果可能涉及其他年份或地区。

## 逻辑架构

```mermaid
flowchart TB
  A[Vue 3 页面与路由] --> B[Pinia 城市与年份状态]
  B --> C[ECharts 仪表盘]
  B --> D[TanStack Table 明细与透视]
  A --> E[Vue Query 文献检索]
  C --> F[FastAPI]
  D --> F
  E --> F
  F --> G[SQLite 正式数据]
  F --> H[FTS5 文献索引]
  I[本机 PDF] --> J[pypdfium2 提取与去重] --> H
  F --> K[本地 Ollama 解读]
  F -. OpenAPI .-> L[TypeScript 声明]
  L -. 类型检查 .-> A
```

## 在另一台电脑复现

本机现有虚拟环境允许访问系统包。本轮 Spark 测试运行在 PySpark 4.0.1，仓库 backend/requirements.lock.txt 固定为 3.5.8。系统 pyspark-stubs 3.0.0.post3 要求 PySpark 低于 3.1，不能作为当前运行库的配套类型。uv pip check 只看到了虚拟环境的 4 个包，需同时用 python -m pip check 检查可见系统包。

以下命令在独立目录尝试复现锁文件，不改动当前 .venv。锁文件版本组合仍需在目标机器验证。使用兼容的 Python 和 JDK，首次安装需要网络。

```powershell
uv venv .runtime/repro --python 3.12
uv pip install --python .runtime/repro/Scripts/python.exe -r backend/requirements.lock.txt
uv pip check --python .runtime/repro/Scripts/python.exe
.runtime/repro/Scripts/python.exe -X utf8 main.py --test
```

本轮已在原环境完成 10 项前端、42 项后端离线、5 项 HTTP 和 5 项 Spark 测试。Spark 报告一条 Jupyter 路径迁移警告。生产构建与接口类型一致性检查通过。
