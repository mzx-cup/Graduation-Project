"""Build and open the local research application."""
import argparse
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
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
    subprocess.run([npm, 'run', 'build'], cwd=ROOT, check=True)


def open_when_ready(server, url):
    while not server.started and not server.should_exit:
        time.sleep(0.25)
    if server.started and not server.should_exit:
        webbrowser.open(url)


def start_local_model_server(vulkan=False):
    try:
        with socket.create_connection(('127.0.0.1', 11434), timeout=0.4):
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
    env = {**os.environ, 'OLLAMA_HOST': '127.0.0.1:11434', 'OLLAMA_NO_CLOUD': '1',
           'OLLAMA_MAX_LOADED_MODELS': '1'}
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--no-browser', action='store_true')
    args = parser.parse_args()
    interpreter = project_python()
    if interpreter.is_file() and Path(sys.prefix).absolute() != interpreter.parent.parent:
        try:
            code = subprocess.call([str(interpreter), '-X', 'utf8', str(ROOT / 'main.py'), *sys.argv[1:]], cwd=ROOT)
        except KeyboardInterrupt:
            code = 130
        raise SystemExit(code)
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
    url = f'http://127.0.0.1:{settings.api_port}/'
    print(f'城乡之间 · {url}  |  Ctrl+C 停止服务', flush=True)
    server = uvicorn.Server(uvicorn.Config('backend.app:app', host='127.0.0.1', port=settings.api_port))
    if not args.no_browser:
        threading.Thread(target=open_when_ready, args=(server, url), daemon=True).start()
    model_server = start_local_model_server(settings.ollama_vulkan)
    try:
        server.run()
    finally:
        if model_server is not None and model_server.poll() is None:
            model_server.terminate()
            model_server.wait(timeout=10)


if __name__ == '__main__':
    main()
