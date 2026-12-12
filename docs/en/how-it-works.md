# How it works

## The problem it solves

A modern gas boiler of 20–35 kW cannot turn its burner down below about 4–6 kW. A well
insulated flat with screed underfloor heating often needs only 1–3 kW. A thermostat that asks
for a flow temperature (a heating curve with a PID, as in SAT) then makes the boiler light, reach
the setpoint within minutes, cut out, wait and light again: short cycling, many ignitions, poor
efficiency and wear.

The screed floor stores heat for many hours, so it does not matter *when* within an hour the heat
arrives, only *how much*. The controller therefore works out how much heat the house needs and
delivers it in one long burn at the boiler's minimum power, about once an hour.

## The heat budget

Every control step (every 30 seconds and on each change) the budget works out the heat the house
needs now, in kW:

```
need = H × (target + offset − outside) × wind factor − S × sun − free heat
       + H × (8 × room error + integral)
```

- **H**, the heat loss (kW per kelvin between inside and outside), learned.
- **offset**: how much warmer or cooler the rooms are on average than the room sensor (from the
  room thermostats, within ±3 K).
- **outside**: the measured outside temperature plus the trend of the hourly forecast over the
  next hours (the *forecast horizon*, 3 hours by default, at most ±5 K).
- **wind factor**: the extra loss in wind above the usual, learned, at most 3 % per 10 km/h and
  only used once the wind has varied enough to show it.
- **S × sun**: the solar gain, learned from sunny hours; the sun is worked out from the sun's
  height at your location and the forecast cloud cover.
- **free heat**: people, cooking and appliances. Almost all electricity used inside ends up as
  heat, so it is the weekly mean of the house's electricity (minus loads outside the heated
  rooms, such as a car charger); until a day of it is known, 6 W per m² of heated floor.
- **room error** (target − room) brings the room back within hours; the **integral** takes up
  what the model gets wrong. It works only within 1.5 K of the target and not while the house
  recovers from a raised target, so a change of target does not wind it up; it is limited to
  ±8 K.

A room 0.5 K or more above its target gets no heat at all. After the target is lowered the house
coasts down to the new target; heating resumes 0.2 K above it, early enough for the screed to
hold the room there.

## Blocks at minimum power

The need is added up as a **credit** of heat owed. At the start of each **period** (60 minutes
by default) the budget plans one block:

```
block length = (credit + need × period) ÷ minimum power
```

- A block shorter than the **minimum burn** (10 minutes) is not worth an ignition: the heat is
  carried over to the next period.
- A pause shorter than the boiler's own relight wait is not worth one either: the block burns
  the whole period.
- Between blocks the boiler waits at least its anti-cycling time (set, or learned from how long
  the boiler itself waits before relighting; 10 minutes until known).
- A block burns at the **block setpoint**: the flow temperature the boiler holds at its minimum
  power, found by the calibration. The modulation is held at its minimum.
- Between blocks the off setpoint (10 °C) is sent and heating is disabled (or, on boilers that
  need it, left enabled until the water nears the boiler's lowest setpoint; see
  [Protections](protections.md)).
- A cylinder reheat in the last third of a period starts that period's block at once, while
  the boiler is still warm (a *piggyback*).
- Two cut-outs by the boiler in one block end it (the water cannot take the heat); four lost
  flames end it too, well before the boiler locks out. The heat stays owed for the next block.

The plan is visible on the thermostat: `heat_need_kw`, `heat_credit_kwh`, `heat_block_minutes`,
`heat_block_active`, `next_block_start` and `next_block_end`.

## The block setpoint

At minimum power the flow climbs to a plateau some kelvin above the return (more with less water
flowing) and stays there. The block setpoint must sit just above it: lower, and the boiler reaches
the setpoint and cuts the block short; far higher, and a boiler that does not keep to the
modulation limit at every moment (at ignition, say) pushes its power up.

The setup starts it at the maximum flow temperature, at your own value or at the plateau the
calibration finds. After that, unless *Follow the block setpoint* is turned
off, every block burn teaches something:

