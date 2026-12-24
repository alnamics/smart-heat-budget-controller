# Protections

## Room loops and water flow

- **No open loop, no ignition.** With room thermostats configured, the boiler lights only while
  at least one of them asks for heat (its `hvac_action` is heating, or, without one, the room is
  below its target by the valve offset). With all closed, the budget builds up no heat debt.
- **Valve opening time.** Thermal actuators take minutes to open; the boiler waits that long
  after a loop starts opening (one loop open long enough is enough).
- **Flow guard.** When only a few loops are open, too little water may flow: the burner heats the
  small volume within a minute and cuts out. The guard learns which combinations of open loops
  cut out (a cut-out within 60 seconds, a burn that held 3 minutes counts as taken) and how far
  the water rises at an ignition. With such a combination a block waits, at most *Wait for an open
  loop* (45 minutes) in all, for another loop to open or for the water to cool enough that the
  rise fits under the setpoint. Where the water stays too warm, it keeps waiting and tries once
  in 6 hours; the heat stays owed. A short burn whose flame was lost with the water still cool
  (see [Monitoring](monitoring.md)) teaches the guard nothing. Attributes: `flow_guard_sets`, `flow_guard_waits`,
  `flow_guard_ignition_rise`.

## Hot water

- **Relight hold.** Right after a cylinder reheat the heat exchanger is still hot: lit for
  heating at once, the flow jumps some 10 K within seconds and the boiler cuts out. The block's
  setpoint is held down for at least a minute and until the flow is the *relight margin* below the
  block setpoint, at most three minutes, while the pump carries the heat into the floor. A burn
  already under way after 15 seconds is not stopped.
- **Hidden reheats.** Some boilers (the Lumea among them) reheat the cylinder without flagging
  it; a burn is taken as hot water from the temperatures it shows.
- **Piggyback.** A reheat late in a period brings that period's block forward while the boiler
  is warm.

## Heating kept on between blocks

Some combi boilers swing their diverter valve to the cylinder as soon as heating is disabled, so
the pump overrun pulls the cylinder's heat into the floor. With *Keep heating enabled between
blocks* heating stays enabled at the off setpoint, which these boilers raise to their own lowest
setpoint (25 °C on Baxi boards), and:

- the block's burn is left to go out by itself (up to 10 minutes);
- once the water cools to within 1 K of the boiler's lowest setpoint, heating is disabled until
  the next block, so the boiler does not light against it;
- a boiler that still lights in a pause (judged after a minute, so an unflagged hot water burn is
  not mistaken) has heating disabled between blocks for the next hour.

The thermostat then shows *idle* with `heating_kept_on: true`.

## The floor

- **Maximum flow temperature** (45 °C by default) caps every setpoint, also while modulating.
- **Maximum flow for the screed**: a flow above it for 3 minutes raises a repair issue.

## The house

- **Frost protection** while switched off: a room at or below the threshold (6 °C) is heated with
  30 °C water until it is 1 K warmer, then the boiler is handed back.
- **Warm weather shutdown**: while the daily mean outside temperature (with the next 12 hours of
  forecast) is at or above the threshold, central heating stays off; it comes back 2 K below.
- **Windows**: contact sensors or detection from a temperature drop pause the heating (Activity
  preset) and restore the target afterwards.
- **Outside temperature outage** (a sensor down, the internet gone for a weather entity): the
  last reading is kept, moved by what the hourly forecast expected since, for up to 6 hours
  (`outside_temperature_source`: `held` or `forecast`). Put a local outside sensor first.
- **Inputs missing**: without the room, target or outside temperature the last setpoint is kept
  for 10 minutes, then the boiler is handed back to its own thermostat.

## Handing the boiler back

The gateway's override is released, so the boiler's own thermostat takes over, when:

- the thermostat is switched off;
- the integration is unloaded, reloaded or deleted, or Home Assistant stops;
- the inputs have been missing for 10 minutes.

A calibration, switching off or unloading cancel a running calibration first; the control loop
always finishes its step before the boiler is released.
