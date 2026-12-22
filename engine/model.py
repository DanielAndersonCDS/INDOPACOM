"""Core domain types for the wargame engine.

The model is deliberately small and explicit: sides, domains, platforms,
units, zones, events and snapshots. A `Unit` is one simulated platform with
mutable state; a `Platform` is its immutable type tile from the catalog.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Side(str, Enum):
    US = "US"
    PRC = "PRC"

    @property
    def opponent(self) -> "Side":
        return Side.PRC if self is Side.US else Side.US


class Domain(str, Enum):
    AIR = "air"
    SURFACE = "surface"
    SUBSURFACE = "subsurface"
    LAND = "land"


class Status(str, Enum):
    ACTIVE = "active"
    DAMAGED = "damaged"
    DESTROYED = "destroyed"


class Mission(str, Enum):
    PATROL = "patrol"
    CAP = "cap"
    STRIKE = "strike"
    ASW = "asw"
    ESCORT = "escort"
    AMPHIBIOUS = "amphibious"
    DEFEND = "defend"
    RECON = "recon"


@dataclass(frozen=True)
class Weapon:
    """One weapon system on a platform."""

    name: str
    target_domains: tuple[Domain, ...]
    range_km: float
    pk: float            # per-shot kill probability before defenses
    salvo: int           # shots fired per engagement
    ammo: int            # magazine depth at start
    warhead: float       # damage per hit
    interceptable: bool = True


@dataclass(frozen=True)
class Platform:
    """An immutable platform type."""

    key: str
    name: str
    side: Side
    domain: Domain
    role: str
    speed_kph: float
    sensor_km: float
    stealth: float        # 0..1, higher is harder to detect
    hp: float
    defense: float        # 0..1, chance to defeat an incoming hit
    points: int           # force value, used for scoring
    weapons: tuple[Weapon, ...] = ()
    nation: str = ""      # contributing country; defaults to the bloc name

    def __post_init__(self) -> None:
        if not self.nation:
            object.__setattr__(self, "nation", self.side.value)

    @property
    def is_air(self) -> bool:
        return self.domain is Domain.AIR


@dataclass
class Unit:
    """A live instance of a platform."""

    id: str
    platform: Platform
    lat: float
    lon: float
    hp: float
    ammo: dict[str, int]
    home: tuple[float, float] | None = None
    status: Status = Status.ACTIVE
    mission: Mission = Mission.PATROL
    target_id: str | None = None
    kills: int = 0

    @property
    def side(self) -> Side:
        return self.platform.side

    @property
    def nation(self) -> str:
        return self.platform.nation

    @property
    def domain(self) -> Domain:
        return self.platform.domain

    @property
    def alive(self) -> bool:
        return self.status is not Status.DESTROYED

    def has_ammo(self, weapon: Weapon) -> bool:
        return self.ammo.get(weapon.name, 0) > 0

    def consume(self, weapon: Weapon, shots: int) -> int:
        left = self.ammo.get(weapon.name, 0)
        fired = min(left, shots)
        self.ammo[weapon.name] = left - fired
        return fired


@dataclass(frozen=True)
class Zone:
    """A named area of the theater."""

    key: str
    name: str
    lat: float
    lon: float
    radius_km: float
    controller: Side | None = None
    contested: bool = False


@dataclass
class Event:
    t: int
    kind: str            # detect | launch | hit | kill | damage | mission | escalation | withdraw
    side: Side
    text: str
    lat: float
    lon: float
    severity: int = 1


@dataclass
class Snapshot:
    """One frame of the timeline handed to the viewer."""

    t: int
    label: str
    units: list[dict]
    events: list[dict]
    escalation: float
    score: dict[str, float]

    def to_dict(self) -> dict:
        return {
            "t": self.t,
            "label": self.label,
            "units": self.units,
            "events": self.events,
            "escalation": round(self.escalation, 4),
            "score": {k: round(v, 1) for k, v in self.score.items()},
        }
