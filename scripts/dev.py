"""Set up and run ASHA locally on Windows, macOS, or Linux."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import venv

ROOT = Path(__file__).resolve().parents[1]


def run(command: list[str], cwd: Path = ROOT) -> None:
    subprocess.run(command, cwd=cwd, check=True)


def require_free_port(port: int) -> None:
    with socket.socket() as listener:
        if os.name != 'nt':
            # Recently closed TCP connections must not block an immediate restart.
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            listener.bind(('127.0.0.1', port))
        except OSError as error:
            raise RuntimeError(f'Port {port} is in use. Stop your existing ASHA instance or choose another port.') from error


def stop(process: subprocess.Popen) -> None:
    if process.poll() is not None:
        return
    try:
        if os.name == 'nt':
            process.send_signal(signal.CTRL_BREAK_EVENT)
        else:
            os.killpg(process.pid, signal.SIGTERM)
        process.wait(timeout=8)
    except (OSError, subprocess.TimeoutExpired):
        if os.name == 'nt':
            process.kill()
        else:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        process.wait()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--setup', action='store_true', help='Create .venv and install backend/frontend dependencies, then start ASHA.')
    parser.add_argument('--port', type=int, default=5173, help='Website port (default: 5173).')
    parser.add_argument('--api-port', type=int, default=8000, help='Backend port (default: 8000).')
    args = parser.parse_args()
    if sys.version_info < (3, 10):
        raise RuntimeError('Python 3.10 or newer is required.')
    if not all(1 <= port <= 65535 for port in [args.port, args.api_port]) or args.port == args.api_port:
        raise RuntimeError('Choose two different ports between 1 and 65535.')

    npm = shutil.which('npm.cmd' if os.name == 'nt' else 'npm')
    node = shutil.which('node')
    if not npm or not node:
        raise RuntimeError('Install Node.js 24 LTS (includes npm), then reopen your terminal.')
    version = subprocess.check_output([node, '--version'], text=True).strip().lstrip('v')
    major, minor, *_ = [int(part) for part in version.split('.')]
    if not ((major == 20 and minor >= 19) or (major == 22 and minor >= 12) or major >= 23):
        raise RuntimeError(f'Node {version} is unsupported. Install Node.js 24 LTS.')

    require_free_port(args.port)
    require_free_port(args.api_port)
    environment = ROOT / '.venv'
    python = environment / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    if args.setup:
        if not environment.exists():
            print('Creating the project Python environment...', flush=True)
            venv.EnvBuilder(with_pip=True).create(environment)
        if not python.exists():
            raise RuntimeError('.venv exists but has no usable Python executable. Preserve any files you need, then repair that environment.')
        run([str(python), '-m', 'pip', 'install', '-r', str(ROOT / 'backend/requirements.txt')])
        run([npm, 'ci'], ROOT / 'frontend')
    if not python.exists() or not (ROOT / 'frontend/node_modules').exists():
        raise RuntimeError('First-time setup is needed. Run this command again with --setup.')

    child_environment = os.environ.copy()
    if not child_environment.get('DATABASE_URL'):
        data_directory = ROOT / '.local'
        data_directory.mkdir(exist_ok=True)
        child_environment['DATABASE_URL'] = f'sqlite:///{(data_directory / "asha.db").as_posix()}'
    child_environment['ASHA_API_TARGET'] = f'http://127.0.0.1:{args.api_port}'
    if child_environment.get('VITE_API_BASE_URL'):
        print('Note: VITE_API_BASE_URL overrides the local proxy. Unset it to use the local backend.', flush=True)

    processes: list[subprocess.Popen] = []
    process_options = {'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == 'nt' else {'start_new_session': True}
    try:
        backend = subprocess.Popen([
            str(python), '-m', 'uvicorn', 'main:app', '--app-dir', 'backend',
            '--host', '127.0.0.1', '--port', str(args.api_port),
        ], cwd=ROOT, env=child_environment, **process_options)
        processes.append(backend)
        deadline = time.monotonic() + 30
        while True:
            if backend.poll() is not None:
                raise RuntimeError('The backend stopped during startup. See its error above.')
            try:
                with urllib.request.urlopen(f'http://127.0.0.1:{args.api_port}/api/health', timeout=1) as response:
                    if response.status == 200:
                        break
            except (urllib.error.URLError, TimeoutError):
                pass
            if time.monotonic() > deadline:
                raise RuntimeError('Backend readiness check timed out. See its output above.')
            time.sleep(0.2)
        processes.append(subprocess.Popen([
            npm, 'run', 'dev', '--', '--host', '127.0.0.1', '--port', str(args.port), '--strictPort',
        ], cwd=ROOT / 'frontend', env=child_environment, **process_options))
        print(f'\nASHA website: http://localhost:{args.port}\nAPI docs: http://localhost:{args.api_port}/docs\nKeep this terminal open. Press Ctrl+C to stop both services.\n', flush=True)
        while all(process.poll() is None for process in processes):
            time.sleep(0.5)
        raise RuntimeError('An ASHA service stopped. See its output above.')
    except KeyboardInterrupt:
        print('\nStopping ASHA...', flush=True)
        return 0
    finally:
        for process in reversed(processes):
            stop(process)


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (RuntimeError, subprocess.CalledProcessError) as error:
        print(f'\nASHA: {error}', file=sys.stderr)
        raise SystemExit(1)
