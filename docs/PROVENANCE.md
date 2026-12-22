# Provenance

This project is a fresh integration written for this repository. It is not a
fork of either upstream project.

## What came from where

| Upstream | License | What we took |
| --- | --- | --- |
| [MiroFish](https://github.com/666ghj/MiroFish) | AGPL-3.0 | Architectural idea only: a simulation world with agents that hold memory, plus an after-action report. Implemented from scratch as `engine/agents.py` and `engine/report.py`. |
| [God's Eye View](https://github.com/bilawalsidhu/gods-eye-view) | MIT | Architectural idea only: a Cesium globe that renders geospatial tracks and an ops-style HUD. Implemented from scratch as `viewer/`. |

No source code was copied from either upstream. The READMEs of both projects
were read to understand their design; the code here is original.

## Licensing note

- God's Eye View is MIT, so its ideas and any future code reuse are compatible
  with this project.
- MiroFish is AGPL-3.0. If you later link or distribute this project together
  with actual MiroFish code, the combined work would carry AGPL-3.0
  obligations. This repository contains no MiroFish code, so it is licensed
  MIT on its own.

## Data

No live data feeds are used. Every unit, position and statistic is simulated,
and the platform numbers in `engine/catalog.py` are illustrative game values.