- two block burns cut short by the boiler within a day raise the setpoint by 1 K (not cut-outs
  with too little water flowing, lost flames or a boiler stopping for hot water), at most up to
  1 K under the maximum flow temperature;
- when the last six or more long block burns (10 minutes or more) all settled 3 K or more below
  the setpoint and nothing was cut short for two days, it comes down by 0.5 K, at most once a
  day and never closer than 2 K above the highest of them.

The value is saved as the block setpoint in the settings. The thermostat shows
`block_setpoint_plateau` (the highest recent plateau) and `block_setpoint_cut_shorts_24h`.

## Modulation on the coldest days

When the house needs more than the boiler's minimum power (the need, averaged over an hour,
stays above 1.1 × minimum power for two hours while the room is 0.2 K or more below its target),
blocks stop and the boiler **modulates** at the maximum flow temperature (45 °C by default). Its
modulation is capped to the share of its range the house needs, plus 10 percentage points, and
never above the *maximum modulation* setting. Blocks resume once the need stays below 0.85 ×
minimum power for an hour. The thermostat shows `modulating: true` and
`heat_budget_overloaded: true` meanwhile.

## What it learns, and how

Every hour the budget records the heat given (burner power × burn time, without hot water), the
temperatures, the sun, the wind and the electricity. Each hour it fits the balance over the last
day:

```
heat + free heat + S × sun = H × kelvin hours + C × warming
```

- **H** is fitted from the hours without sun, **S** from the clearly sunny ones on top of it,
  the **wind** effect from the dark hours.
- **C**, the heat capacity (kWh per kelvin of room temperature), corrects the balance when the
  room warms or cools over the day. It is learned slowly and kept within a believable time
  constant (C ÷ H between 30 and 200 hours).
- The memory is about two weeks: older days weigh less and less.
- Hours that teach nothing are left out: long pauses without heating (4 hours or more, and the
  3 hours the screed takes to catch up), aired rooms (a drop of 0.3 K in 30 minutes, and the hour
  after), hours with gaps in the data.
- Until about 12 fits (30 hours or so) the budget counts as *not ready*: it already controls,
  but the integral does not wind and the boiler is not handed to modulation.

The learned values are on the thermostat (`heat_loss_w_per_k`, `heat_capacity_kwh_per_k`,
`solar_gain_kw`, `free_heat_kw`, `wind_heat_loss_percent_per_10kmh`, `learning_samples`) and the
*Heat loss of the house* sensor.

### Starting values

From scratch the budget starts at 120 W/K and learns the real value within about a day. If you
know the heat loss and capacity (from an earlier controller or a measurement), give them as the
*starting heat loss* and *starting heat capacity*: the budget controls with them at once and
learns on from there. The start weighs about as much as two days of measurements, so a wrong
start still corrects itself within days. They only count until something is learned.

A *fixed* heat loss or capacity (under Heat budget → Advanced) is never learned: use it only to
test.

## Comfort schedule and setback

With a comfort schedule (a Home Assistant `schedule` that is on when the house should be at the
target), the target outside the schedule is lowered by the *setback*. The recovery starts early
enough to reach the target when the schedule turns on: the budget learns how many hours a kelvin
takes (up to 8 hours). The screed keeps giving heat after the burner stops, so the heating can
end up to an hour before the schedule does. A screed floor saves little with large setbacks:
0.5–1 K is usually enough.

## One loop for everything

Each control step, in order:

1. Monitors (totals, diagnostics, loops, mould), warm weather average, hot water schedule.
2. Switched off, paused or with the gateway offline: frost protection only.
3. Presence and window detection.
4. Inputs missing (room, target or outside temperature): the last setpoint is kept for 10
   minutes, then the boiler is handed back to its own thermostat.
5. Warm weather shutdown: heating off, hot water works.
6. The heat budget learns and plans; the block, a pause or modulation is sent, with the
   protections around it.
