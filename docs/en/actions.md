# Actions

Run them from Developer tools → Actions or from automations and scripts.

## Measure the loops

`smart_heat_budget.measure_loops`, target: the thermostat.

Measures the water flow of each heating loop. All room thermostats are turned off and the burner
runs at minimum power to measure the base flow of the loops without an actuator; then each room
is opened alone (target 30 °C) and its loop's flow is the rise over the base. Each step waits the
valve opening time (6 minutes when none is set) plus 5 minutes and takes 10 settled samples:
about 15 minutes per room. The thermostats are put back as they were (also after a restart in
the middle), and the result arrives as a notification and in the `loop_measurement` attribute.

It needs room thermostats, a boiler that takes a setpoint, the thermostat in heat mode and not
learning only. Avoid using hot water while it runs.

```yaml
action: smart_heat_budget.measure_loops
target:
  entity_id: climate.heating
```

## Export learning

`smart_heat_budget.export_learning`, target: the thermostat.

Writes what was learned (the heat budget, the flame history, the totals, the boiler
diagnostics, the mould risk) and the settings, with the block setpoint, to
`smart_heat_budget_export_<name>_<date>.json` in the configuration folder. The gateway address
is left out. A notification gives the file name. Keep it as a backup before a reinstall, a move
to another server or an update.

```yaml
action: smart_heat_budget.export_learning
target:
  entity_id: climate.heating
```

## Restore learning

`smart_heat_budget.restore_learning`: for an emergency or a move.

Puts chosen parts of an export back: this integration's own (`export_learning`) or SAT's
(`sat.export_learning`). Nothing happens without `force: true`; only a file name in the
configuration folder is accepted. The entry is unloaded, the parts are written, and it is set up
again, so its own state is not saved over the restored one. What it learned itself in those
parts is replaced. `restore_from_sat_export` is the same action under its earlier name.

| Field | Meaning |
|---|---|
| `config_entry_id` | The entry to restore into (a picker in the UI). |
| `file` | The export's file name. |
| `force` | Must be `true`. |
| `parts` | Any of `heat_budget` (heat loss, capacity, free heat, sun, wind, integral), `flame` (burn history, relight wait), `boiler_stats` (totals), `boiler_diagnostics`, `mould`, `block_setpoint`; all when left out. |

```yaml
action: smart_heat_budget.restore_learning
data:
  config_entry_id: 01JXXXXXXXXXXXXXXXXXXXXXXX
  file: smart_heat_budget_export_heating_20261213_1300.json
  force: true
  parts: [heat_budget, block_setpoint]
response_variable: restored
```

The response lists the parts restored and when the export was made.
