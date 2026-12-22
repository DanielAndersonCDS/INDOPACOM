"""Coalition contingents that can be added to a scenario.

Each nation contributes a small package of platforms. They fight in their
bloc's Side, but every platform keeps its own `nation` tag so the timeline and
report can attribute losses. Positions anchor near a plausible operating area
and are clamped into the scenario bounds when loaded.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ContingentUnit:
    platform: str
    count: int
    lat: float
    lon: float
    home: tuple[float, float] | None = None


CONTINGENTS: dict[str, tuple[ContingentUnit, ...]] = {
    "Japan": (
        ContingentUnit("jmsdf_ddg", 2, 26.0, 128.5),
        ContingentUnit("jmsdf_ssk", 1, 25.0, 126.5),
        ContingentUnit("j35a", 3, 26.35, 127.77, (26.35, 127.77)),
        ContingentUnit("j_e767", 1, 26.35, 127.77, (26.35, 127.77)),
        ContingentUnit("j_pac3", 1, 26.35, 127.77),
    ),
    "South Korea": (
        ContingentUnit("rok_ddg", 2, 31.0, 126.0),
        ContingentUnit("rok_kf21", 3, 31.0, 126.0, (31.0, 126.0)),
        ContingentUnit("rok_sam", 1, 31.0, 126.0),
    ),
    "Australia": (
        ContingentUnit("aus_ddg", 1, 15.0, 138.0),
        ContingentUnit("aus_p8", 1, 13.58, 144.92, (13.58, 144.92)),
        ContingentUnit("aus_f35", 2, 13.58, 144.92, (13.58, 144.92)),
    ),
    "Philippines": (
        ContingentUnit("phl_ffg", 1, 18.2, 120.9),
        ContingentUnit("phl_brahmos", 1, 18.5, 120.6),
    ),
}

_ALIASES = {
    "japan": "Japan",
    "jp": "Japan",
    "jmsdf": "Japan",
    "south korea": "South Korea",
    "korea": "South Korea",
    "rok": "South Korea",
    "kr": "South Korea",
    "australia": "Australia",
    "aus": "Australia",
    "ran": "Australia",
    "philippines": "Philippines",
    "phl": "Philippines",
    "ph": "Philippines",
}


def normalize(name: str) -> str:
    key = name.strip().lower()
    if key in _ALIASES:
        return _ALIASES[key]
    raise KeyError(f"unknown ally {name!r}; known: {', '.join(CONTINGENTS)}")


def contingent(name: str) -> tuple[ContingentUnit, ...]:
    return CONTINGENTS[normalize(name)]


def names() -> list[str]:
    return list(CONTINGENTS)
