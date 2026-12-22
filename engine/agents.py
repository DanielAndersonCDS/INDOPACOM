"""Commander agents: the MiroFish-inspired decision layer.

Each side has a `Commander` that, every tick, looks at the detected picture,
its own losses so far, and the escalation level, then assigns a mission and a
target to every unit it owns. It keeps a short memory of losses so repeated
setbacks make it more cautious.

An optional `LLMAdvisor` (``engine/llm.py``) can re-weight the stance every few
ticks using the local model. The deterministic policy below still does all
unit-level work and runs unchanged when no model is available.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from .geo import haversine_km
from .model import Domain as D
from .model import Mission, Side, Unit

if TYPE_CHECKING:
    from .llm import LLMAdvisor


def _has(unit: Unit, domain: D) -> bool:
    return any(domain in w.target_domains for w in unit.platform.weapons)


def _count(units: list[Unit]) -> str:
    counts: dict[str, int] = {}
    for u in units:
        counts[u.domain.value] = counts.get(u.domain.value, 0) + 1
    return ", ".join(f"{k}={v}" for k, v in sorted(counts.items())) or "none"


@dataclass
class Commander:
    side: Side
    aggression: float = 0.5
    caution: float = 0.5
    recent_losses: deque = field(default_factory=lambda: deque(maxlen=6))
    notes: list[str] = field(default_factory=list)
    advisor: "LLMAdvisor | None" = None
    focus: str | None = None
    _last_rationale: str = field(default="", repr=False)

    # -- memory -------------------------------------------------------------
    def remember_loss(self, points: int) -> None:
        self.recent_losses.append(points)

    @property
    def pressure(self) -> float:
        """0..1 sense of how much the last few ticks have hurt."""
        if not self.recent_losses:
            return 0.0
        return min(1.0, sum(self.recent_losses) / 120.0)

    def effective_aggression(self, escalation: float) -> float:
        raw = self.aggression + 0.25 * escalation - 0.35 * self.pressure * self.caution
        return max(0.05, min(1.0, raw))

    # -- decision -----------------------------------------------------------
    def decide(
        self,
        own: list[Unit],
        by_id: dict[str, Unit],
        detected: set[str],
        escalation: float,
        zones,
        tick: int = 0,
    ) -> None:
        aggr = self.effective_aggression(escalation)
        enemies = [by_id[i] for i in detected if i in by_id and by_id[i].alive]
        enemy_air = [e for e in enemies if e.domain is D.AIR]
        enemy_surface = [e for e in enemies if e.domain is D.SURFACE]
        enemy_sub = [e for e in enemies if e.domain is D.SUBSURFACE]
        enemy_land = [e for e in enemies if e.domain is D.LAND]

        if self.advisor is not None:
            stance = self.advisor.stance(
                side=self.side.value,
                tick=tick,
                escalation=escalation,
                own=_count([u for u in own if u.alive]),
                enemy=_count(enemies),
                pressure=self.pressure,
                aggression=aggr,
            )
            if stance:
                aggr = max(0.05, min(1.0, 0.5 * aggr + 0.5 * stance["aggression"]))
                self.focus = stance.get("focus")
                rationale = stance.get("rationale")
                if rationale and rationale != self._last_rationale:
                    self._last_rationale = rationale
                    self.notes.append(f"T{tick} {self.side.value}: {rationale}")
                    del self.notes[:-12]

        for u in own:
            if not u.alive:
                u.target_id = None
                continue
            if sum(u.ammo.values()) == 0 and u.platform.is_air:
                u.mission = Mission.PATROL
                u.target_id = None
                continue
            mission, target = _assign(u, enemy_air, enemy_surface, enemy_sub, enemy_land, aggr, self.focus)
            u.mission = mission
            u.target_id = target.id if target else None


def _assign(
    u: Unit,
    enemy_air: list[Unit],
    enemy_surface: list[Unit],
    enemy_sub: list[Unit],
    enemy_land: list[Unit],
    aggr: float,
    focus: str | None,
) -> tuple[Mission, Unit | None]:
    # A focus from the advisor reorders what a multi-role unit looks for first.
    if focus == "air" and enemy_air and _has(u, D.AIR):
        return Mission.CAP, _nearest(u, enemy_air)
    if focus == "surface" and enemy_surface and _has(u, D.SURFACE):
        return Mission.STRIKE, _pick(u, enemy_surface, aggr)
    if focus == "subsurface" and enemy_sub and _has(u, D.SUBSURFACE):
        return Mission.ASW, _nearest(u, enemy_sub)
    if focus == "land" and enemy_land and _has(u, D.LAND):
        return Mission.STRIKE, _pick(u, enemy_land, aggr)

    if u.domain is D.AIR:
        if enemy_air and _has(u, D.AIR):
            return Mission.CAP, _nearest(u, enemy_air)
        if _has(u, D.SURFACE):
            return Mission.STRIKE, (_pick(u, enemy_surface, aggr) if enemy_surface else None)
        if enemy_land and _has(u, D.LAND):
            return Mission.STRIKE, _pick(u, enemy_land, aggr)
        if _has(u, D.AIR):
            return Mission.CAP, None
    elif u.domain is D.SUBSURFACE:
        if enemy_sub and _has(u, D.SUBSURFACE):
            return Mission.ASW, _nearest(u, enemy_sub)
        if _has(u, D.SURFACE):
            return Mission.STRIKE, (_pick(u, enemy_surface, aggr) if enemy_surface else None)
        if _has(u, D.SUBSURFACE):
            return Mission.ASW, None
    elif u.domain is D.SURFACE:
        if u.platform.role == "carrier":
            return Mission.ESCORT, None
        if u.platform.role == "amphibious assault":
            return Mission.AMPHIBIOUS, None
        if _has(u, D.SURFACE):
            return Mission.STRIKE, (_pick(u, enemy_surface, aggr) if enemy_surface else None)
        if _has(u, D.AIR):
            return Mission.DEFEND, None
        return Mission.ESCORT, None
    elif u.domain is D.LAND:
        if u.platform.role == "amphibious troops":
            return Mission.AMPHIBIOUS, None
        if _has(u, D.SURFACE):
            return Mission.STRIKE, (_pick(u, enemy_surface, aggr) if enemy_surface else None)
        if _has(u, D.AIR):
            return Mission.DEFEND, None
        return Mission.DEFEND, None
    return Mission.PATROL, None


def _nearest(unit: Unit, candidates: list[Unit]) -> Unit:
    return min(candidates, key=lambda c: haversine_km(unit.lat, unit.lon, c.lat, c.lon))


def _pick(unit: Unit, candidates: list[Unit], aggression: float) -> Unit:
    """Aggressive commanders go for value; cautious ones go for the nearest."""
    if aggression >= 0.6:
        return max(candidates, key=lambda c: c.platform.points)
    return _nearest(unit, candidates)
