# Installation and setup

## What you need

- A gas boiler with OpenTherm (or EMS for Bosch, Junkers, Buderus), or one switched on and off
  by a relay.
- One of these connections:
  - **OpenTherm Gateway** (OTGW) over serial or the network (`socket://host:25238` or
    `/dev/ttyUSB0`);
  - **OpenTherm Gateway over MQTT** (the OTGW firmware's MQTT);
  - **EMS-ESP** over MQTT;
  - an **ESPHome** OpenTherm device;
  - a **switch**, valve or input boolean that turns the boiler on.
- A room temperature sensor, ideally with tenths of a degree, and an outside temperature (a
  sensor or a weather entity).
- Optionally the room thermostats (Better Thermostat, TRVs, Zigbee thermostats) that open the
  floor loops, a power sensor of the whole house, an hourly weather forecast.

## Installation

1. In HACS → Integrations → ⋮ → Custom repositories add
   `https://github.com/alnamics/smart-heat-budget-controller`, type *Integration*.
2. Install *Smart Heat Budget Controller* and restart Home Assistant.
3. Settings → Devices & services → Add integration → *Smart Heat Budget Controller*.

An OpenTherm Gateway in the network (hostname `otgw`) or publishing over MQTT is also found by
itself and offered under *Discovered*.

## The setup steps

1. **Connection**: pick how the boiler is reached and name it. For a serial or network OTGW the
   setup connects once to check the address; the gateway takes one connection, so stop anything
   else connected to it first.
2. **Sensors**: the inside temperature the target is kept at, the outside temperature (several
   may be given; the first that reports is used, weather entities last; put a local sensor, such
   as the boiler's outside sensor read by the gateway, first) and optionally the *Inside humidity*
   (for the mould risk and airing advice).
3. **House**:
   - *Heated floor area*: gives the free heat (6 W/m²) until the electricity is known;
   - *Starting heat loss* and *Starting heat capacity*: where the learning starts, if you know
     them (0 learns from scratch);
   - *Learn only*: see below.
4. **Rooms**:
   - *Thermostat to follow*: a climate whose target becomes the target here (for example the
     OpenTherm room thermostat);
   - *Room thermostats*: the thermostats whose valves open the floor loops. The boiler only
     lights while one is open, and the flow guard learns which combinations let enough water
     through. Leave empty if the loops are always open.
5. **Block setpoint** (not for a switch), where blocks start burning:
   - *The maximum flow temperature* (recommended): with the modulation held at its minimum the
     boiler cannot heat past the flow it settles at, so the highest setpoint is safe; following
     the block setpoint then brings it down towards that flow, half a kelvin a day;
   - *Enter my own value*: from an earlier controller (SAT's overshoot protection value);
   - *Calibrate*: runs the boiler at minimum power for up to 40 minutes and takes the flow where
     it settles; keep some loops open. A failed calibration offers the value it reached.
6. **Manufacturer**: preselected from the boiler's OpenTherm member ID when it is known.

Everything can be changed later: the connection, sensors and rooms through *Reconfigure*, the
rest under *Configure* (see [Settings](settings.md)).

## Learn only

With *Learn only* the integration reads the boiler and learns, but sends it nothing: the boiler's
own thermostat keeps control. Use it to watch the plan for a few days before handing over:
compare `heat_need_kw` and `heat_block_minutes` with what the house does, and the *Heat loss of
the house* sensor with what you expect. Turn it off under Configure → General.

While learning only, the flame is not judged against the plan, heating is not kept on between
blocks, the flow guard learns no ignitions, the synchro sensors stay off, and frost protection,
the hot water schedule, the calibration and the loop measurement do nothing.

## Switching from SAT

The controller takes nothing from SAT by itself: it is set up by hand and learns the house anew.

1. In SAT (the MPX fork, 5.2.0.65 or later) run the `sat.export_learning` action once (Developer
   tools → Actions, target: the SAT thermostat). It writes `sat_export_<name>_<date>.json` to the
   configuration folder, without the gateway address: a spare in case the new learning goes
   wrong.
2. Note SAT's `heat_loss_w_per_k` and `heat_capacity_kwh_per_k` attributes and its block
   setpoint (the overshoot protection value).
3. Disable the SAT entry: a serial or network OTGW takes one connection.
4. Add this integration; give the noted values as the starting heat loss, starting heat capacity
   and block setpoint.
5. Under Configure set what SAT had: the electricity sensors, loads outside, keeping heating on
   between blocks, the maximum flow temperature, presets, hot water, presence.

To go back, disable this entry and enable SAT again; SAT's own files were never changed.

If the new learning goes wrong, chosen parts of the export can be put back with the
[`restore_learning`](actions.md#restore-learning) action.

## Removing

Deleting the entry hands the boiler back to its own thermostat and removes what was stored: the
heat budget, flame history, totals, diagnostics, mould risk and loop measurement.
