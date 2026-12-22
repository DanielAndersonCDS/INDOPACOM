# Indo-Pacific Wargame

A simulation-first wargame of a hypothetical US/China contingency in the
Indo-Pacific, combining two ideas:

- **MiroFish** ([666ghj/MiroFish](https://github.com/666ghj/MiroFish)): a
  multi-agent swarm engine that builds a world, runs agents inside it, and
  writes a report. Here that becomes the **Python decision engine**: commander
  agents with memory, a tick loop, and an after-action report.
- **God's Eye View** ([bilawalsidhu/gods-eye-view](https://github.com/bilawalsidhu/gods-eye-view)):
  a CesiumJS 3D globe for live geospatial tracks. Here that becomes the
  **playback viewer**: units, areas and engagements drawn on a globe.

The engine decides what happens. The globe shows it. Every platform is
simulated: carriers, destroyers, submarines, fighters, bombers, AEW, tankers,
SAM batteries, anti-ship ballistic missiles, amphibious ships and troops.

> This is a game model with illustrative numbers. It is not a forecast, and it
> is not suitable for operational, safety-critical, or real-world planning use.

## Quick start

Requirements: Python 3.11+ (tested on 3.14), a modern browser. The viewer pulls
CesiumJS and OSM tiles from a CDN, so it needs network access.

```powershell
# 1. run a scenario -> out/taiwan.json + out/taiwan.md
python -m engine run scenarios/taiwan-strait-2027.json --out out/taiwan.json --report out/taiwan.md

# 2. serve the project, then open the viewer
python -m http.server 8000
#    http://localhost:8000/viewer/                 (defaults to out/taiwan.json)
#    http://localhost:8000/viewer/?data=../out/scs.json
```

Other commands:

```powershell
python -m engine list          # bundled scenarios
python -m engine platforms     # the unit catalog
python -m unittest discover -s tests
```

The run also uses the local LLM commander automatically when the `FineTuning`
model is present. Add `--llm off` to skip it, or read the next section.

## Local LLM commander

`engine/llm.py` puts the small local model from the sibling `FineTuning` folder
in the loop. With `--llm auto` (the default):

- it looks for `FineTuning/models/*.gguf` (override with `INDOPAC_LLM_DIR`)
- it reuses a running llama-server on port 8080, or starts one
- every `--llm-interval` ticks (default 8) it asks the model for a stance,
  aggression plus a focus domain, as strict JSON
- that stance is blended into the commander's aggression and focus, and the
  rationale is recorded in the after-action report
- it falls back to the deterministic policy if the model is missing, slow, or
  returns junk

The model runs on CPU at a few tokens per second, so it advises the commander
rather than micromanaging units. Use `--llm off` for a fast deterministic run,
or raise `--llm-interval` to cut the calls further.

## One-click exe

```powershell
.\build_exe.ps1                     # -> dist\indopac-wargame.exe
.\dist\indopac-wargame.exe           # runs a scenario, serves the globe, opens the browser
```

The exe bundles the engine, scenarios and viewer. It starts a local server and
opens `http://127.0.0.1:8000/viewer/`. Double-clicking uses the defaults
(Taiwan scenario, heuristic commander). Useful flags:

```powershell
.\dist\indopac-wargame.exe --scenario south-china-sea-2026
.\dist\indopac-wargame.exe --llm auto     # add the local LLM commander
.\dist\indopac-wargame.exe --check        # run once and exit
```

The LLM stays off by default in the exe so it starts fast. The viewer still
needs internet access for the CesiumJS CDN and OpenStreetMap tiles.

## Scenarios

| File | Theater | Character |
| --- | --- | --- |
| `scenarios/taiwan-strait-2027.json` | Taiwan Strait, Luzon Strait, Philippine Sea | Large multi-domain crisis, 48 hourly ticks |
| `scenarios/south-china-sea-2026.json` | Scarborough Shoal, Spratly, Palawan | Short sharp clash, 40 ticks of 45 minutes |

A scenario is plain JSON: bounds, named areas, objectives, rules of engagement,
and an order of battle that references the platform catalog by key. Add your own
by copying one and changing the `order_of_battle`.

## Alliances

The US side can be reinforced with partner contingents. Each nation brings its
own platforms, tagged by nation in the timeline and report, but fights in the
US bloc.

```powershell
python -m engine run scenarios/taiwan-strait-2027.json --us-allies "Japan,South Korea"
```

Or set it in a scenario file:

```json
"allies": { "US": ["Japan", "Australia"] }
```

Available partners: **Japan**, **South Korea**, **Australia**, **Philippines**
(aliases like `JP`, `ROK`, `AUS`, `PHL` also work). The `PRC` key exists but no
partner contingents are defined for it yet. Contingents live in
`engine/allies.py`, so adding a nation is one registry entry plus its platforms
in the catalog.

The exe takes the same flag: `.\dist\indopac-wargame.exe --us-allies Japan`.

## How the two halves fit

```
scenario.json ──▶ engine (Python) ──▶ out/timeline.json ──▶ viewer (Cesium)
                     │                       │
                     ├ commander agents      ├ per-tick unit positions
                     ├ detection / combat     ├ events (kills, hits)
                     └ after-action report    └ escalation + score
```

- The **engine** owns the world state and is deterministic for a given seed.
- The **timeline** is the only interface between the two halves, so you can
  swap the viewer, replay old runs, or diff two runs of the same scenario.
- The **viewer** is stateless: it just plays a timeline.

See `docs/ARCHITECTURE.md` for the data shapes and the tick loop, and
`docs/PROVENANCE.md` for exactly what came from each upstream project.

## Unit catalog

Both sides field air, surface, subsurface and land units, each with sensors,
stealth, survivability and weapon loadouts:

- **US:** Ford-class carrier, Arleigh Burke DDG, Virginia SSN, F-35C, F/A-18E,
  E-2D, P-8A, B-21, KC-135, THAAD, Marine Littoral Regiment.
- **PRC:** Type 003 carrier, Type 055, Type 052D, Type 054A, Type 093 SSN,
  Type 039A SSK, J-20, J-16, H-6K, KJ-500, DF-26 brigade, HQ-9B, Type 075,
  PLAN Marine Brigade.

Stats live in `engine/catalog.py`. They are chosen to make the game behave
plausibly, not to represent real capabilities.

## Layout

```
engine/        Python simulation (model, catalog, combat, agents, sim, report, cli)
scenarios/     Scenario definitions (JSON)
viewer/        Cesium globe playback (index.html, app.js, style.css)
tests/         Engine tests
docs/          Architecture and provenance
out/           Generated timelines and reports (git-ignored)
```
