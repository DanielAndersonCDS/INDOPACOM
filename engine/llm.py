"""Optional local-LLM commander backed by llama.cpp.

Discovers the sibling ``FineTuning`` llama.cpp setup, starts ``llama-server``
when it is not already running, and exposes one tiny chat call. Every failure
path returns ``None`` so the deterministic policy keeps working with no model.

The advisor is deliberately rate-limited: the 1.7B model runs at a few tokens
per second on CPU, so it sets aggression and focus every few ticks, and the
heuristic in ``agents.py`` carries out the unit-level assignments.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_BASE_URL = "http://127.0.0.1:8080"
_JSON_RE = re.compile(r"\{.*\}", re.S)
_FOCUS = ("air", "surface", "subsurface", "land")


# ----------------------------------------------------------------- discovery
def _candidate_dirs() -> list[Path]:
    root = Path(__file__).resolve().parent.parent
    dirs: list[Path] = []
    env = os.environ.get("INDOPAC_LLM_DIR")
    if env:
        dirs.append(Path(env))
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        dirs += [exe_dir.parent / "FineTuning", exe_dir / "FineTuning"]
    dirs += [root.parent / "FineTuning", root / "FineTuning", Path.home() / "FineTuning"]
    return dirs


def find_model_dir() -> Path | None:
    for d in _candidate_dirs():
        models = d / "models"
        if models.is_dir() and any(models.glob("*.gguf")):
            return d
    return None


def find_gguf(model_dir: Path) -> Path | None:
    files = sorted((model_dir / "models").glob("*.gguf"))
    return files[0] if files else None


def find_server_exe(model_dir: Path) -> Path | None:
    for p in (model_dir / "llama.cpp").rglob("llama-server.exe"):
        return p
    found = shutil.which("llama-server")
    return Path(found) if found else None


# ------------------------------------------------------------------ parsing
def parse_stance(text: str | None) -> dict | None:
    """Pull the first JSON object out of a reply and validate it."""
    if not text:
        return None
    m = _JSON_RE.search(text)
    if not m:
        return None
    try:
        data = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    try:
        aggression = max(0.0, min(1.0, float(data.get("aggression"))))
    except (TypeError, ValueError):
        return None
    focus = data.get("focus")
    if focus not in _FOCUS:
        focus = None
    rationale = str(data.get("rationale", ""))[:100]
    return {"aggression": aggression, "focus": focus, "rationale": rationale}


# ------------------------------------------------------------------- client
@dataclass
class LocalLLM:
    base_url: str = DEFAULT_BASE_URL
    model: str = "local"
    timeout: float = 150.0
    process: subprocess.Popen | None = field(default=None, repr=False)
    owned: bool = False

    def available(self) -> bool:
        try:
            with urllib.request.urlopen(self.base_url + "/v1/models", timeout=2) as r:
                return r.status == 200
        except Exception:
            return False

    def chat(self, system: str, user: str, max_tokens: int = 64, temperature: float = 0.3) -> str | None:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "max_tokens": max_tokens,
            "temperature": temperature,
            "chat_template_kwargs": {"enable_thinking": False},
        }
        req = urllib.request.Request(
            self.base_url + "/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                data = json.loads(r.read().decode("utf-8"))
            return data["choices"][0]["message"].get("content") or None
        except Exception:
            return None

    def close(self) -> None:
        if self.process is not None and self.owned:
            self.process.terminate()
            try:
                self.process.wait(timeout=10)
            except Exception:
                self.process.kill()
        self.process = None


def _start_server(model_dir: Path, port: int) -> subprocess.Popen | None:
    exe = find_server_exe(model_dir)
    gguf = find_gguf(model_dir)
    if not exe or not gguf:
        return None
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
    try:
        return subprocess.Popen(
            [
                str(exe), "-m", str(gguf),
                "--host", "127.0.0.1", "--port", str(port),
                "-c", "2048", "--jinja", "--temp", "0.4", "--top-p", "0.9",
                "-ngl", "0",
            ],
            cwd=str(model_dir),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=flags,
        )
    except OSError:
        return None


def _wait_ready(llm: LocalLLM, timeout_s: float) -> bool:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        if llm.available():
            return True
        time.sleep(1)
    return False


def auto_llm(mode: str = "auto", port: int = 8080, timeout_s: float = 120.0) -> LocalLLM | None:
    """Return a ready client, starting the server when needed.

    ``mode`` is ``off`` (never), ``auto`` (use it if the model is present) or
    ``on`` (same as auto, but keeps the error path explicit for callers).
    """
    if mode == "off":
        return None
    llm = LocalLLM(base_url=f"http://127.0.0.1:{port}")
    if llm.available():
        return llm
    model_dir = find_model_dir()
    if model_dir is None:
        return None
    proc = _start_server(model_dir, port)
    if proc is None:
        return None
    llm.process = proc
    llm.owned = True
    if _wait_ready(llm, timeout_s):
        return llm
    llm.close()
    return None


# ------------------------------------------------------------------ advisor
@dataclass
class LLMAdvisor:
    """Rate-limited bridge between a commander and the local model."""

    llm: LocalLLM
    interval: int = 8
    max_tokens: int = 64
    _last_tick: int = field(default=-10**9, repr=False)
    _stance: dict | None = field(default=None, repr=False)
    calls: int = 0

    def stance(
        self,
        side: str,
        tick: int,
        escalation: float,
        own: str,
        enemy: str,
        pressure: float,
        aggression: float,
    ) -> dict | None:
        if tick - self._last_tick < self.interval:
            return self._stance
        self._last_tick = tick
        system = (
            "You advise a commander in a simulated Indo-Pacific wargame between "
            "the United States and China. Reply with strict JSON only, no prose."
        )
        user = (
            f"Side {side}. Tick {tick}. Escalation {escalation:.2f}. "
            f"Own forces ({own}). Detected enemy ({enemy}). "
            f"Loss pressure {pressure:.2f}. Current aggression {aggression:.2f}. "
            'Return {"aggression": 0.0-1.0, "focus": "air|surface|subsurface|land", '
            '"rationale": "10 words max"}. Lower aggression when losing.'
        )
        reply = self.llm.chat(system, user, max_tokens=self.max_tokens)
        self.calls += 1
        self._stance = parse_stance(reply)
        return self._stance
