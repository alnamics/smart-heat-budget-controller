# Entities

Entity IDs are English whatever the system language (`climate.<name>`,
`sensor.<name>_heat_need`, …); the names shown follow the language.

## The thermostat (`climate`)

Heat or off, a target temperature and the presets (none, comfort, home, sleep, away, activity).
It shows *heating* while the boiler heats the house and *idle* in pauses (also while heating is
kept enabled between blocks).

Main attributes:

| Attribute | Meaning |
|---|---|
| `setpoint`, `minimum_setpoint` | The flow temperature sent now, and the block setpoint. |
| `block_setpoint_auto`, `block_setpoint_plateau`, `block_setpoint_cut_shorts_24h` | Following the block setpoint. |
| `block`, `modulating` | The block now (on/off), and whether the boiler modulates instead. |
| `learn_only` | Whether only learning. |
| `heat_need_kw`, `heat_credit_kwh`, `heat_block_minutes`, `heat_block_active` | The plan. |
| `next_block_start`, `next_block_end` | When the next block is planned, if the need stays. |
| `heat_loss_w_per_k`, `heat_capacity_kwh_per_k`, `solar_gain_kw`, `free_heat_kw`, `free_heat_source` | What the budget learned or uses. |
| `wind_heat_loss_percent_per_10kmh`, `wind_correction_active` | The wind effect. |
| `heat_budget_ready`, `learning_samples`, `learning_paused` | How far the learning is. |
| `heat_budget_target`, `heat_budget_coasting`, `heat_budget_room_too_warm` | The target used (with schedule and recovery), coasting down after a lowered target, no heat while too warm. |
| `minimum_pause_minutes` | The pause between blocks in use. |
| `hot_water_piggybacks` | Blocks brought forward by a reheat. |
| `valves_open`, `heating_kept_on` | A room loop is open; heating left enabled in a pause. |
| `relative_modulation_value` | The modulation cap sent. |
| `flow_guard_sets`, `flow_guard_waits`, `flow_guard_ignition_rise` | The flow guard. |
| `boiler_flame_timing`, `flame_losses_24h` | Mean burn length, flame losses in a day. |
| `boiler_temperature_derivative`, `boiler_temperature_tracking`, `boiler_temperature_cold` | The flow temperature tracker. |
| `outside_temperature`, `outside_temperature_source`, `current_humidity`, `error` | Inputs; the outside source is `sensor`, `held` or `forecast`; `error` is target minus room. |
| `plan_accuracy` | The day so far and yesterday (also on the *Plan accuracy* sensor). |
| `gas_meter_factor`, `gas_meter_days`, `gas_meter_last_day` | The gas meter's correction of the burner power. |
| `pressure_trend_bar_per_week`, `flue_return_gap`, `cylinder_drop_at_heating_start`, `active_issues` | Boiler diagnostics. |
| `mould_risk`, `airing` | Mould risk and airing advice per room. |
| `outside_temperature_mean`, `warm_weather_shutdown` | Warm weather shutdown. |
| `occupancy`, `window_open_detected`, `frost_protection_active` | Extras. |
| `hot_water_setpoint_sent`, `hot_water_legionella_boost` | Hot water schedule. |
| `loop_measurement`, `loop_measurement_step` | The loop measurement. |

## Sensors

| Sensor | When | Meaning |
|---|---|---|
| Heat need | always | The heat the budget works out now (kW); credit and block minutes as attributes. |
| Heat loss of the house | always | Learned H (W/K); `ready` attribute. |
| Plan accuracy | always | Yesterday's mean absolute room deviation from the target (K); `yesterday` and `today`: heat planned and given, their share, mean and largest deviation, heating hours. |
| Error value | always | Target minus room temperature. |
| Flame status | always | Healthy, idle, stuck on, stuck off, blocks cut short, short cycling, not enough data. |
| Boiler status | always | Hot water, preheating, heating up, at or near the setpoint, cooling down, anti-cycling, pump starting, waiting for the flame, idle, … |
| Flame starts in the last hour | always | |
| Boiler manufacturer | always | |
| Burner starts, Burner hours, Heat for space heating, Heat for hot water, Heating degree days, Burner starts for hot water, Burner hours for hot water, Hot water mode starts, Hot water mode hours | always | Running totals for statistics and the Energy dashboard. |
| Heating mode starts, Heating mode hours | boiler reports it | |
| Estimated gas use | gas use set or OpenTherm | Running total in m³. |
| Estimated gas cost | with a gas price | |
| Boiler power, Boiler gas consumption | OpenTherm (gas consumption with both gas use settings) | Now, from the modulation. |
| Estimated boiler efficiency | always | From the flue gas (or the return) temperature. |
| Estimated water flow | always | l/min from the burner power and the flow/return spread of settled burns. |
| Yesterday's summary | always | Gas (state), heat, starts, burner hours, degree days, room min/mean/max, outdoor mean, flame losses, cylinder reheats, issues. |
| Cylinder cooling by heating | always | Cylinder drops in the last day that began as heating started or stopped. |
| Open loops, Loops to rebalance | with room thermostats | How many loops are open; rotameter advice per room. |
| Boiler fault code | OpenTherm over MQTT | |

## Binary sensors

| Binary sensor | When | On means |
|---|---|---|
| Heating control | always | The controller should control the boiler but does not (`problems`: gateway offline, inputs missing, boiler data missing, control loop stalled). |
| Boiler health, Flame health | always | A boiler or flame problem. |
| Control setpoint synchro, Relative modulation synchro, Central heating synchro | setpoint / modulation control | The boiler has not followed for a minute (off while learning only). |
| Worth airing | weather forecast or outdoor humidity | The flat is humid and the outside air dry enough for airing to help; per-room advice as attributes. |
| Window | window sensors | A window is open. |
| Boiler fault | OpenTherm over MQTT | |

## Buttons and number

| Entity | Meaning |
|---|---|
| Calibrate block setpoint | Runs the calibration (up to 40 minutes) and stores the value; not while learning only. |
| Service report | A notification with what the controller saw of the boiler, for a service visit. |
| Scan OpenTherm IDs | Serial/network OTGW: asks the boiler which OpenTherm data it supports (`OpenTherm IDs` sensor). |
| Hot water setpoint (number) | The cylinder temperature, where the boiler takes it. |
| Gas meter reading (number) | Without a gas meter entity: type the meter's reading in; see [Monitoring](monitoring.md#gas-meter). |

## OpenTherm Gateway entities

With a serial or network OTGW the gateway's own readings are added as entities, named with
their source (thermostat or boiler): status flags, temperatures (flow, return, hot water,
outside, exhaust, heat exchanger), pressure, modulation, fan speed, setpoints and limits, burner
and pump starts and hours, OpenTherm and product versions, and the gateway's own settings.
Disable those you do not need in the entity settings.
