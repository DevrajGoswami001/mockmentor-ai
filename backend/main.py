"""Start the local FastAPI backend and Vite frontend together."""

import json
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

BACKEND_DIR = Path(__file__).resolve().parent
ROOT = BACKEND_DIR.parent
FRONTEND_DIR = ROOT / "frontend"
VITE_CLI = FRONTEND_DIR / "node_modules" / "vite" / "bin" / "vite.js"


def _port_is_available(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        try:
            server.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def _is_mockmentor_backend(port: int) -> bool:
    try:
        with urlopen(f"http://127.0.0.1:{port}/openapi.json", timeout=1) as response:
            schema = json.load(response)
    except (OSError, URLError, TimeoutError, json.JSONDecodeError):
        return False
    return schema.get("info", {}).get("title") == "MockMentor AI"


def _choose_backend_port() -> tuple[int, bool]:
    for port in range(8001, 8100):
        if _is_mockmentor_backend(port):
            return port, False
        if _port_is_available(port):
            return port, True
    raise RuntimeError("No available backend port between 8001 and 8099.")


def _choose_frontend_port() -> int:
    for port in (5174, 5173):
        if _port_is_available(port):
            return port
    raise RuntimeError("Ports 5173 and 5174 are both busy; free one and retry.")


def _python_executable() -> Path:
    candidates = (
        ROOT / ".venv" / "Scripts" / "python.exe",
        BACKEND_DIR / ".venv" / "Scripts" / "python.exe",
    )
    return next((path for path in candidates if path.is_file()), Path(sys.executable))


def _wait_for_backend(port: int, process: subprocess.Popen | None) -> None:
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        if process is not None and process.poll() is not None:
            raise RuntimeError("The backend exited before becoming ready.")
        if _is_mockmentor_backend(port):
            return
        time.sleep(0.5)
    raise RuntimeError("The backend did not become ready within 45 seconds.")


def _wait_for_frontend(port: int, process: subprocess.Popen) -> None:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("The frontend exited before becoming ready.")
        try:
            with urlopen(f"http://127.0.0.1:{port}/", timeout=1):
                return
        except (OSError, URLError, TimeoutError):
            time.sleep(0.5)
    raise RuntimeError("The frontend did not become ready within 30 seconds.")


def _stop_owned_process(process: subprocess.Popen) -> None:
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def main() -> int:
    if not VITE_CLI.is_file():
        print("Frontend dependencies are missing. Run `npm ci` in frontend/ first.", file=sys.stderr)
        return 1

    node = shutil.which("node")
    if node is None:
        print("Node.js is not available on PATH.", file=sys.stderr)
        return 1

    managed_processes: list[tuple[str, subprocess.Popen]] = []
    try:
        backend_port, start_backend = _choose_backend_port()
        backend_process = None
        if start_backend:
            backend_process = subprocess.Popen(
                [
                    str(_python_executable()),
                    "-m",
                    "uvicorn",
                    "app.main:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(backend_port),
                ],
                cwd=BACKEND_DIR,
                env=os.environ.copy(),
            )
            managed_processes.append(("backend", backend_process))
        else:
            print(f"Reusing MockMentor backend on port {backend_port}.")
        _wait_for_backend(backend_port, backend_process)

        frontend_port = _choose_frontend_port()
        frontend_env = os.environ.copy()
        frontend_env["VITE_API_URL"] = (
            f"http://127.0.0.1:{backend_port}/api/v1"
        )
        frontend_process = subprocess.Popen(
            [
                node,
                str(VITE_CLI),
                "--host",
                "127.0.0.1",
                "--port",
                str(frontend_port),
                "--strictPort",
            ],
            cwd=FRONTEND_DIR,
            env=frontend_env,
        )
        managed_processes.append(("frontend", frontend_process))
        _wait_for_frontend(frontend_port, frontend_process)

        print(f"MockMentor UI:      http://127.0.0.1:{frontend_port}")
        print(f"MockMentor API:     http://127.0.0.1:{backend_port}/api/v1")
        print(f"API documentation:  http://127.0.0.1:{backend_port}/docs")
        print("Press Ctrl+C to stop only the services started by this script.")

        while True:
            for name, process in managed_processes:
                exit_code = process.poll()
                if exit_code is not None:
                    raise RuntimeError(f"The {name} process exited with code {exit_code}.")
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nStopping services started by this script.")
        return 0
    except (OSError, RuntimeError) as exc:
        print(f"Could not start MockMentor AI: {exc}", file=sys.stderr)
        return 1
    finally:
        for _, process in reversed(managed_processes):
            _stop_owned_process(process)


if __name__ == "__main__":
    raise SystemExit(main())
