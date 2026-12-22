"""Load a scenario definition (JSON) into engine objects."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from . import allies as allies_mod
from . import catalog
from .geo import clamp
from .model import Side, Unit, Zone

_DEFAULT_BOUNDS = {"lat_min": 0, "lat_max": 35, "lon_min": 105, "lon_max": 150}


@dataclass
class Scenario:
    key: str
    name: str
    description: str
    start_time: str
    tick_minutes: int
    duration_ticks: int
    seed: int
    escalation_start: float
    bounds: dict
    zones: list[Zone]
    objectives: dict[str, list[str]]
    roe: dict[str, str]
    units: list[Unit] = field(default_factory=list)
    allies: dict[str, list[str]] = field(default_factory=dict)

    @property
    def tick_hours(self) -> float:
        return self.tick_minutes / 60.0

    @classmethod
    def load(cls, path: str | Path, allies: dict[str, list[str]] | None = None) -> "Scenario":
        """Build a scenario.

        ``allies`` overrides the scenario's own ``allies`` block, e.g.
        ``{"US": ["Japan", "South Korea"]}``. Nations contribute their
        contingent from ``engine/allies.py``.
        """
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        bounds = data.get("bounds", dict(_DEFAULT_BOUNDS))

        zones = [
            Zone(
                key=z["key"],
                name=z["name"],
                lat=float(z["lat"]),
                lon=float(z["lon"]),
                radius_km=float(z["radius_km"]),
                controller=Side(z["controller"]) if z.get("controller") else None,
                contested=bool(z.get("contested", False)),
            )
            for z in data.get("zones", [])
        ]

        units: list[Unit] = []
        counters: dict[str, int] = {}

        def add(platform, lat: float, lon: float, home: tuple[float, float] | None) -> None:
            lat = clamp(lat, bounds["lat_min"], bounds["lat_max"])
            lon = clamp(lon, bounds["lon_min"], bounds["lon_max"])
            if home is not None:
                home = (
                    clamp(home[0], bounds["lat_min"], bounds["lat_max"]),
                    clamp(home[1], bounds["lon_min"], bounds["lon_max"]),
                )
            counters[platform.key] = counters.get(platform.key, 0) + 1
            n = counters[platform.key]
            units.append(
                Unit(
                    id=f"{platform.side.value}-{platform.key}-{n:02d}",
                    platform=platform,
                    lat=lat,
                    lon=lon,
                    hp=platform.hp,
                    ammo={w.name: w.ammo for w in platform.weapons},
                    home=home,
                )
            )

        for entry in data["order_of_battle"]:
            platform = catalog.get(entry["platform"])
            lat, lon = float(entry["lat"]), float(entry["lon"])
            home = tuple(entry["home"]) if entry.get("home") else (lat, lon)
            for _ in range(int(entry.get("count", 1))):
                add(platform, lat, lon, home)

        requested = allies if allies is not None else data.get("allies", {})
        coalition: dict[str, list[str]] = {}
        for bloc, names in requested.items():
            side = Side(bloc)
            bucket = coalition.setdefault(bloc, [])
            for name in names:
                canonical = allies_mod.normalize(name)
                bucket.append(canonical)
                for cu in allies_mod.contingent(canonical):
                    platform = catalog.get(cu.platform)
                    if platform.side is not side:
                        raise ValueError(
                            f"{canonical} fields {platform.side.value}-side forces, not {bloc}"
                        )
                    home = cu.home or (cu.lat, cu.lon)
                    for _ in range(cu.count):
                        add(platform, cu.lat, cu.lon, home)

        return cls(
            key=data["key"],
            name=data["name"],
            description=data.get("description", ""),
            start_time=data.get("start_time", "T+0"),
            tick_minutes=int(data.get("tick_minutes", 60)),
            duration_ticks=int(data.get("duration_ticks", 48)),
            seed=int(data.get("seed", 1)),
            escalation_start=float(data.get("escalation_start", 0.3)),
            bounds=bounds,
            zones=zones,
            objectives=data.get("objectives", {}),
            roe=data.get("roe", {}),
            units=units,
            allies=coalition,
        )
