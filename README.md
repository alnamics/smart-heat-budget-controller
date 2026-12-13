# Smart Heat Budget Controller

🇵🇱 [Polska wersja](README.pl.md)

> [!WARNING]
> Early version. Start in learn-only mode and keep your current thermostat in control until the
> plan in the thermostat's attributes looks right.

A Home Assistant integration for **underfloor heating with a gas boiler whose lowest power is
above what the house needs**. Instead of a heating curve and a PID it keeps a heat budget: it
learns how much heat the house loses and burns that heat in long blocks at the boiler's minimum
power, so the boiler starts about once an hour instead of short-cycling.

It is made for a combi or system boiler of 20–35 kW in a flat or a well insulated house that
needs 1–3 kW, with screed underfloor heating and a 45 °C flow limit, and was developed on a De
Dietrich Lumea (Baxi Nuvola Duo-tec platform) through an OpenTherm Gateway.

## Features

- **Heat budget**: learns the heat loss (H), heat capacity (C), solar gain and the effect of
  wind; free heat from the house's electricity (with loads outside such as a car charger left
  out) or the floor area; plans with the weather forecast; corrects on the room temperature.
- **Blocks at minimum power**, one per period, at a block setpoint that is calibrated once and
  then follows the block burns; **modulation**
  at the maximum flow temperature, capped to the need, on the coldest days.
- **Starting values** from an earlier controller, or learning from scratch; a **learn-only**
  mode that reads the boiler and sends nothing.
- **Comfort schedule** with setback and a learned recovery; **presets**; following a
  **thermostat**'s target.
- **Protections**: room loops and valve opening time, a **flow guard** that learns which open
  loops let an ignition burn, a **relight hold** after hot water, **heating kept on between
  blocks** for boilers that swing their diverter valve, frost protection, warm weather shutdown,
  windows (sensors or detection from the temperature), presence and return distance, handing the
  boiler back when inputs are missing.
- **Hot water**: comfort and eco temperatures on a schedule, a weekly legionella boost.
- **Monitoring and repairs**: water pressure and its trend, boiler faults, flame losses, a dirty
  heat exchanger, a screed overheat, too little water flow, a cylinder cooled by heating, gas use
  against the weather, the service date, mould risk; airing advice, loop balance and a loop
  measurement; gas, heat, efficiency and daily summaries; a service report.
- **Connections**: OpenTherm Gateway (serial, network or MQTT), EMS-ESP, ESPHome OpenTherm, an
  on/off switch.
- **Robust and checkable**: the outside temperature held through an outage, a backup of what
  was learned, a daily plan accuracy sensor, a gas meter check of the burner power, a dashboard
  card and blueprints for alerts and a morning summary.
- English and Polish.

## Documentation

- [How it works](docs/en/how-it-works.md)
- [Installation and setup](docs/en/setup.md), including switching from SAT
- [Settings](docs/en/settings.md)
- [Protections](docs/en/protections.md)
- [Entities](docs/en/entities.md)
- [Monitoring and repairs](docs/en/monitoring.md)
- [Actions](docs/en/actions.md)
- [Dashboard and notifications](docs/en/dashboard.md)
- [Troubleshooting](docs/en/troubleshooting.md)

## Installation

In HACS add `https://github.com/alnamics/smart-heat-budget-controller` as a custom repository of
the Integration type, install it and restart Home Assistant. Then add **Smart Heat Budget
Controller** under Settings → Devices & services. See [Installation and setup](docs/en/setup.md).

## Field report

What the boiler, the floor and the heat budget showed during development is in the
[field report of the SAT MPX fork](docs/sat-mpx/README.md).

## Origin and licence

Built on the [Smart Autotune Thermostat](https://github.com/Alexwijn/SAT) by Alex Wijnholds and
[SAT v2](https://github.com/bellini666/SAT) by Thiago Bellini Ribeiro, through the
[MPX fork](https://github.com/alnamics/sat) where the heat budget was developed and tested.
Licensed under the GNU GPL v3, as they are.
