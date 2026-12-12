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

## Restore from a SAT export

`smart_heat_budget.restore_from_sat_export`: emergency only.

Puts chosen parts of what SAT learned back, from the file SAT's `sat.export_learning` action
wrote to the configuration folder. Nothing happens without `force: true`; only a file name in the
configuration folder is accepted. The entry is unloaded, the parts are written, and it is set up
again, so its own state is not saved over the restored one. What it learned itself in those
parts is replaced.

| Field | Meaning |
|---|---|
| `config_entry_id` | The entry to restore into (a picker in the UI). |
| `file` | The export's file name, e.g. `sat_export_salon_20261212_2130.json`. |
| `force` | Must be `true`. |
| `parts` | Any of `heat_budget` (heat loss, capacity, free heat, sun, wind, integral), `flame` (burn history, relight wait), `boiler_stats` (totals), `boiler_diagnostics`, `mould`, `block_setpoint`; all when left out. |

```yaml
action: smart_heat_budget.restore_from_sat_export
data:
  config_entry_id: 01JXXXXXXXXXXXXXXXXXXXXXXX
  file: sat_export_salon_20261212_2130.json
  force: true
  parts: [heat_budget]
response_variable: restored
```

The response lists the parts restored and when the export was made.
