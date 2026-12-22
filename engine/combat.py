"""Detection, targeting and shot resolution.

Pure functions over units so the simulation loop stays readable and the
combat math stays testable in isolation.
"""

from __future__ import annotations

import random

from .geo import haversine_km
from .model import Status, Unit, Weapon


def effective_sensor_km(observer: Unit, target: Unit) -> float:
    """A stealthy target shrinks the range at which it can be seen."""
    return observer.platform.sensor_km * (1.0 - target.platform.stealth * 0.6)


def detects(observer: Unit, target: Unit) -> bool:
    if not observer.alive or not target.alive:
        return False
    if observer.side is target.side:
        return False
    dist = haversine_km(observer.lat, observer.lon, target.lat, target.lon)
    return dist <= effective_sensor_km(observer, target)


def detected_enemy_ids(units: list[Unit], side) -> set[str]:
    """IDs of enemy units the given side can see right now."""
    observers = [u for u in units if u.alive and u.side is side]
    seen: set[str] = set()
    for target in units:
        if not target.alive or target.side is side:
            continue
        if any(detects(o, target) for o in observers):
            seen.add(target.id)
    return seen


def best_weapon(unit: Unit, target: Unit, distance_km: float) -> Weapon | None:
    usable = [
        w
        for w in unit.platform.weapons
        if target.domain in w.target_domains
        and w.range_km >= distance_km
        and unit.has_ammo(w)
    ]
    if not usable:
        return None
    return max(
        usable,
        key=lambda w: w.pk * w.warhead * min(w.salvo, unit.ammo.get(w.name, 0)),
    )


def resolve_shot(
    shooter: Unit, target: Unit, weapon: Weapon, rng: random.Random
) -> tuple[int, int, float, bool]:
    """Fire one salvo. Returns (fired, hits, damage, destroyed)."""
    fired = shooter.consume(weapon, weapon.salvo)
    if fired == 0:
        return 0, 0, 0.0, False

    hits = 0
    for _ in range(fired):
        if rng.random() >= weapon.pk:
            continue
        if weapon.interceptable and rng.random() < target.platform.defense:
            continue
        hits += 1

    damage = hits * weapon.warhead
    target.hp -= damage
    destroyed = False
    if target.hp <= 0:
        target.hp = 0.0
        target.status = Status.DESTROYED
        destroyed = True
    elif target.hp < target.platform.hp * 0.5:
        target.status = Status.DAMAGED
    return fired, hits, damage, destroyed
