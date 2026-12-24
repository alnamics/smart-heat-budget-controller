# Settings

All settings are under Settings → Devices & services → Smart Heat Budget Controller →
*Configure*. Saving reloads the integration. Some are shown only for boilers that take a flow
setpoint (everything but a switch) or that report and take a modulation (OpenTherm Gateway).

## General

| Setting | Default | What it does |
|---|---|---|
| Learn only | off | Read the boiler and learn, send it nothing. See [Setup](setup.md#learn-only). |
| Maximum flow temperature | 45 °C | Used when the boiler modulates on the coldest days. For a screed floor at most 45–50 °C. Not above the limit set in the boiler itself: not every boiler reports it, and its normal stops at that limit then look like lost flames. |
| Block setpoint | from the setup | The flow temperature the boiler holds at its minimum power; blocks burn at it. |
| Follow the block setpoint | on | Raises it by 1 K after two cut-short blocks in a day and lowers it by 0.5 K a day while long block burns settle 3 K or more below it. See [How it works](how-it-works.md#the-block-setpoint). |
| Mode after a start without saved state | heat | Heat or off, when nothing was restored. |
| Frost protection while off | 6 °C | While switched off, a room this cold is heated with 30 °C water until it is 1 K warmer. 0 turns it off. |
| Maximum age of a temperature reading | 6 h | An older reading counts as a stalled sensor. |
| *Advanced*: target temperature step | 0.5 °C | Step of the target in the thermostat. |
| *Advanced*: Calibration: wait for the flame | 10 min | How long the calibration waits for the burner to light. |
| *Advanced*: Calibration: wait for a steady flow | 40 min | How long it waits for the flow to settle (at least 5 minutes). |
| *Advanced*: maximum modulation | 100 % | Caps the boiler's power while it modulates (OpenTherm). |

## Presets

| Setting | Default |
|---|---|
| Comfort | 22 °C |
| Home | 21 °C |
| Sleep | 19 °C |
| Away | 16 °C |
| Activity (also used while a window is open) | 10 °C |
| Pass the target to the boiler's thermostat | off |

Choosing a temperature equal to a preset selects that preset. *Pass the target* keeps the room
thermostat attached to the boiler on the same target, as a backup if Home Assistant fails.

## Heat budget

| Setting | Default | What it does |
|---|---|---|
| Heated floor area | 0 m² | Free heat of 6 W/m² until the electricity is known. 0 leaves it out. |
| Starting heat loss | 0 W/K | Where learning starts; the budget controls with it at once. 0 starts at 120 W/K. Counts only until something is learned. |
| Starting heat capacity | 0 kWh/K | Where the capacity starts. 0 derives it from the heat loss (80 hours). |
| Electricity of the house | none | A power sensor of the whole house (W or kW). Its weekly mean is the free heat. |
| Electricity used outside the house | none | Power sensors of loads outside the heated rooms (a car charger, a garden pump), taken off. |
| Power used outside above | 0 kW | House readings above this are a load outside without its own sensor and are left out. 0 keeps all. |
| Weather forecast | none | Hourly forecast: its trend over the horizon and the cloud cover for the sun. |
| Forecast horizon | 3 h | How far ahead the forecast counts. A screed floor wants 6–8. |
| Comfort schedule | none | A `schedule` that is on when the house should be at the target. |
| Setback outside the schedule | 0 K | How much cooler outside the schedule. |
| Warm weather shutdown | 0 °C | Heating off while the daily mean outside is at or above this, back on 2 K below. Hot water keeps working. 0 never. |
| *Advanced*: fixed heat loss | 0 W/K | Fixes H: nothing is learned. 0 learns (recommended). |
| *Advanced*: fixed heat capacity | 0 kWh/K | Fixes C. 0 learns (recommended). |
| *Advanced*: period | 60 min | One block per period: 30, 60, 90 or 120 minutes. Longer gives fewer, longer burns. |
| *Advanced*: minimum burn | 10 min | The shortest block worth an ignition; less heat waits for the next period. |

## Rooms and windows

| Setting | Default | What it does |
|---|---|---|
| Valve opening time | 0 | How long the room thermostats' actuators take to open; the boiler waits this long for a loop that just opened. |
| Room thermostat valve offset | 0 K | For room thermostats that do not report whether they heat: a room counts as wanting heat while it is at least this much below its target. |
| Window and door sensors | none | While one is open for the minimum time, heating pauses (Activity preset) until it closes. |
| Minimum time a window is open | 15 s | |
| Detect open windows from the temperature | off | Without contact sensors: a drop of 0.8 K in 10 minutes or 0.3 K in 30 minutes pauses heating until the room stops cooling (2 hours at most). Needs tenths of a degree. |
| Wait for an open loop | 45 min | When ignitions with only some loops open keep cutting out, a block waits at most this long for another loop or cooler water. 0 never waits. |

## Boiler

| Setting | Default | What it does |
|---|---|---|
| Keep heating enabled between blocks | off | For combi boilers that swing their diverter valve to the cylinder when heating is disabled (Baxi, De Dietrich Lumea). See [Protections](protections.md). |
| Relight margin after hot water | 10 K | After a cylinder reheat, heating lights once the flow is this far below the block setpoint (1–3 minutes). 0 lights at once. |
| Boiler anti-cycling time | 0 | The boiler's own wait before relighting. 0 learns it from the burns (10 minutes until known). |
| Maximum flow for the screed | 55 °C | Flow above this for 3 minutes raises a repair issue. 0 turns it off. |
| Condensing boiler | on | For the efficiency estimate without a flue gas sensor. |
| Gas use at minimum power | 0 m³/h | For the gas estimate and the power when the boiler does not report it. |
| Gas use at maximum power | 0 m³/h | |
| Heat per cubic metre of gas | 10.2 kWh/m³ | About 24 for propane. |
| Gas meter | none | A real gas meter (total, m³). Over the last week its gas against the estimated gas corrects the burner power the budget plans and learns with (0.7–1.3, after 3 days). Without one, read the meter by hand into the *Gas meter reading* number. |
| Gas price per cubic metre | 0 | With distribution, in your currency. 0 turns the cost sensor off. |
| Last boiler service | none | A repair issue reminds you when the next one is due. |
| Service interval (months) | 12 | |

## Hot water

Shown for boilers whose hot water setpoint can be set.

| Setting | Default | What it does |
|---|---|---|
| Hot water temperature | 0 °C | 0 leaves the hot water to the boiler. |
| Eco temperature | 0 °C | Outside the schedule's hours; 0 uses the hot water temperature all day. |
| Hot water schedule | none | A `schedule` that is on in the hours hot water is used. |
| Water meter | none | A total water meter: the cylinder checks then leave out starts with a tap open. |
| Legionella boost day | off | Once a week the cylinder is held at 60 °C for an hour (given up after 4 hours). |
| Legionella boost start | 03:00 | |

## Presence

| Setting | Default | What it does |
|---|---|---|
| Presence | none | People, device trackers, zones, groups, binary sensors. Away after 30 minutes with nobody home: the Away preset, the previous one back on return. |
| Distance to home | none | A Proximity distance sensor, so a slow floor starts warming early. |
| Return distance | 0 km | How close someone must be for the heating to come back; 0 waits until they are home. |
| Outdoor humidity | none | For the *Worth airing* sensor; without it the weather entity gives it. |
