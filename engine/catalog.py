"""Illustrative platform catalog for the US and PRC.

Every number here is a *game* value chosen to make the simulation behave
plausibly. They are not real performance figures and carry no operational
meaning. Ranges are kilometres, speeds km/h, damage is abstract hit points.
"""

from __future__ import annotations

from .model import Domain as D
from .model import Platform, Side, Weapon


def _w(
    name: str,
    targets: tuple[D, ...],
    range_km: float,
    pk: float,
    salvo: int,
    ammo: int,
    warhead: float,
    interceptable: bool = True,
) -> Weapon:
    return Weapon(name, targets, range_km, pk, salvo, ammo, warhead, interceptable)


# --------------------------------------------------------------------------- US

_US: tuple[Platform, ...] = (
    Platform(
        "cvn", "Ford-class carrier", Side.US, D.SURFACE, "carrier",
        speed_kph=55, sensor_km=450, stealth=0.0, hp=120, defense=0.50, points=110,
        weapons=(
            _w("ESSM", (D.AIR,), 50, 0.50, 4, 32, 6),
        ),
    ),
    Platform(
        "ddg", "Arleigh Burke DDG", Side.US, D.SURFACE, "destroyer",
        speed_kph=55, sensor_km=340, stealth=0.0, hp=60, defense=0.55, points=45,
        weapons=(
            _w("SM-6", (D.AIR, D.SURFACE), 370, 0.55, 2, 16, 8),
            _w("SM-2", (D.AIR,), 150, 0.50, 2, 24, 6),
            _w("Tomahawk", (D.LAND,), 1600, 0.70, 4, 12, 10),
        ),
    ),
    Platform(
        "ssn", "Virginia-class SSN", Side.US, D.SUBSURFACE, "attack submarine",
        speed_kph=45, sensor_km=260, stealth=0.70, hp=45, defense=0.15, points=50,
        weapons=(
            _w("Mk-48", (D.SUBSURFACE, D.SURFACE), 50, 0.60, 2, 12, 12),
            _w("Tomahawk", (D.LAND,), 1600, 0.70, 2, 12, 10),
        ),
    ),
    Platform(
        "f35c", "F-35C Lightning II", Side.US, D.AIR, "multirole fighter",
        speed_kph=900, sensor_km=220, stealth=0.80, hp=9, defense=0.30, points=24,
        weapons=(
            _w("AIM-120", (D.AIR,), 160, 0.55, 2, 4, 6),
            _w("JSM", (D.SURFACE,), 550, 0.60, 2, 2, 10),
            _w("JDAM", (D.LAND,), 30, 0.70, 2, 2, 8),
        ),
    ),
    Platform(
        "fa18", "F/A-18E Super Hornet", Side.US, D.AIR, "strike fighter",
        speed_kph=950, sensor_km=190, stealth=0.25, hp=9, defense=0.25, points=18,
        weapons=(
            _w("AIM-120", (D.AIR,), 160, 0.50, 2, 4, 6),
            _w("LRASM", (D.SURFACE,), 560, 0.65, 1, 2, 12),
            _w("JDAM", (D.LAND,), 30, 0.70, 2, 2, 8),
        ),
    ),
    Platform(
        "e2d", "E-2D Hawkeye", Side.US, D.AIR, "AEW&C",
        speed_kph=600, sensor_km=650, stealth=0.10, hp=6, defense=0.10, points=26,
    ),
    Platform(
        "p8", "P-8A Poseidon", Side.US, D.AIR, "maritime patrol",
        speed_kph=850, sensor_km=320, stealth=0.10, hp=8, defense=0.10, points=22,
        weapons=(
            _w("Mk-54", (D.SUBSURFACE,), 40, 0.55, 1, 6, 10),
            _w("Harpoon", (D.SURFACE,), 150, 0.50, 1, 4, 8),
        ),
    ),
    Platform(
        "b21", "B-21 Raider", Side.US, D.AIR, "stealth bomber",
        speed_kph=850, sensor_km=160, stealth=0.90, hp=12, defense=0.20, points=32,
        weapons=(
            _w("LRASM", (D.SURFACE,), 560, 0.65, 2, 4, 12),
            _w("JASSM-ER", (D.LAND,), 1000, 0.70, 2, 4, 10),
        ),
    ),
    Platform(
        "kc135", "KC-135 Stratotanker", Side.US, D.AIR, "tanker",
        speed_kph=800, sensor_km=50, stealth=0.0, hp=10, defense=0.05, points=16,
    ),
    Platform(
        "thaad", "THAAD battery", Side.US, D.LAND, "air & missile defense",
        speed_kph=5, sensor_km=350, stealth=0.10, hp=30, defense=0.65, points=28,
        weapons=(
            _w("THAAD interceptor", (D.AIR,), 200, 0.60, 2, 24, 8),
        ),
    ),
    Platform(
        "mlr", "Marine Littoral Regiment", Side.US, D.LAND, "anti-ship missiles",
        speed_kph=10, sensor_km=120, stealth=0.40, hp=25, defense=0.30, points=22,
        weapons=(
            _w("NSM", (D.SURFACE,), 185, 0.60, 2, 12, 10),
        ),
    ),
)

