# Troubleshooting

**The setup says it cannot connect to the gateway.** A serial or network OpenTherm Gateway
takes one connection: disable SAT, the OpenTherm Gateway integration or anything else connected
to it. Check the address (`socket://host:25238` or `/dev/ttyUSB0`).

**The boiler does not light.** Look at the thermostat's attributes:
- `learn_only: true`: nothing is sent; turn it off under Configure → General.
- `valves_open: false`: no room thermostat asks for heat.
- `heat_block_minutes: 0` with `heat_budget_room_too_warm` or `heat_budget_coasting`: the room
  is warm enough.
- `flow_guard_waits` growing: blocks wait for another loop or cooler water (at most 45
  minutes each).
- `warm_weather_shutdown: true`: the daily mean outside is above the threshold.
- The *Heating control* binary sensor and its `problems` attribute: gateway offline, inputs
  missing.

**The first days are too warm or too cold.** From scratch the budget starts at 120 W/K and needs
about a day to learn the house; the room correction works from the first hour. Give the
*starting heat loss* and *capacity* if you know them. Watch the *Heat loss of the house* sensor
settle.

**Blocks are cut short by the boiler.** The block setpoint is too close to the flow the boiler
reaches at minimum power. With *Follow the block setpoint* on it goes up by itself after two cut
blocks in a day; otherwise run *Calibrate block setpoint* with several loops open, or raise it by
a few kelvin. At the maximum flow temperature there is no room left: too little water flows, so
open more loops or check the filter (the log says *too little water flows, open more loops*).

**The boiler lights in pauses.** With *Keep heating enabled between blocks* a boiler that lights
against its own lowest setpoint has heating disabled in pauses for an hour; if it happens often,
turn the setting off.

**Hot water cools when heating starts.** The *Heating cools the hot water cylinder* issue points
at the diverter valve; *Keep heating enabled between blocks* helps on boilers that swing the
valve when heating is disabled.

**Many synchro problems while learning only.** They are off while learning only; if they show,
the boiler does not follow the setpoint (gateway mode, another controller connected).

**The calibration fails.** Keep loops open, avoid hot water while it runs, and if it stops on a
timeout, enter the value it reached by hand (the failure notification gives it).

**Going back to SAT.** Disable this entry and enable SAT; SAT's files were not touched.

**Logs.** Add to `configuration.yaml`:

```yaml
logger:
  logs:
    custom_components.smart_heat_budget: debug
```

The diagnostics download (the entry's ⋮ menu) collects the settings (the gateway address left
out), the thermostat's attributes and the boiler's last messages.
