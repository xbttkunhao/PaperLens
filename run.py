"""统一启动脚本：同时启动 FastAPI 后端与 Streamlit 前端。

用法：
    python run.py

说明：
- 后台启动 FastAPI (http://localhost:8000)
- 前台启动 Streamlit (http://localhost:8501)
- Ctrl+C 优雅退出，同时关闭两个进程
"""

import signal
import subprocess
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
API_PORT = "8000"
FRONTEND_PORT = "8501"


def run_backend() -> subprocess.Popen:
    """启动 FastAPI 后端。"""
    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "backend.main:app",
        "--host",
        "0.0.0.0",
        "--port",
        API_PORT,
    ]
    return subprocess.Popen(cmd, cwd=PROJECT_ROOT)


def run_frontend() -> subprocess.Popen:
    """启动 Streamlit 前端。"""
    cmd = [
        sys.executable,
        "-m",
        "streamlit",
        "run",
        str(PROJECT_ROOT / "frontend" / "app.py"),
        "--server.port",
        FRONTEND_PORT,
        "--server.headless",
        "true",
    ]
    return subprocess.Popen(cmd, cwd=PROJECT_ROOT)


def main() -> None:
    print("=" * 60)
    print("  AI Paper Reading Assistant")
    print("=" * 60)
    print(f"  Backend  : http://localhost:{API_PORT}  (/api/health)")
    print(f"  Frontend : http://localhost:{FRONTEND_PORT}")
    print("  按 Ctrl+C 退出")
    print("=" * 60)

    backend = run_backend()
    time.sleep(2)  # 等待后端启动
    frontend = run_frontend()

    def shutdown(*_args) -> None:
        print("\n正在关闭服务...")
        frontend.terminate()
        backend.terminate()
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    try:
        backend.wait()
    except KeyboardInterrupt:
        shutdown()


if __name__ == "__main__":
    main()
