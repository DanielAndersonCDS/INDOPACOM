"""Small geodesy helpers. All distances are kilometres."""

from __future__ import annotations

from math import asin, cos, radians, sin, sqrt

EARTH_RADIUS_KM = 6371.0


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = radians(lat1), radians(lat2)
    dp = p2 - p1
    dl = radians(lon2 - lon1)
    a = sin(dp / 2) ** 2 + cos(p1) * cos(p2) * sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * asin(sqrt(a))


def move_toward(
    lat: float, lon: float, tlat: float, tlon: float, distance_km: float
) -> tuple[float, float]:
    """Move ``distance_km`` along the great circle toward the target.

    Linear interpolation is fine at theater scale for a game and keeps the
    math obvious and cheap.
    """
    remaining = haversine_km(lat, lon, tlat, tlon)
    if remaining == 0 or remaining <= distance_km:
        return tlat, tlon
    frac = distance_km / remaining
    return lat + (tlat - lat) * frac, lon + (tlon - lon) * frac


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))
