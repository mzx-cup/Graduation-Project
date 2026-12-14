"""Build and open the local research application."""
import argparse
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def build_frontend():
    index = ROOT / 'dist/index.html'
    names = ('index.html', 'package.json', 'package-lock.json', 'tsconfig.json', 'vite.config.ts')
    inputs = [ROOT / name for name in names]
    inputs.extend(path for directory in ('src', 'public') for path in (ROOT / directory).rglob('*') if path.is_file())
    if index.exists() and all(path.stat().st_mtime <= index.stat().st_mtime for path in inputs):
        return
    npm = shutil.which('npm.cmd' if os.name == 'nt' else 'npm')
    if not npm:
        raise SystemExit('请安装 Node.js 后重新运行 main.py')
    installed = ROOT / 'node_modules/.package-lock.json'
    if not installed.exists() or installed.stat().st_mtime < (ROOT / 'package-lock.json').stat().st_mtime:
        subprocess.run([npm, 'ci', '--no-audit', '--no-fund'], cwd=ROOT, check=True)
    env = os.environ.copy()
    if os.name == "nt":
        # Keep esbuild scratch files in the project when Windows locks system temp.
        temp = ROOT / ".runtime" / "build-tmp"
        temp.mkdir(parents=True, exist_ok=True)
        env.update(TEMP=str(temp), TMP=str(temp))
    subprocess.run([npm, 'run', 'build'], cwd=ROOT, env=env, check=True)


def port_in_use(port):
    with socket.socket() as probe:
        probe.settimeout(0.4)
        return probe.connect_ex(('127.0.0.1', port)) == 0


def serving_this_app(port):
    """True when the port answers with this project's /api/health payload."""
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/health', timeout=2) as response:
            return isinstance(json.load(response).get('status'), str)
    except (OSError, ValueError, AttributeError):
        return False


def listener_pids(port):
    """PIDs listening on a loopback TCP port; empty when they cannot be resolved."""
    if os.name == 'nt':
        output = subprocess.run(['netstat', '-ano', '-p', 'tcp'], capture_output=True, text=True).stdout
        pids = set()
        for line in output.splitlines():
            fields = line.split()
            if len(fields) >= 5 and fields[3] == 'LISTENING' and fields[1].endswith(f':{port}'):
                try:
                    pids.add(int(fields[4]))
                except ValueError:
                    pass
        return pids
    output = subprocess.run(['lsof', f'-tiTCP:{port}', '-sTCP:LISTEN'], capture_output=True, text=True).stdout
    return {int(value) for value in output.split() if value.isdigit()}


def process_command(pid):
    if os.name == 'nt':
        script = f"(Get-CimInstance Win32_Process -Filter 'ProcessId={pid}').CommandLine"
        result = subprocess.run(['powershell', '-NoProfile', '-Command', script],
                                capture_output=True, text=True)
        return result.stdout.strip()
    result = subprocess.run(['ps', '-p', str(pid), '-o', 'command='], capture_output=True, text=True)
    return result.stdout.strip()


def belongs_to_project(pid):
    """Only ever stop processes this project started, never an unrelated service."""
    command = process_command(pid)
    if not command:
        return False
    markers = ('main.py', 'backend.app:app', 'uvicorn backend.app')
    return any(marker in command for marker in markers)


def stop_process(pid):
    if os.name == 'nt':
        subprocess.run(['taskkill', '/PID', str(pid), '/T', '/F'], capture_output=True)
        return
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        pass


def free_port(port):
    """Stop stale instances of this app so a new run can bind the port."""
    for pid in sorted(listener_pids(port)):
        if pid == os.getpid():
            continue
        if not belongs_to_project(pid):
            command = process_command(pid) or '(无法读取命令行)'
            raise SystemExit(
                f'端口 {port} 被其他程序占用，未自动结束：PID {pid}\n  {command}\n'
                f'请先关闭该程序，或在 .env 中把 API_PORT 改成别的端口，'
                f'也可用 python main.py --port 8001 换端口启动。'
            )
        print(f'端口 {port} 被本项目的旧进程占用（PID {pid}），正在结束它…', flush=True)
        stop_process(pid)
    for _ in range(40):
        if not port_in_use(port):
            return
        time.sleep(0.25)
    raise SystemExit(f'端口 {port} 仍被占用，请手动结束占用进程后重试：'
                     f'netstat -ano | findstr :{port}')


def launch_browser(url):
    """Open the app in the user's default browser; report honestly when that fails."""
    try:
        if webbrowser.open(url):
            return True
    except OSError:
        pass
    if os.name == 'nt':
        # Some Windows setups have no usable UrlAssociation for webbrowser's
        # registry lookup but still honour the shell's own "start" verb.
        try:
            if subprocess.run(['cmd', '/c', 'start', '', url], capture_output=True).returncode == 0:
                return True
        except OSError:
            pass
    return False


def open_when_ready(server, url):
    while not server.started and not server.should_exit:
        time.sleep(0.25)
    if server.started and not server.should_exit:
        if launch_browser(url):
            print('已在默认浏览器中打开。', flush=True)
        else:
            print(f'未能自动打开浏览器，请手动访问：{url}', flush=True)


