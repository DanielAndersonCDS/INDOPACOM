"""Command line entry point: ``python -m engine run <scenario.json>``."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import catalog
from .scenario import Scenario
from .sim import Simulation


def _cmd_list(_args: argparse.Namespace) -> int:
    scenarios = sorted((Path(__file__).resolve().parent.parent / "scenarios").glob("*.json"))
    if not scenarios:
        print("no scenarios found")
        return 0
    for p in scenarios:
        sc = Scenario.load(p)
        print(f"{p.name:36s} {sc.name}  ({sc.duration_ticks} ticks x {sc.tick_minutes}m)")
    return 0


def _cmd_platforms(_args: argparse.Namespace) -> int:
    for key, p in sorted(catalog.CATALOG.items()):
        print(f"{p.side.value:4s} {key:8s} {p.name:28s} {p.domain.value:11s} {p.role}")
    return 0


def _split(value: str) -> list[str]:
    return [x.strip() for x in value.split(",") if x.strip()]


def _allies_from_args(args: argparse.Namespace) -> dict[str, list[str]] | None:
    overrides: dict[str, list[str]] = {}
    if getattr(args, "us_allies", None):
        overrides["US"] = _split(args.us_allies)
    if getattr(args, "prc_allies", None):
        overrides["PRC"] = _split(args.prc_allies)
    return overrides or None


def _cmd_run(args: argparse.Namespace) -> int:
    sc = Scenario.load(args.scenario, allies=_allies_from_args(args))
    llm = None
    if args.llm != "off":
        from .llm import auto_llm

        llm = auto_llm(mode=args.llm, port=args.llm_port)
        if not args.quiet:
            print("local LLM commander: " + ("on" if llm else "unavailable, using heuristic policy"))
    try:
        sim = Simulation(sc, llm=llm, llm_interval=args.llm_interval)
        sim.run(args.ticks)
        timeline = sim.timeline()
        report = sim.report()

        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(timeline, indent=1), encoding="utf-8")

        if args.report:
            rp = Path(args.report)
            rp.parent.mkdir(parents=True, exist_ok=True)
            rp.write_text(report, encoding="utf-8")

        if not args.quiet:
            print(report)
            print(f"timeline -> {out}  ({len(timeline['snapshots'])} snapshots)")
    finally:
        if llm is not None:
            llm.close()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="engine", description="Indo-Pacific wargame engine")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="run a scenario")
    p_run.add_argument("scenario", help="path to a scenario JSON file")
    p_run.add_argument("--ticks", type=int, default=None, help="override duration")
    p_run.add_argument("--out", default="out/timeline.json", help="timeline output path")
    p_run.add_argument("--report", default="out/report.md", help="report output path")
    p_run.add_argument("--quiet", action="store_true", help="write files without printing")
    p_run.add_argument("--llm", choices=["auto", "off", "on"], default="auto", help="local LLM commander (default auto)")
    p_run.add_argument("--llm-interval", type=int, default=8, help="ticks between LLM stance calls")
    p_run.add_argument("--llm-port", type=int, default=8080, help="llama-server port")
    p_run.add_argument("--us-allies", default=None, help="comma-separated US-side partners (Japan, South Korea, Australia, Philippines)")
    p_run.add_argument("--prc-allies", default=None, help="comma-separated PRC-side partners")
    p_run.set_defaults(func=_cmd_run)

    p_list = sub.add_parser("list", help="list bundled scenarios")
    p_list.set_defaults(func=_cmd_list)

    p_plat = sub.add_parser("platforms", help="list catalog platforms")
    p_plat.set_defaults(func=_cmd_platforms)

    args = parser.parse_args(argv)
    return args.func(args)
