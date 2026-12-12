# Smart Heat Budget Controller

🇵🇱 [Polska wersja](README.pl.md)

> [!WARNING]
> Early version. Start in learn-only mode and keep your current thermostat in control until the
> plan in the thermostat's attributes looks right.

A Home Assistant integration for **underfloor heating with a gas boiler whose lowest power is
above what the house needs**. Instead of a heating curve and a PID it keeps a heat budget:

- it learns how much heat the house loses per kelvin (H) and stores (C), with the free heat of
  people and appliances taken from the house's electricity or its floor area;
- each period it works out the heat the house needs from the forecast and a slow correction on
  the room temperature;
- it burns that heat in one long block at the boiler's minimum power, so the boiler starts
  about once an hour instead of short-cycling;
- it protects the ignitions: it waits for enough water to flow through the room loops and for
  the water to cool after a hot water reheat, and learns how far the water rises at a start;
- it watches the boiler: flame losses, hidden cylinder reheats, the water pressure (with the
  pump's head taken out), a dirty heat exchanger, the floor temperature, the gas use against
  the weather, the room loops' balance and the mould risk at cold walls.

The boilers it is made for: a combi or system boiler of 20–35 kW in a flat or a well insulated
house that needs 1–3 kW, with screed underfloor heating and a 45 °C flow limit. It was
developed on a De Dietrich Lumea (Baxi Nuvola Duo-tec platform) through an OpenTherm Gateway.

## Installation

In HACS add `https://github.com/alnamics/smart-heat-budget-controller` as a custom repository of
the Integration type, install it and restart Home Assistant. Then add **Smart Heat Budget
Controller** under Settings → Devices & services.

## Switching from SAT

The controller takes nothing from SAT: set it up by hand, and it learns the house from scratch.

1. In SAT run the `sat.export_learning` action (Developer tools → Actions) once, as a spare.
   It writes `sat_export_<name>_<date>.json` to the configuration folder, without the gateway
   address.
2. Disable the SAT entry: an OpenTherm Gateway over serial or network takes one connection.
3. Add the integration. On the **House** step give the floor area and, if you know it, the
   starting heat loss (SAT shows it as `heat_loss_w_per_k`): the budget controls with it at once
   and learns on from there. Tick **Learn only** if the boiler's thermostat should keep control
   for the first days: the integration then reads the boiler but sends it nothing. Compare the
   plan (`heat_need_kw`, `heat_block_minutes`) with what the house does, then turn learn-only
   off under Configure → General.
4. To go back, disable this entry and enable SAT again.

### Restoring from SAT's export, in an emergency

Only when you name the file and force it, `smart_heat_budget.restore_from_sat_export` puts
chosen parts of the export back: the heat budget (heat loss, capacity, free heat), the flame
history, the totals, the boiler diagnostics, the mould risk or the block setpoint. The
thermostat reloads, and what it learned itself in those parts is replaced.

```yaml
action: smart_heat_budget.restore_from_sat_export
data:
  config_entry_id: <the entry>
  file: sat_export_salon_20261212_2130.json
  force: true
  parts: [heat_budget]
```

## Settings

The setup asks for the boiler connection, the inside and outside temperature, the room
thermostats that open the floor loops and the block setpoint, which the calibration finds by
running the boiler at minimum power for up to 40 minutes. Everything else is under Configure:

- **General**: learn only, the maximum flow temperature (used when the boiler modulates on the
  coldest days), the block setpoint, frost protection, sensor age; advanced: the target step,
  the calibration timeouts and the maximum modulation.
- **Presets**: the room temperatures of the presets.
- **Heat budget**: the floor area, the starting heat loss and capacity, the house's electricity
  for the free heat, loads outside
  the house (a car charger), the weather forecast and its horizon, a comfort schedule with a
  setback, warm weather shutdown; advanced: a fixed heat loss and capacity, the period and the
  shortest block.
- **Rooms and windows**: the valve opening time, window sensors or detection from the
  temperature, and how long a block waits for another loop.
- **Boiler**: keeping heating enabled between blocks, the relight margin after hot water, the
  boiler's anti-cycling time, the screed limit, gas use and price, the service date.
- **Hot water** and **Presence**: the cylinder schedule and legionella boost; away and return.

## Plan

1. Learning and monitoring modules with their tests (0.1).
2. Boiler connections (0.2).
3. The thermostat and its entities (0.3).
4. Setup and settings screens, HACS (0.4).
5. **Learning from scratch**; a forced restore from SAT's export for an emergency (0.5).

## Field report

What the boiler, the floor and the heat budget showed during development is in the
[field report of the SAT MPX fork](docs/sat-mpx/README.md).

## Origin and licence

Built on the [Smart Autotune Thermostat](https://github.com/Alexwijn/SAT) by Alex Wijnholds and
[SAT v2](https://github.com/bellini666/SAT) by Thiago Bellini Ribeiro, through the
[MPX fork](https://github.com/alnamics/sat) where the heat budget was developed and tested.
Licensed under the GNU GPL v3, as they are.
