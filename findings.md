# 调研
现有 Vue/TypeScript/ECharts + FastAPI/MySQL，保留正式研究数据口径。参考 Apple Meet Liquid Glass 与 XFlexDev/liquidglass。Ollama 官方 Qwen2.5 有 1.5B 与 3B 标签。

保留 Vue 3／TypeScript、ECharts 与 FastAPI。SQLite 支持本地开箱启动，原 MySQL 配置仍受支持。预测采用 2026 年前观测的线性外推，本地模型解读趋势。Apple 与开源参考取导航层、透明度和边缘位移设计。

侧栏断点中的固定宽度和隐藏规则会覆盖收起状态。高德可按 adcode 查询区县边界，需要申请 Key。

第三轮 Spark 日志定位为 JDK 24 的 Subject.getSubject 异常。项目现有 JDK 17。地图边界来自阿里云 DataV，指标仅取正式已发布事实。模型样例正确给出差额 25，却将 25/150 误报为 20%，应限制它只做解读。

笔记本 Ryzen 7 7735H（8 核 16 线程）、约 16 GB 内存、RTX 4060 Laptop 实测 8188 MiB 显存；采样时约 4.5 GiB 显存可用。安装 Qwen3 4B Instruct 及官方 Vulkan 运行库进行验证。

本机 Python 解释器有多套。已创建项目 .venv（Python 3.13），安装 uvicorn 0.46.0；main.py 启动时优先交给项目解释器。Qwen3 Instruct 保留用于普通回答，独立下载支持思考的 Qwen3 4B。

第七轮：Metabase 的图表下钻及筛选传递、Superset 的交叉过滤及同筛选导出、Evidence 的数据叙事页面。角色动画参考 oneko.js，项目角色采用原创建模 CSS，保存于现有本机浏览器外观配置。

第九轮：Grafana 在时序图标注事件，Observable Framework 支持滑块回放和时间范围刷选，Reladiff 可比较数据版本之间的记录差异。

第十轮：数据库只有一个可对比的正式版本，失败作业与独立验证产物不计为发布。旧版 8000 进程的停止动作被自动审批拦截，新版本由 8001 提供验收入口。地图色标按城市、图层和适用人群计算 2020—2025 全窗口范围。
