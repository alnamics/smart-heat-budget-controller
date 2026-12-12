# AGENTS.md

Guidance for coding agents working in this repository.

Smart Heat Budget Controller is a Home Assistant custom integration in
`custom_components/smart_heat_budget` (domain `smart_heat_budget`). It controls underfloor
heating with a gas boiler through a learned heat budget. It grew out of the MPX fork of SAT
(`alnamics/sat`); modules were moved from there with their tests.

## Commands

Package manager is `uv` (Python >= 3.14.2).

```sh
uv sync
uv run pytest -q --tb=line
uv run ruff check --fix && uv run ruff format
uv run ty check   # all rules are errors
```

CI runs ruff check, ruff format `--check`, `ty check`, pytest and hassfest.

## Layout

- `heat_budget.py`: the energy balance (H, C, free heat, sun, wind), the need and the dispatch
  in blocks at minimum power.
- `flow_guard.py`: learns which sets of open room valves let an ignition burn on.
- `loop_monitor.py`, `mould.py`, `efficiency.py`, `energy_signature.py`, `pressure_trend.py`,
  `boiler_stats.py`, `boiler_diagnostics.py`, `service_report.py`: monitoring.
- `readings.py`: what other entities report (power, rooms, weather, water meter, humidity).
- `warm_weather.py`, `window_detection.py`, `presence.py`, `hot_water_schedule.py`: extras the
  thermostat will use.

Modules other than the entities do not depend on Home Assistant beyond storage and states, and
have unit tests next to them in `tests/`.