# -------------------------------------------------------------------------- PRC

_PRC: tuple[Platform, ...] = (
    Platform(
        "cv003", "Type 003 Fujian", Side.PRC, D.SURFACE, "carrier",
        speed_kph=55, sensor_km=420, stealth=0.0, hp=110, defense=0.45, points=100,
        weapons=(
            _w("HHQ-10", (D.AIR,), 12, 0.40, 4, 24, 4),
        ),
    ),
    Platform(
        "t055", "Type 055 Renhai", Side.PRC, D.SURFACE, "cruiser",
        speed_kph=55, sensor_km=340, stealth=0.05, hp=60, defense=0.55, points=45,
        weapons=(
            _w("YJ-18", (D.SURFACE,), 540, 0.60, 2, 16, 10),
            _w("HHQ-9", (D.AIR,), 250, 0.50, 2, 24, 6),
            _w("CJ-10", (D.LAND,), 1500, 0.65, 2, 8, 8),
        ),
    ),
    Platform(
        "t052d", "Type 052D Luyang III", Side.PRC, D.SURFACE, "destroyer",
        speed_kph=55, sensor_km=300, stealth=0.05, hp=45, defense=0.50, points=30,
        weapons=(
            _w("YJ-18", (D.SURFACE,), 540, 0.55, 2, 8, 10),
            _w("HHQ-9", (D.AIR,), 200, 0.45, 2, 16, 6),
        ),
    ),
    Platform(
        "t054a", "Type 054A Jiangkai II", Side.PRC, D.SURFACE, "frigate",
        speed_kph=50, sensor_km=220, stealth=0.05, hp=25, defense=0.40, points=16,
        weapons=(
            _w("YJ-83", (D.SURFACE,), 180, 0.50, 2, 8, 8),
            _w("HQ-16", (D.AIR,), 70, 0.45, 2, 12, 4),
        ),
    ),
    Platform(
        "t093", "Type 093 Shang SSN", Side.PRC, D.SUBSURFACE, "attack submarine",
        speed_kph=45, sensor_km=240, stealth=0.55, hp=42, defense=0.10, points=38,
        weapons=(
            _w("YJ-18", (D.SURFACE,), 540, 0.55, 2, 8, 10),
            _w("Yu-6", (D.SUBSURFACE, D.SURFACE), 45, 0.55, 2, 10, 12),
        ),
    ),
    Platform(
        "t039a", "Type 039A Yuan SSK", Side.PRC, D.SUBSURFACE, "diesel submarine",
        speed_kph=35, sensor_km=180, stealth=0.60, hp=30, defense=0.10, points=20,
        weapons=(
            _w("Yu-6", (D.SUBSURFACE, D.SURFACE), 45, 0.50, 2, 8, 12),
            _w("YJ-82", (D.SURFACE,), 180, 0.45, 1, 4, 8),
        ),
    ),
    Platform(
        "j20", "J-20 Mighty Dragon", Side.PRC, D.AIR, "stealth fighter",
        speed_kph=950, sensor_km=240, stealth=0.85, hp=9, defense=0.30, points=26,
        weapons=(
            _w("PL-15", (D.AIR,), 200, 0.55, 2, 4, 6),
            _w("YJ-91", (D.SURFACE,), 200, 0.50, 1, 2, 8),
        ),
    ),
    Platform(
        "j16", "J-16 Flanker", Side.PRC, D.AIR, "multirole fighter",
        speed_kph=950, sensor_km=190, stealth=0.25, hp=9, defense=0.20, points=18,
        weapons=(
            _w("PL-15", (D.AIR,), 200, 0.50, 2, 4, 6),
            _w("YJ-83K", (D.SURFACE,), 200, 0.55, 2, 4, 8),
        ),
    ),
    Platform(
        "h6k", "H-6K Badger", Side.PRC, D.AIR, "bomber",
        speed_kph=800, sensor_km=150, stealth=0.10, hp=12, defense=0.10, points=20,
        weapons=(
            _w("YJ-12", (D.SURFACE,), 400, 0.60, 2, 4, 12),
            _w("CJ-20", (D.LAND,), 1000, 0.65, 2, 2, 10),
        ),
    ),
    Platform(
        "kj500", "KJ-500 AEW", Side.PRC, D.AIR, "AEW&C",
        speed_kph=550, sensor_km=600, stealth=0.10, hp=6, defense=0.05, points=24,
    ),
    Platform(
        "df26", "DF-26 brigade", Side.PRC, D.LAND, "anti-ship ballistic missile",
        speed_kph=5, sensor_km=280, stealth=0.10, hp=30, defense=0.40, points=34,
        weapons=(
            _w("DF-26 ASBM", (D.SURFACE,), 1500, 0.50, 2, 12, 14),
            _w("DF-26 land", (D.LAND,), 1500, 0.60, 2, 8, 10),
        ),
    ),
    Platform(
        "hq9b", "HQ-9B SAM", Side.PRC, D.LAND, "area air defense",
        speed_kph=5, sensor_km=320, stealth=0.10, hp=30, defense=0.60, points=24,
        weapons=(
            _w("HQ-9B interceptor", (D.AIR,), 250, 0.55, 2, 24, 8),
        ),
    ),
    Platform(
        "t075", "Type 075 LHA", Side.PRC, D.SURFACE, "amphibious assault",
        speed_kph=45, sensor_km=250, stealth=0.0, hp=80, defense=0.35, points=48,
        weapons=(
            _w("HHQ-10", (D.AIR,), 12, 0.40, 4, 16, 4),
        ),
    ),
    Platform(
        "marine", "PLAN Marine Brigade", Side.PRC, D.LAND, "amphibious troops",
        speed_kph=15, sensor_km=80, stealth=0.40, hp=30, defense=0.25, points=18,
        weapons=(
            _w("Amphibious assault", (D.SURFACE, D.LAND), 20, 0.50, 2, 12, 8),
        ),
    ),
)

