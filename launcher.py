"""One-click launcher for the Indo-Pacific wargame.

Runs a scenario, serves the Cesium viewer and the generated timeline from a
tiny local HTTP server, and opens the browser. This is the entry point that
gets frozen into ``indopac-wargame.exe``.

Usage:
    python launcher.py                       # Taiwan scenario, opens browser
    python launcher.py --scenario south-china-sea-2026 --llm auto
    python launcher.py --check               # run once, print a summary, exit
"""

from __future__ import annotations

import argparse
import json
import socket
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from engine.scenario import Scenario
from engine.sim import Simulation

_MIME = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml",
    ".json": "application/json",
    ".png": "image/png",
}


def base_dir() -> Path:
    """Project root in source runs, the PyInstaller bundle when frozen."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent


def scenario_path(base: Path, name: str) -> Path:
    p = Path(name)
    if p.exists():
        return p
    for candidate in (base / "scenarios" / name, base / "scenarios" / f"{name}.json"):
        if candidate.exists():
            return candidate
    raise SystemExit(f"scenario not found: {name}")


def free_port(preferred: int) -> int:
    for port in range(preferred, preferred + 40):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise SystemExit("no free port")


def build_timeline(args: argparse.Namespace) -> dict:
    base = base_dir()
    overrides: dict[str, list[str]] = {}
    if getattr(args, "us_allies", None):
        overrides["US"] = [x.strip() for x in args.us_allies.split(",") if x.strip()]
    if getattr(args, "prc_allies", None):
        overrides["PRC"] = [x.strip() for x in args.prc_allies.split(",") if x.strip()]
    sc = Scenario.load(scenario_path(base, args.scenario), allies=overrides or None)

    llm = None
    if args.llm != "off":
        from engine.llm import auto_llm

        llm = auto_llm(mode=args.llm, port=args.llm_port)
        print("LLM commander:", "on" if llm else "unavailable, using heuristic")
    try:
        sim = Simulation(sc, llm=llm, llm_interval=args.llm_interval)
        sim.run(args.ticks)
        timeline = sim.timeline()
        report = sim.report()
    finally:
        if llm is not None:
            llm.close()

    if args.report:
        Path(args.report).write_text(report, encoding="utf-8")
    return timeline


class Handler(BaseHTTPRequestHandler):
    timeline: bytes = b"{}"
    viewer_dir: Path = Path(".")

    def log_message(self, *args) -> None:  # keep the console quiet
        pass

    def do_GET(self) -> None:  # noqa: N802 - http.server API
        path = urlparse(self.path).path
        if path == "/":
            self.send_response(302)
            self.send_header("Location", "/viewer/")
            self.end_headers()
            return
        if path in ("/viewer", "/viewer/"):
            # Serve index.html in place instead of redirecting, so the
            # ?data= query string survives.
            path = "/viewer/index.html"
        if path == "/out/timeline.json":
            self._send(self.timeline, "application/json")
            return
        if path.startswith("/viewer/"):
            viewer = self.viewer_dir.resolve()
            file = (viewer / path[len("/viewer/"):]).resolve()
            if file.is_file() and viewer in file.parents:
                self._send(file.read_bytes(), _MIME.get(file.suffix, "application/octet-stream"))
                return
        self.send_error(404)

    def _send(self, data: bytes, ctype: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="indopac-wargame", description="Indo-Pacific wargame launcher")
    parser.add_argument("--scenario", default="taiwan-strait-2027", help="scenario file or key")
    parser.add_argument("--ticks", type=int, default=None, help="override duration")
    parser.add_argument("--port", type=int, default=8000, help="preferred HTTP port")
    parser.add_argument("--llm", choices=["auto", "off", "on"], default="off", help="local LLM commander")
    parser.add_argument("--llm-interval", type=int, default=8)
    parser.add_argument("--llm-port", type=int, default=8080)
    parser.add_argument("--us-allies", default=None, help="comma-separated US-side partners (Japan, South Korea, Australia, Philippines)")
    parser.add_argument("--prc-allies", default=None, help="comma-separated PRC-side partners")
    parser.add_argument("--report", default="", help="optional path for the Markdown report")
    parser.add_argument("--no-browser", action="store_true", help="serve without opening a browser")
    parser.add_argument("--check", action="store_true", help="run once, print a summary, exit")
    args = parser.parse_args(argv)

    timeline = build_timeline(args)
    payload = json.dumps(timeline).encode("utf-8")

    if args.check:
        print(
            f"ok: {len(timeline['snapshots'])} snapshots, "
            f"scenario {timeline['scenario']['key']}, "
            f"{sum(len(s['units']) for s in timeline['snapshots'])} unit frames"
        )
        return 0

    Handler.timeline = payload
    Handler.viewer_dir = base_dir() / "viewer"
    port = free_port(args.port)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}/viewer/?data=/out/timeline.json"

    print(f"serving {url}")
    print("press Ctrl+C to stop")
    if not args.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
