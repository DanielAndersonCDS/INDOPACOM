"""The simulation loop.

One tick is: detect -> decide (agents) -> move -> engage -> snapshot.
The output is a JSON timeline (for the globe viewer) plus a Markdown
after-action report.
"""

from __future__ import annotations

import random

from . import report as report_mod
from .agents import Commander
from .combat import best_weapon, detected_enemy_ids, resolve_shot
from .geo import clamp, haversine_km, move_toward
from .model import Domain as D
from .model import Event, Mission, Side, Snapshot, Status, Unit
from .scenario import Scenario


class Simulation:
    def __init__(self, scenario: Scenario, llm=None, llm_interval: int = 8):
        self.sc = scenario
        self.rng = random.Random(scenario.seed)
        self.units: list[Unit] = list(scenario.units)
        self.commanders = {
            Side.US: Commander(Side.US, aggression=0.5, caution=0.6),
            Side.PRC: Commander(Side.PRC, aggression=0.72, caution=0.45),
        }
        if llm is not None:
            from .llm import LLMAdvisor

            for cmd in self.commanders.values():
                cmd.advisor = LLMAdvisor(llm, interval=llm_interval)
        self.escalation = scenario.escalation_start
        self.t = 0
        self.events: list[Event] = []
        self.snapshots: list[dict] = []
        self.destroyed_points = {Side.US: 0, Side.PRC: 0}
        self.lost_points = {Side.US: 0, Side.PRC: 0}
        self._by_id = {u.id: u for u in self.units}

    # -- phases -------------------------------------------------------------
    def _detection(self) -> dict[Side, set[str]]:
        return {s: detected_enemy_ids(self.units, s) for s in (Side.US, Side.PRC)}

    def _decide(self, detected: dict[Side, set[str]]) -> None:
        for side, cmd in self.commanders.items():
            own = [u for u in self.units if u.side is side]
            cmd.decide(own, self._by_id, detected[side], self.escalation, self.sc.zones, tick=self.t)

    def _desired_point(self, u: Unit) -> tuple[float, float]:
        if u.target_id and (tgt := self._by_id.get(u.target_id)) and tgt.alive:
            if u.mission in (Mission.STRIKE, Mission.CAP, Mission.ASW):
                standoff = max(
                    (w.range_km for w in u.platform.weapons if tgt.domain in w.target_domains),
                    default=0.0,
                ) * 0.8
                dist = haversine_km(u.lat, u.lon, tgt.lat, tgt.lon)
                if dist <= standoff:
                    return u.lat, u.lon  # in the basket, hold
                return tgt.lat, tgt.lon
        if u.mission in (Mission.AMPHIBIOUS, Mission.STRIKE, Mission.ASW) and self.sc.zones:
            # No target yet: sweep toward where the fight is.
            contested = [z for z in self.sc.zones if z.contested] or self.sc.zones
            z = min(contested, key=lambda z: haversine_km(u.lat, u.lon, z.lat, z.lon))
            return z.lat, z.lon
        return u.home if u.home else (u.lat, u.lon)

    def _move(self) -> None:
        b = self.sc.bounds
        step_km_base = self.sc.tick_hours
        for u in self.units:
            if not u.alive:
                continue
            tlat, tlon = self._desired_point(u)
            step = u.platform.speed_kph * step_km_base
            u.lat, u.lon = move_toward(u.lat, u.lon, tlat, tlon, step)
            u.lat = clamp(u.lat, b["lat_min"], b["lat_max"])
            u.lon = clamp(u.lon, b["lon_min"], b["lon_max"])

    def _engage(self, detected: dict[Side, set[str]]) -> None:
        shooters = [u for u in self.units if u.alive]
        self.rng.shuffle(shooters)
        for s in shooters:
            if not s.alive:
                continue
            seen = detected[s.side]
            best: tuple[float, Unit, object, float] | None = None
            for tgt in self.units:
                if not tgt.alive or tgt.side is s.side or tgt.id not in seen:
                    continue
                dist = haversine_km(s.lat, s.lon, tgt.lat, tgt.lon)
                w = best_weapon(s, tgt, dist)
                if w is None:
                    continue
                score = w.pk * w.warhead * min(w.salvo, s.ammo.get(w.name, 0))
                if best is None or score > best[0]:
                    best = (score, tgt, w, dist)
            if best is None:
                continue
            _, tgt, w, _ = best
            fired, hits, damage, destroyed = resolve_shot(s, tgt, w, self.rng)
            if destroyed:
                self._on_kill(s, tgt)
            elif damage >= 8:
                self._event(
                    "hit",
                    s.side,
                    f"{s.platform.name} hit {tgt.platform.name} with {w.name}",
                    tgt.lat,
                    tgt.lon,
                    severity=2 if tgt.platform.points >= 40 else 1,
                )

    def _on_kill(self, shooter: Unit, victim: Unit) -> None:
        shooter.kills += 1
        pts = victim.platform.points
        self.destroyed_points[shooter.side] += pts
        self.lost_points[victim.side] += pts
        self.commanders[victim.side].remember_loss(pts)
        self.escalation = clamp(self.escalation + 0.015 + pts / 2000.0, 0.0, 1.0)
        self._event(
            "kill",
            shooter.side,
            f"{shooter.platform.name} destroyed {victim.platform.name}",
            victim.lat,
            victim.lon,
            severity=3 if pts >= 45 else 2 if pts >= 20 else 1,
        )

    def _event(self, kind: str, side: Side, text: str, lat: float, lon: float, severity: int = 1) -> None:
        self.events.append(Event(self.t, kind, side, text, lat, lon, severity))

    # -- snapshot -----------------------------------------------------------
    def _score(self) -> dict[str, float]:
        return {
            s.value: float(self.destroyed_points[s] - self.lost_points[s])
            for s in (Side.US, Side.PRC)
        }

    def _snapshot(self) -> None:
        units = []
        for u in self.units:
            units.append(
                {
                    "id": u.id,
                    "side": u.side.value,
                    "key": u.platform.key,
                    "platform": u.platform.name,
                    "nation": u.platform.nation,
                    "domain": u.domain.value,
                    "lat": round(u.lat, 4),
                    "lon": round(u.lon, 4),
                    "hp": round(u.hp / u.platform.hp, 3),
                    "status": u.status.value,
                    "mission": u.mission.value,
                    "kills": u.kills,
                }
            )
        tick_events = [
            {"kind": e.kind, "side": e.side.value, "text": e.text, "lat": e.lat, "lon": e.lon, "sev": e.severity}
            for e in self.events
            if e.t == self.t
        ]
        label = f"T+{self.t * self.sc.tick_minutes // 60:02d}h"
        self.snapshots.append(
            Snapshot(self.t, label, units, tick_events, self.escalation, self._score()).to_dict()
        )

    # -- run ----------------------------------------------------------------
    def step(self) -> None:
        detected = self._detection()
        self._decide(detected)
        self._move()
        detected = self._detection()  # re-detect after movement
        self._engage(detected)
        self._snapshot()
        self.t += 1

    def run(self, ticks: int | None = None) -> None:
        self._snapshot()  # T+0 initial picture
        n = self.sc.duration_ticks if ticks is None else ticks
        for _ in range(n):
            self.step()

    # -- outputs ------------------------------------------------------------
    def zone_control(self) -> list[dict]:
        rows = []
        for z in self.sc.zones:
            pts = {Side.US: 0, Side.PRC: 0}
            for u in self.units:
                if not u.alive:
                    continue
                if haversine_km(u.lat, u.lon, z.lat, z.lon) <= z.radius_km:
                    pts[u.side] += u.platform.points
            leader = max(pts, key=lambda s: pts[s]) if any(pts.values()) else None
            rows.append(
                {
                    "key": z.key,
                    "name": z.name,
                    "us": pts[Side.US],
                    "prc": pts[Side.PRC],
                    "controller": leader.value if leader else "uncontested",
                    "contested": z.contested,
                }
            )
        return rows

    def timeline(self) -> dict:
        platforms = {}
        for u in self.units:
            p = u.platform
            platforms.setdefault(
                p.key,
                {"name": p.name, "side": p.side.value, "domain": p.domain.value, "role": p.role, "points": p.points},
            )
        return {
            "scenario": {
                "key": self.sc.key,
                "name": self.sc.name,
                "description": self.sc.description,
                "start_time": self.sc.start_time,
                "tick_minutes": self.sc.tick_minutes,
                "duration_ticks": self.sc.duration_ticks,
                "objectives": self.sc.objectives,
                "allies": self.sc.allies,
            },
            "bounds": self.sc.bounds,
            "zones": [
                {
                    "key": z.key,
                    "name": z.name,
                    "lat": z.lat,
                    "lon": z.lon,
                    "radius_km": z.radius_km,
                    "contested": z.contested,
                }
                for z in self.sc.zones
            ],
            "platforms": platforms,
            "snapshots": self.snapshots,
        }

    def report(self) -> str:
        return report_mod.build_report(
            scenario=self.sc,
            units=self.units,
            events=self.events,
            escalation=self.escalation,
            destroyed_points=self.destroyed_points,
            lost_points=self.lost_points,
            zones=self.zone_control(),
            commander_notes={s: c.notes for s, c in self.commanders.items()},
        )