# --------------------------------------------------------------- US partners

_ALLIES: tuple[Platform, ...] = (
    # Japan
    Platform(
        "jmsdf_ddg", "Maya-class DDG (JMSDF)", Side.US, D.SURFACE, "Aegis destroyer",
        speed_kph=55, sensor_km=340, stealth=0.05, hp=55, defense=0.55, points=40, nation="Japan",
        weapons=(
            _w("SM-6 (JMSDF)", (D.AIR,), 300, 0.50, 2, 16, 6),
            _w("Type 17 SSM", (D.SURFACE,), 200, 0.55, 2, 8, 8),
        ),
    ),
    Platform(
        "jmsdf_ssk", "Taigei-class SSK (JMSDF)", Side.US, D.SUBSURFACE, "diesel submarine",
        speed_kph=35, sensor_km=200, stealth=0.65, hp=32, defense=0.10, points=22, nation="Japan",
        weapons=(
            _w("Type 18 torpedo", (D.SUBSURFACE, D.SURFACE), 50, 0.55, 2, 10, 12),
            _w("Harpoon (JMSDF)", (D.SURFACE,), 150, 0.45, 1, 4, 8),
        ),
    ),
    Platform(
        "j35a", "JASDF F-35A", Side.US, D.AIR, "stealth fighter",
        speed_kph=900, sensor_km=210, stealth=0.78, hp=9, defense=0.30, points=22, nation="Japan",
        weapons=(
            _w("AAM-4", (D.AIR,), 120, 0.50, 2, 4, 6),
            _w("ASM-3", (D.SURFACE,), 250, 0.55, 1, 2, 8),
        ),
    ),
    Platform(
        "j_e767", "E-767 AWACS (JASDF)", Side.US, D.AIR, "AEW&C",
        speed_kph=700, sensor_km=620, stealth=0.10, hp=7, defense=0.05, points=28, nation="Japan",
    ),
    Platform(
        "j_pac3", "PAC-3 battery (JGSDF)", Side.US, D.LAND, "air & missile defense",
        speed_kph=5, sensor_km=280, stealth=0.10, hp=26, defense=0.60, points=20, nation="Japan",
        weapons=(
            _w("PAC-3 interceptor", (D.AIR,), 120, 0.55, 2, 20, 5),
        ),
    ),
    # South Korea
    Platform(
        "rok_ddg", "Sejong the Great DDG (ROKN)", Side.US, D.SURFACE, "Aegis destroyer",
        speed_kph=55, sensor_km=330, stealth=0.05, hp=55, defense=0.55, points=38, nation="South Korea",
        weapons=(
            _w("SM-6 (ROKN)", (D.AIR,), 300, 0.50, 2, 16, 6),
            _w("Haeseong SSM", (D.SURFACE,), 250, 0.55, 2, 8, 8),
            _w("Hyunmoo", (D.LAND,), 500, 0.60, 2, 6, 8),
        ),
    ),
    Platform(
        "rok_kf21", "KF-21 Boramae (ROKAF)", Side.US, D.AIR, "multirole fighter",
        speed_kph=950, sensor_km=190, stealth=0.45, hp=9, defense=0.25, points=18, nation="South Korea",
        weapons=(
            _w("Meteor", (D.AIR,), 180, 0.55, 2, 4, 6),
            _w("Taurus", (D.LAND,), 500, 0.60, 1, 2, 8),
        ),
    ),
    Platform(
        "rok_sam", "Cheongung II battery (ROKAF)", Side.US, D.LAND, "air defense",
        speed_kph=5, sensor_km=260, stealth=0.10, hp=26, defense=0.55, points=18, nation="South Korea",
        weapons=(
            _w("Cheongung interceptor", (D.AIR,), 100, 0.50, 2, 20, 5),
        ),
    ),
    # Australia
    Platform(
        "aus_ddg", "Hobart-class DDG (RAN)", Side.US, D.SURFACE, "Aegis destroyer",
        speed_kph=55, sensor_km=320, stealth=0.05, hp=50, defense=0.50, points=34, nation="Australia",
        weapons=(
            _w("SM-6 (RAN)", (D.AIR,), 300, 0.50, 2, 12, 6),
            _w("NSM (RAN)", (D.SURFACE,), 185, 0.55, 2, 8, 8),
        ),
    ),
    Platform(
        "aus_p8", "RAAF P-8A Poseidon", Side.US, D.AIR, "maritime patrol",
        speed_kph=850, sensor_km=320, stealth=0.10, hp=8, defense=0.10, points=20, nation="Australia",
        weapons=(
            _w("Mk-54 (RAAF)", (D.SUBSURFACE,), 40, 0.55, 1, 6, 10),
            _w("Harpoon (RAAF)", (D.SURFACE,), 150, 0.50, 1, 4, 8),
        ),
    ),
    Platform(
        "aus_f35", "RAAF F-35A", Side.US, D.AIR, "stealth fighter",
        speed_kph=900, sensor_km=210, stealth=0.78, hp=9, defense=0.30, points=22, nation="Australia",
        weapons=(
            _w("AIM-120 (RAAF)", (D.AIR,), 160, 0.55, 2, 4, 6),
            _w("JSM (RAAF)", (D.SURFACE,), 550, 0.60, 1, 2, 10),
        ),
    ),
    # Philippines
    Platform(
        "phl_ffg", "Jose Rizal-class frigate (PN)", Side.US, D.SURFACE, "frigate",
        speed_kph=45, sensor_km=180, stealth=0.05, hp=18, defense=0.30, points=10, nation="Philippines",
        weapons=(
            _w("SSM-700K", (D.SURFACE,), 150, 0.45, 2, 4, 6),
            _w("Mistral", (D.AIR,), 20, 0.40, 2, 8, 3),
        ),
    ),
    Platform(
        "phl_brahmos", "BrahMos coastal battery (PAF)", Side.US, D.LAND, "coastal defense",
        speed_kph=8, sensor_km=120, stealth=0.50, hp=16, defense=0.20, points=14, nation="Philippines",
        weapons=(
            _w("BrahMos", (D.SURFACE,), 290, 0.60, 2, 6, 10),
        ),
    ),
)

CATALOG: dict[str, Platform] = {p.key: p for p in (_US + _PRC + _ALLIES)}


def get(key: str) -> Platform:
    try:
        return CATALOG[key]
    except KeyError as exc:  # pragma: no cover - defensive
        raise KeyError(f"unknown platform {key!r}; known: {sorted(CATALOG)}") from exc
