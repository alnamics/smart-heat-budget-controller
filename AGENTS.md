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

CI runs ruff check, ruff format `--check`, `ty check`, pytest, hassfest and the HACS action.

## Layout

- `heat_budget.py`: the energy balance (H, C, free heat, sun, wind), the need and the dispatch
  in blocks at minimum power. A fixed H or C is never learned; a starting H or C (options
  `initial_*`) is where the learning starts, applied while nothing is learned yet, and makes
  the budget ready at once.
- Learn-only (`coordinator.learn_only`): nothing is sent, the flame is not judged against the
  plan, heating is not kept on between blocks, the flow guard learns no ignitions and the
  synchro sensors stay off.
- `flow_guard.py`: learns which sets of open room valves let an ignition burn on.
- `loop_monitor.py`, `mould.py`, `efficiency.py`, `energy_signature.py`, `pressure_trend.py`,
  `boiler_stats.py`, `boiler_diagnostics.py`, `service_report.py`: monitoring.
- `readings.py`: what other entities report (power, rooms, weather, water meter, humidity).
- `warm_weather.py`, `window_detection.py`, `presence.py`, `hot_water_schedule.py`: extras the
  thermostat uses.
- `climate.py` (`HeatBudgetClimate`): the one control path. Each step the heat budget learns
  and decides the block: a block burns at the calibrated minimum setpoint with the modulation
  at its minimum, a pause sends the off setpoint, and an overloaded budget modulates at the
  maximum setpoint with the modulation capped to the need. Around it: the flow guard, the
  relight hold after hot water, heating kept on between blocks, frost protection, warm weather,
  presets, presence, windows, hot water, monitors and the loop measurement. No PID, heating
  curve or PWM.
- `block_setpoint.py` (`BlockSetpointTuner`): the block setpoint the climate uses, raised after
  cut-short block burns and lowered towards a plateau well below it; a change is written to the
  entry's options without a reload.
- `plan_accuracy.py` (daily heat planned against given and room deviation, the *Plan accuracy*
  sensor) and `gas_meter.py` (a real gas meter's week against the estimate, or manual readings
  typed into the *Gas meter reading* number, scale the burner power the budget uses); both persist through the climate's restored attributes. The outside
  temperature is held for six hours through an outage (`current_outside_temperature`).
- `rooms.py`: whether a room thermostat's valve is open.
- `learning_backup.py`: the `export_learning` action writes the stores and settings to a file
  (gateway address left out). Nothing is taken from SAT by itself; only `restore_learning`
  (also registered as `restore_from_sat_export`), with a file named by hand and `force` set,
  puts chosen parts of such a file or of SAT's export back into an entry: it unloads the entry
  first, so the unload's own save does not overwrite the restored stores, then sets it up
  again.
- `sensor.py`, `binary_sensor.py`, `button.py`, `number.py`, `serial/sensor.py`,
  `serial/binary_sensor.py`: the entities.
- `config_flow.py`: setup (connection, sensors, house: floor area, starting heat loss and
  capacity, learn-only; rooms, block setpoint calibration and manufacturer) and the options,
  grouped as general, presets, heat budget, rooms and windows, boiler, hot water and presence.
  Options are stored flat; an `advanced` section is merged in.
- `coordinator.py` (`BoilerCoordinator`): the backend contract; `coordinator_factory.py` maps the
  configured mode to `serial/` (pyotgw), `mqtt/` (OpenTherm Gateway and EMS-ESP), `esphome/`,
  `switch/` or `fake/` (tests). Backends advertise what they can do through `supports_*`.
  With the `learn_only` option they read the boiler but send nothing.
- `boiler.py` (boiler state and status), `flame.py` (burns, cut-outs, flame losses, hidden hot
  water reheats; tested on burns recorded from a real boiler in `tests/data/`; `BlockState` is what the heat budget plans), `overshoot_protection.py` (the
  minimum setpoint calibration, run at the maximum setpoint), `manufacturer.py` and
  `manufacturers/`, `entity_ids.py` (English entity IDs).

Modules other than the entities do not depend on Home Assistant beyond storage and states, and
have unit tests next to them in `tests/`.

`blueprints/automation/smart_heat_budget/` holds the problem alert and morning summary
blueprints.

## Documentation

User documentation is in `docs/en` and `docs/pl` (the README files link to it). Keep both in step
with any change to settings, entities, attributes, repair issues, actions or behaviour; the
settings tables give the defaults from `OPTIONS_DEFAULTS`.
