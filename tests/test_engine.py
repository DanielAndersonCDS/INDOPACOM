"""Tests for the wargame engine. Run: python -m unittest discover -s tests"""

from __future__ import annotations

import json
import random
import tempfile
import unittest
from pathlib import Path

from engine import catalog
from engine.agents import Commander
from engine.combat import best_weapon, detects, resolve_shot
from engine.geo import haversine_km, move_toward
from engine.llm import LLMAdvisor, parse_stance
from engine.model import Domain, Mission, Side, Unit, Zone
from engine.scenario import Scenario
from engine.sim import Simulation

ROOT = Path(__file__).resolve().parent.parent
SCEN = ROOT / "scenarios" / "taiwan-strait-2027.json"


def _unit(key: str, lat: float, lon: float, uid: str | None = None) -> Unit:
    p = catalog.get(key)
    return Unit(
        id=uid or f"{p.side.value}-{key}",
        platform=p,
        lat=lat,
        lon=lon,
        hp=p.hp,
        ammo={w.name: w.ammo for w in p.weapons},
        home=(lat, lon),
    )


class GeoTest(unittest.TestCase):
    def test_haversine_known(self):
        # Manila to Taipei is roughly 1160 km.
        d = haversine_km(14.6, 120.98, 25.03, 121.57)
        self.assertGreater(d, 1050)
        self.assertLess(d, 1250)

    def test_move_stops_at_target(self):
        lat, lon = move_toward(0, 0, 0, 10, 10_000)
        self.assertAlmostEqual(lat, 0)
        self.assertAlmostEqual(lon, 10)


class CatalogTest(unittest.TestCase):
    def test_every_platform_has_side_and_unique_key(self):
        keys = [p.key for p in catalog.CATALOG.values()]
        self.assertEqual(len(keys), len(set(keys)))
        for p in catalog.CATALOG.values():
            self.assertIsInstance(p.side, Side)
            self.assertIsInstance(p.domain, Domain)

    def test_unknown_platform_raises(self):
        with self.assertRaises(KeyError):
            catalog.get("no-such-platform")


class AlliesTest(unittest.TestCase):
    def test_contingent_extends_order_of_battle(self):
        base = Scenario.load(SCEN)
        aug = Scenario.load(SCEN, allies={"US": ["Japan", "South Korea"]})
        self.assertGreater(len(aug.units), len(base.units))
        self.assertEqual(aug.allies["US"], ["Japan", "South Korea"])
        allied = [u for u in aug.units if u.platform.nation in ("Japan", "South Korea")]
        self.assertTrue(allied)
        self.assertTrue(all(u.side is Side.US for u in allied))

    def test_alias_and_unknown_ally(self):
        from engine import allies

        self.assertEqual(allies.normalize("jp"), "Japan")
        with self.assertRaises(KeyError):
            Scenario.load(SCEN, allies={"US": ["Atlantis"]})

    def test_allied_positions_clamped_to_bounds(self):
        sc = Scenario.load(SCEN, allies={"US": ["South Korea"]})
        b = sc.bounds
        for u in sc.units:
            self.assertGreaterEqual(u.lat, b["lat_min"])
            self.assertLessEqual(u.lat, b["lat_max"])
            self.assertGreaterEqual(u.lon, b["lon_min"])
            self.assertLessEqual(u.lon, b["lon_max"])


class CombatTest(unittest.TestCase):
    def test_detection_respects_stealth(self):
        aew = _unit("e2d", 20, 120)
        stealth = _unit("j20", 20, 125)  # ~530 km east
        noisy = _unit("h6k", 20, 125)
        self.assertTrue(detects(aew, noisy))
        # Stealth shrinks the range; the J-20 may fall outside it.
        self.assertLessEqual(
            detects(aew, stealth) and 1 or 0,
            detects(aew, noisy) and 1 or 0,
        )

    def test_shot_consumes_ammo_and_can_damage(self):
        rng = random.Random(0)
        ddg = _unit("ddg", 20, 120)
        target = _unit("t054a", 20, 120.1)
        w = best_weapon(ddg, target, haversine_km(ddg.lat, ddg.lon, target.lat, target.lon))
        self.assertIsNotNone(w)
        before = ddg.ammo[w.name]
        fired, hits, dmg, destroyed = resolve_shot(ddg, target, w, rng)
        self.assertEqual(fired, min(w.salvo, before))
        self.assertLess(ddg.ammo[w.name], before)
        self.assertGreaterEqual(hits, 0)
        self.assertGreaterEqual(dmg, 0)
        self.assertIsInstance(destroyed, bool)

    def test_no_weapon_out_of_range(self):
        ddg = _unit("ddg", 20, 120)
        far = _unit("t054a", 0, 160)  # thousands of km away
        self.assertIsNone(best_weapon(ddg, far, haversine_km(ddg.lat, ddg.lon, far.lat, far.lon)))


