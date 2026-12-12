# Smart Heat Budget Controller

🇵🇱 [Polska wersja](README.pl.md)

> [!WARNING]
> Work in progress. The thermostat, the boiler connections and the monitoring are in place; the
> setup screens follow in 0.4, so the integration cannot be added from the interface yet. Keep
> your current thermostat in control.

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

## Plan

1. Learning and monitoring modules with their tests (0.1).
2. **Boiler connections** (0.2): OpenTherm Gateway over serial/network and MQTT, ESPHome,
   EMS-ESP, an on/off switch; flame tracking and the boiler state; the minimum setpoint
   calibration; the manufacturers; a learn-only mode that sends the boiler nothing.
3. **The thermostat** (0.3): one control path through the heat budget, with a fallback to
   modulation on the coldest days, and its entities; on the first start it takes over what
   SAT learned for the same boiler, leaving SAT's files as they are for a switch back.
4. Settings, room loops, schedules, presence, windows, hot water, repair issues; documentation.

## Field report

What the boiler, the floor and the heat budget showed during development is in the
[field report of the SAT MPX fork](docs/sat-mpx/README.md).

## Origin and licence

Built on the [Smart Autotune Thermostat](https://github.com/Alexwijn/SAT) by Alex Wijnholds and
[SAT v2](https://github.com/bellini666/SAT) by Thiago Bellini Ribeiro, through the
[MPX fork](https://github.com/alnamics/sat) where the heat budget was developed and tested.
Licensed under the GNU GPL v3, as they are.
