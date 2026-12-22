"""After-action report generation (the MiroFish "ReportAgent" idea, minus the LLM)."""

from __future__ import annotations

from .model import Event, Side, Status, Unit
from .scenario import Scenario


def _escalation_read(x: float) -> str:
    if x < 0.35:
        return "contained: friction below the threshold of sustained combat"
    if x < 0.55:
        return "elevated: localized engagements with political room to de-escalate"
    if x < 0.75:
        return "high: sustained multi-domain fighting, escalation dominance contested"
    return "critical: broad war, little remaining room for a negotiated pause"


def _loss_rows(units: list[Unit]) -> dict[Side, list[Unit]]:
    lost = {Side.US: [], Side.PRC: []}
    for u in units:
        if u.status is Status.DESTROYED:
            lost[u.side].append(u)
    for side in lost:
        lost[side].sort(key=lambda u: u.platform.points, reverse=True)
    return lost


def build_report(
    scenario: Scenario,
    units: list[Unit],
    events: list[Event],
    escalation: float,
    destroyed_points: dict,
    lost_points: dict,
    zones: list[dict],
    commander_notes: dict | None = None,
) -> str:
    lost = _loss_rows(units)
    lines: list[str] = []
    lines.append(f"# After-action report: {scenario.name}\n")
    if scenario.description:
        lines.append(f"{scenario.description}\n")
    coalition = [
        f"{bloc}: {', '.join(names)}"
        for bloc, names in scenario.allies.items()
        if names
    ]
    if coalition:
        lines.append(f"**Coalition:** {'; '.join(coalition)} joining the core forces.\n")

    net_us = destroyed_points[Side.US] - lost_points[Side.US]
    net_prc = destroyed_points[Side.PRC] - lost_points[Side.PRC]
    if net_us > net_prc + 10:
        verdict = "US advantage on force exchange"
    elif net_prc > net_us + 10:
        verdict = "PRC advantage on force exchange"
    else:
        verdict = "roughly even force exchange"
    lines.append(f"**Outcome:** {verdict}. Escalation ended at {escalation:.2f}, {_escalation_read(escalation)}.\n")

    lines.append("## Force exchange\n")
    lines.append("| | US | PRC |")
    lines.append("| --- | ---: | ---: |")
    lines.append(f"| Enemy value destroyed | {destroyed_points[Side.US]} | {destroyed_points[Side.PRC]} |")
    lines.append(f"| Own value lost | {lost_points[Side.US]} | {lost_points[Side.PRC]} |")
    lines.append(f"| Net | {net_us} | {net_prc} |")
    lines.append("")

    lines.append("## Losses\n")
    for side in (Side.US, Side.PRC):
        if not lost[side]:
            lines.append(f"- **{side.value}:** none")
            continue
        names = ", ".join(
            u.platform.name if u.nation == u.side.value else f"{u.platform.name} [{u.nation}]"
            for u in lost[side]
        )
        lines.append(f"- **{side.value}** ({len(lost[side])} lost, {lost_points[side]} pts): {names}")
    lines.append("")

    lines.append("## Area control\n")
    lines.append("| Area | US value present | PRC value present | Controller |")
    lines.append("| --- | ---: | ---: | --- |")
    for z in zones:
        flag = " (contested)" if z["contested"] else ""
        lines.append(f"| {z['name']}{flag} | {z['us']} | {z['prc']} | {z['controller']} |")
    lines.append("")

    lines.append("## Notable engagements\n")
    notable = sorted(events, key=lambda e: (e.severity, e.t), reverse=True)[:10]
    if not notable:
        notable = events[-10:]
    if not notable:
        lines.append("- No engagements were recorded.")
    else:
        for e in reversed(notable):
            lines.append(f"- `T+{e.t}` **{e.side.value}**: {e.text}")
    lines.append("")

    if commander_notes and any(commander_notes.values()):
        lines.append("## Commander intent (local model)\n")
        for side, notes in commander_notes.items():
            if notes:
                label = side.value if hasattr(side, "value") else side
                lines.append(f"- **{label}:** {'; '.join(notes[-6:])}")
        lines.append("")

    lines.append("## Objectives\n")
    for side, goals in scenario.objectives.items():
        lines.append(f"- **{side}:**")
        for g in goals:
            lines.append(f"  - {g}")
    lines.append("")

    lines.append(
        "> This is a game simulation with illustrative numbers. It is not a forecast and "
        "is not suitable for any operational, safety-critical, or real-world planning use."
    )
    return "\n".join(lines) + "\n"
