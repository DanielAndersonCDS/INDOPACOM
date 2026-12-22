# Architecture

## Data shapes

The engine is built around a few explicit types (`engine/model.py`):

- `Platform`: an immutable platform type. Sensors, stealth, HP, defense,
  points, and a tuple of `Weapon`.
- `Unit`: one live platform. It holds position, current HP, remaining ammo per
  weapon, home base, mission, target and kill count.
- `Zone`: a named circular area of the theater.
- `Event`: a timestamped, located thing that happened (kill, hit, ...).
- `Snapshot`: one frame of the timeline (all units, this tick's events,
  escalation, score).

`Scenario` (`engine/scenario.py`) is the input. It owns the bounds, zones,
objectives, rules of engagement and the starting units. `Simulation`
(`engine/sim.py`) owns the mutable run.

## The tick loop

One tick is `detect -> decide -> move -> detect -> engage -> snapshot`:

1. **Detect.** For each side, a unit is seen if any living unit of that side is
   within `sensor_km * (1 - stealth * 0.6)`. Detection is what gates targeting:
   nothing is shot at that has not been seen.
2. **Decide.** Each side's `Commander` agent assigns every unit a `Mission`
   and, if one is visible, a target. Units with an offensive role keep it even
   with no target so they can sweep forward.
3. **Move.** Each unit moves toward its target, holding at 80% of weapon range
   to stay in the basket. With no target, strike/ASW/amphibious units head for
   the nearest contested area. Everything else returns to its base. Movement is
   `speed_kph * tick_hours`, clamped to the scenario bounds.
4. **Detect again** after movement, so closing the distance can create shots.
5. **Engage.** Shooters fire one salvo at their best target in range. Each shot
   rolls `pk`, then the target's `defense` can defeat it. Hits subtract
   `warhead` from HP. Kills update points, escalation and the losing
   commander's memory.
6. **Snapshot.** Append the frame to the timeline.

## Agents

`Commander` (`engine/agents.py`) is the MiroFish-inspired layer:

- Traits: `aggression` and `caution`.
- Memory: a bounded deque of recent loss values.
- `pressure`: a 0..1 read on recent pain.
- `effective_aggression`: traits, escalation and pressure combined. A
  commander that keeps losing becomes more conservative.

The default policy is deterministic and needs no LLM. `rationale` is a hook
where a language model could narrate or override decisions, but nothing in the
simulation depends on it.

### The optional LLM advisor

`engine/llm.py` implements `LLMAdvisor`, a rate-limited bridge to the local
llama.cpp model. When one is attached, `Commander.decide` asks it for a stance
every `interval` ticks and blends the answer into its own state:

- `aggression` is averaged with the heuristic value, so the model nudges
  rather than replaces the policy.
- `focus` reorders what multi-role units look for first (air, surface,
  subsurface or land).
- `rationale` is stored, deduplicated, and printed in the report.

If the model is absent, times out, or returns text that does not parse as the
expected JSON, `stance` returns `None` and the deterministic path runs
unchanged. This is why the test suite never needs a model.

## Timeline contract

`engine run` writes:

```jsonc
{
  "scenario": { "key", "name", "description", "start_time", "tick_minutes", "objectives" },
  "bounds":   { "lat_min", "lat_max", "lon_min", "lon_max" },
  "zones":    [ { "key", "name", "lat", "lon", "radius_km", "contested" } ],
  "platforms":{ "<key>": { "name", "side", "domain", "role", "points" } },
  "snapshots": [
    {
      "t": 0, "label": "T+00h",
      "units":  [ { "id", "side", "key", "platform", "domain", "lat", "lon",
                    "hp", "status", "mission", "kills" } ],
      "events": [ { "kind", "side", "text", "lat", "lon", "sev" } ],
      "escalation": 0.35,
      "score": { "US": 0.0, "PRC": 0.0 }
    }
  ]
}
```

The viewer only reads this contract, which is why it can replay any run, any
scenario, or a file produced earlier.

## Determinism

`Simulation` uses a single `random.Random(seed)` from the scenario. Shooter
order is shuffled from the same stream. The same seed and the same ticks give
the same timeline, which the test suite checks.

## Viewer

`viewer/app.js` is a small Cesium application:

- OSM imagery through `UrlTemplateImageryProvider` (no token), dimmed for a dark
  ops look.
- Zones drawn as ellipses, contested ones in orange.
- One point entity per unit, colored by side and faded by remaining HP.
- Event markers spawned per tick and culled after a few ticks.
- A HUD with transport controls, a scrub slider, escalation bar, score, and an
  engagement feed.

The globe is deliberately stateless: no game logic lives in JavaScript.