class CommanderTest(unittest.TestCase):
    def test_pressure_rises_with_losses(self):
        cmd = Commander(Side.US, aggression=0.5, caution=0.8)
        self.assertEqual(cmd.pressure, 0.0)
        cmd.remember_loss(80)
        self.assertGreater(cmd.pressure, 0.0)
        self.assertLess(cmd.effective_aggression(0.5), 0.5)

    def test_decide_assigns_missions(self):
        ddg = _unit("ddg", 20, 120)
        enemy = _unit("t055", 20, 120.5)
        cmd = Commander(Side.US, aggression=0.8)
        cmd.decide([ddg], {ddg.id: ddg, enemy.id: enemy}, {enemy.id}, 0.5, [])
        self.assertIn(ddg.mission, set(Mission))
        self.assertEqual(ddg.target_id, enemy.id)


class _FakeLLM:
    def __init__(self, reply):
        self.reply = reply
        self.calls = 0

    def chat(self, system, user, max_tokens=64, temperature=0.3):
        self.calls += 1
        return self.reply


class LLMAdvisorTest(unittest.TestCase):
    def test_parse_stance_valid(self):
        s = parse_stance('{"aggression": 0.7, "focus": "surface", "rationale": "press"}')
        self.assertEqual(s["aggression"], 0.7)
        self.assertEqual(s["focus"], "surface")

    def test_parse_stance_rejects_garbage(self):
        self.assertIsNone(parse_stance("no json here"))
        self.assertIsNone(parse_stance('{"focus": "air"}'))
        self.assertIsNone(parse_stance(None))

    def test_parse_stance_clamps_and_drops_bad_focus(self):
        s = parse_stance('{"aggression": 5, "focus": "space"}')
        self.assertEqual(s["aggression"], 1.0)
        self.assertIsNone(s["focus"])

    def test_advisor_rate_limits_calls(self):
        fake = _FakeLLM('{"aggression": 0.5, "focus": "air", "rationale": "hold"}')
        adv = LLMAdvisor(fake, interval=5)
        adv.stance("US", 0, 0.5, "air=1", "none", 0.0, 0.5)
        adv.stance("US", 3, 0.5, "air=1", "none", 0.0, 0.5)
        self.assertEqual(fake.calls, 1)
        adv.stance("US", 5, 0.5, "air=1", "none", 0.0, 0.5)
        self.assertEqual(fake.calls, 2)

    def test_commander_uses_advisor(self):
        fake = _FakeLLM('{"aggression": 0.9, "focus": "surface", "rationale": "press the fleet"}')
        cmd = Commander(Side.US, advisor=LLMAdvisor(fake, interval=1))
        ddg = _unit("ddg", 20, 120)
        enemy = _unit("t055", 20, 120.4)
        cmd.decide([ddg], {ddg.id: ddg, enemy.id: enemy}, {enemy.id}, 0.5, [], tick=0)
        cmd.decide([ddg], {ddg.id: ddg, enemy.id: enemy}, {enemy.id}, 0.5, [], tick=1)
        self.assertEqual(cmd.focus, "surface")
        self.assertEqual(len(cmd.notes), 1)  # repeated rationale is not logged twice
        self.assertIn("press the fleet", cmd.notes[0])
        self.assertEqual(ddg.target_id, enemy.id)

    def test_commander_survives_bad_reply(self):
        cmd = Commander(Side.PRC, advisor=LLMAdvisor(_FakeLLM("garbage"), interval=1))
        ddg = _unit("t052d", 20, 120)
        cmd.decide([ddg], {ddg.id: ddg}, set(), 0.5, [], tick=0)
        self.assertIsNotNone(ddg.mission)


class SimulationTest(unittest.TestCase):
    def test_deterministic_with_same_seed(self):
        a = Simulation(Scenario.load(SCEN))
        b = Simulation(Scenario.load(SCEN))
        a.run(6)
        b.run(6)
        self.assertEqual(a.timeline()["snapshots"], b.timeline()["snapshots"])

    def test_timeline_shape(self):
        sim = Simulation(Scenario.load(SCEN))
        sim.run(4)
        tl = sim.timeline()
        self.assertEqual(len(tl["snapshots"]), 5)  # T+0 plus 4 ticks
        snap = tl["snapshots"][0]
        for field in ("t", "label", "units", "events", "escalation", "score"):
            self.assertIn(field, snap)
        self.assertIn("US", snap["score"])
        self.assertIn("PRC", snap["score"])

    def test_escalation_bounded(self):
        sim = Simulation(Scenario.load(SCEN))
        sim.run(48)
        self.assertGreaterEqual(sim.escalation, 0.0)
        self.assertLessEqual(sim.escalation, 1.0)

    def test_report_mentions_scenario(self):
        sim = Simulation(Scenario.load(SCEN))
        sim.run(4)
        rep = sim.report()
        self.assertIn("Taiwan Strait Contingency", rep)
        self.assertIn("Force exchange", rep)

    def test_cli_writes_files(self):
        from engine.cli import main

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "tl.json"
            rep = Path(tmp) / "rep.md"
            rc = main([
                "run", str(SCEN), "--ticks", "3", "--out", str(out), "--report", str(rep),
                "--quiet", "--llm", "off", "--us-allies", "Japan",
            ])
            self.assertEqual(rc, 0)
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertIn("snapshots", data)
            self.assertEqual(data["scenario"]["allies"]["US"], ["Japan"])
            self.assertTrue(rep.read_text(encoding="utf-8").startswith("# After-action"))


if __name__ == "__main__":
    unittest.main()