def start_local_model_server(port, vulkan=False):
    try:
        with socket.create_connection(('127.0.0.1', port), timeout=0.4):
            return None
    except OSError:
        pass
    installed = Path(os.environ.get('LOCALAPPDATA', '')) / 'Programs/Ollama/ollama.exe'
    portable = ROOT / '.runtime/ollama-cpu/ollama.exe'
    command = shutil.which('ollama')
    if not command:
        command = next((str(path) for path in (installed, portable) if path.is_file()), None)
    if not command:
        return None
    runtime = ROOT / '.runtime'
    runtime.mkdir(exist_ok=True)
    # This launcher shares the user's model store with other Ollama sessions.
    env = {**os.environ, 'OLLAMA_HOST': f'127.0.0.1:{port}', 'OLLAMA_NO_CLOUD': '1',
           'OLLAMA_MAX_LOADED_MODELS': '1', 'OLLAMA_NOPRUNE': '1'}
    if vulkan:
        env['OLLAMA_VULKAN'] = '1'
    with (runtime / 'ollama.log').open('ab') as log:
        return subprocess.Popen(
            [command, 'serve'], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
            env=env,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0,
        )


def project_python():
    parts = ('Scripts', 'python.exe') if os.name == 'nt' else ('bin', 'python')
    return ROOT.joinpath('.venv', *parts)


def next_free_port(start, attempts=20):
    for candidate in range(start + 1, start + attempts + 1):
        if candidate <= 65535 and not port_in_use(candidate):
            return candidate
    return None


def resolve_port(requested, restart, open_browser):
    """Return a bindable port, reusing a healthy instance or relocating off a busy one."""
    if not port_in_use(requested):
        return requested
    if restart:
        free_port(requested)
        return requested
    if serving_this_app(requested):
        print(f'该项目已在运行，直接复用现有服务：http://127.0.0.1:{requested}/', flush=True)
        if open_browser:
            launch_browser(f'http://127.0.0.1:{requested}/')
        raise SystemExit(0)
    for pid in sorted(listener_pids(requested)):
        command = process_command(pid) or '(无法读取命令行)'
        print(f'端口 {requested} 被 PID {pid} 占用，但没有响应本项目接口：\n  {command}', flush=True)
    fallback = next_free_port(requested)
    if fallback is None:
        raise SystemExit(
            f'端口 {requested} 被占用，且附近没有可用端口。请结束占用进程：'
            f'netstat -ano | findstr :{requested}'
        )
    print(f'已自动改用端口 {fallback}（原端口 {requested} 被占用）。', flush=True)
    return fallback


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--no-browser', action='store_true')
    parser.add_argument('--port', type=int, default=None, help='覆盖 .env 中的 API_PORT')
    parser.add_argument('--restart', action='store_true', help='结束本项目的旧实例后重新启动')
    parser.add_argument("--doctor", action="store_true", help="检查本机依赖、发布数据和本地模型，不启动服务")
    parser.add_argument("--test", action="store_true", help="运行前端与后端离线回归测试")
    args = parser.parse_args()
    if args.port is not None:
        os.environ['API_PORT'] = str(args.port)
    interpreter = project_python()
    if interpreter.is_file() and Path(sys.prefix).absolute() != interpreter.parent.parent:
        try:
            code = subprocess.call([str(interpreter), '-X', 'utf8', str(ROOT / 'main.py'), *sys.argv[1:]], cwd=ROOT)
        except KeyboardInterrupt:
            code = 130
        raise SystemExit(code)
    if args.doctor:
        from backend.doctor import check
        raise SystemExit(check(ROOT))
    if args.test:
        npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
        if not npm:
            raise SystemExit("请先安装 Node.js 和 npm")
        front = subprocess.call([npm, "test"], cwd=ROOT)
        back = subprocess.call([sys.executable, "-X", "utf8", "-m", "pytest", "-q", "tests",
                                "--ignore=tests/test_api.py", "--ignore=tests/test_cleaning.py"], cwd=ROOT)
        raise SystemExit(front or back)
    try:
        import uvicorn
        from backend.config import settings
        import backend.upload_analysis
    except ModuleNotFoundError as exc:
        raise SystemExit(
            f'当前解释器 {sys.executable} 缺少 Python 依赖 {exc.name}。\n'
            f'使用该解释器安装依赖：\"{sys.executable}\" -m pip install -r backend/requirements.lock.txt'
        ) from exc
    build_frontend()
    port = resolve_port(settings.api_port, args.restart, not args.no_browser)
    url = f'http://127.0.0.1:{port}/'
    print(f'城乡之间 · {url}  |  Ctrl+C 停止服务', flush=True)
    server = uvicorn.Server(uvicorn.Config('backend.app:app', host='127.0.0.1', port=port))
    if not args.no_browser:
        threading.Thread(target=open_when_ready, args=(server, url), daemon=True).start()
    model_server = start_local_model_server(settings.ollama_port, settings.ollama_vulkan)
    try:
        server.run()
    finally:
        if model_server is not None and model_server.poll() is None:
            model_server.terminate()
            model_server.wait(timeout=10)


if __name__ == '__main__':
    main()
