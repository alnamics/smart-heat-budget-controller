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
- `coordinator.py` (`BoilerCoordinator`): the backend contract; `coordinator_factory.py` maps the
  configured mode to `serial/` (pyotgw), `mqtt/` (OpenTherm Gateway and EMS-ESP), `esphome/`,
  `switch/` or `fake/` (tests). Backends advertise what they can do through `supports_*`.
  With the `learn_only` option they read the boiler but send nothing.
- `boiler.py` (boiler state and status), `flame.py` (burns, cut-outs, flame losses, hidden hot
  water reheats; `BlockState` is what the heat budget plans), `overshoot_protection.py` (the
  minimum setpoint calibration, run at the maximum setpoint), `manufacturer.py` and
  `manufacturers/`, `entity_ids.py` (English entity IDs).

Tests that need the whole integration set up or its translations (the MQTT gateway commands,
the boiler temperature tracker through the climate, English entity IDs, the flame restore) come
back with the thermostat.

Modules other than the entities do not depend on Home Assistant beyond storage and states, and
have unit tests next to them in `tests/`.
