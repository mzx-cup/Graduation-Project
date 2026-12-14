"""Read-only preflight for the local research dashboard."""
import importlib.util
import json
import shutil
import subprocess
import sys
import urllib.request


def check(root):
    failures = []

    def status(label, ok, optional=False):
        print(f"[{'OK' if ok else 'WARN' if optional else 'FAIL'}] {label}")
        if not ok and not optional:
            failures.append(label)

    print("城乡之间 · 本机环境自检")
    status(f"Python {sys.version.split()[0]}", sys.version_info >= (3, 10))
    node = shutil.which("node")
    version = subprocess.check_output([node, "--version"], text=True).strip() if node else ""
    status(f"Node.js {version or '未安装'}", bool(version) and tuple(map(int, version.lstrip("v").split(".")[:2])) >= (22, 12))
    for name in ("vite", "vue", "@tanstack/vue-table", "echarts"):
        status(name, (root / "node_modules" / name / "package.json").is_file())
    for name in ("fastapi", "sqlalchemy", "pydantic_settings", "uvicorn", "pyspark"):
        status(name, importlib.util.find_spec(name) is not None, optional=name=="pyspark")
    status("已构建首页", (root/"dist/index.html").is_file(), optional=True)
    try:
        from .config import settings
        from .database import Session
        from .models import DatasetSnapshot
        from .publication import dashboard_view
        if settings.uses_sqlite and not settings.sqlite_path.is_file():
            status("本机尚未初始化 SQLite，首次运行后再检查", False, optional=True)
        else:
            with Session() as db:
                release = db.get(DatasetSnapshot, "research")
                if not release:
                    status("缺少已发布研究快照", False)
                else:
                    data = dashboard_view(release.payload)
                    meta = data["meta"]
                    actual = [(r["city"],r["year"]) for r in data["records"]
                              if meta["defaultStart"] <= r["year"] <= meta["defaultEnd"]]
                    expected = {(c,y) for c in meta["cities"] for y in range(meta["defaultStart"],meta["defaultEnd"]+1)}
                    status(f"正式期城市年度观测 {len(actual)}/{len(expected)} · {release.version}",
                           set(actual)==expected and len(actual)==len(expected)==24)
        java = settings.spark_java_home
        status("Spark Java 可执行文件", any((java/"bin"/f).is_file() for f in ("java","java.exe")) if java else bool(shutil.which("java")), True)
    except Exception as exc:
        status(f"发布快照或依赖检查失败 ({type(exc).__name__})", False)
        return 1
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(settings.ollama_url+"/api/tags",timeout=3) as response:
            names = {m["name"] for m in json.load(response)["models"]}
        for model in sorted({settings.ollama_model,settings.ollama_chat_model,settings.ollama_thinking_model} - {None, ""}):
            status("本地模型 "+model, model in names, True)
    except (OSError, ValueError, KeyError):
        status("当前未连接 Ollama，普通数据浏览仍可用", False, True)
    return int(bool(failures))
