"""Starts the server, the planet clock and the game window: python scripts/play.py

Closing the window stops all three. Add --server-only to run without the window (stop with Ctrl+C).
The planet makes 60 hours in a real hour and waits while this program is closed. --speed 1 gives real time.
Set GODOT if Godot is not found automatically.
"""

import argparse
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parents[1]
PORT = 8765
ADDRESS = f"http://127.0.0.1:{PORT}"


def find_godot() -> str | None:
    if found := os.environ.get("GODOT") or shutil.which("godot"):
        return found
    packages = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft/WinGet/Packages"
    places = packages.glob("GodotEngine.GodotEngine_*/Godot_v4*_win64.exe")
    return str(max(places, default="")) or None


def answers() -> bool:
    try:
        with urllib.request.urlopen(ADDRESS + "/api/v1/health", timeout=3) as reply:
            return b"rules_version" in reply.read()
    except OSError:
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server-only", action="store_true")
    parser.add_argument("--speed", type=int, default=60, choices=range(1, 241), metavar="1..240")
    args = parser.parse_args()
    window = not args.server_only
    godot = find_godot()
    if window and not godot:
        print("Godot was not found. Install Godot 4 or set GODOT to its program file.")
        return 1
    if answers():
        print(f"A server already runs at {ADDRESS}. Close it first.")
        return 1
    env = os.environ | {"PYTHONPATH": str(ROOT / "server")}
    python = [sys.executable, "-m"]
    server = [*python, "uvicorn", "--factory", "app.api.main:create_app", "--port", str(PORT)]
    # The first three do nothing if all is up to date.
    speed = ["app.admin", "set-speed", str(args.speed)]  # also skips the time since the last visit
    for step in (["app.migrate"], ["app.admin", "update-rules"], ["app.admin", "add-computers"], speed):
        if subprocess.call([*python, *step], cwd=ROOT, env=env):
            print("The database could not be updated. Is PostgreSQL running?")
            return 1
    running = []
    try:
        for command in (server, [*python, "app.workers.clock"]):
            running.append(subprocess.Popen(command, cwd=ROOT, env=env))
        for _ in range(60):
            if answers():
                break
            if running[0].poll() is not None:
                break
            time.sleep(0.25)
        if running[0].poll() is not None or not answers():
            print("The server did not start. Its messages above say why.")
            return 1
        if window:
            project = ["--path", str(ROOT / "client-godot")]
            if not (ROOT / "client-godot/.godot").exists():
                subprocess.run([godot, "--headless", *project, "--import"], check=True, timeout=180)
            return subprocess.call([godot, *project])
        print(f"Running at {ADDRESS}. Press Ctrl+C to stop.")
        running[0].wait()
        return 0
    except KeyboardInterrupt:
        return 0
    finally:
        # Safe at any moment: every planet hour is saved whole or not at all.
        for process in reversed(running):
            process.terminate()
            process.wait()


if __name__ == "__main__":
    sys.exit(main())
