#!/bin/zsh
set -e
PROJECT_DIR="${0:A:h}"
cd "$PROJECT_DIR"
if [[ ! -x .venv/bin/python ]]; then
  print '缺少项目 Python 环境，请先按照 README 安装依赖。'
  read 'reply?按回车退出：'
  exit 1
fi
if ! .venv/bin/python scripts/manage.py start; then
  print '启动失败，详细日志在项目 .runtime 目录。'
  read 'reply?按回车退出：'
  exit 1
fi
/usr/bin/open 'http://127.0.0.1:5173/'
print '服务已启动。关闭此终端窗口后，项目服务仍会继续运行。'
