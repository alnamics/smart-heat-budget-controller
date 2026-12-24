# Monitoring and repairs

The controller watches the boiler, the floor and the rooms all the time, also while switched off
(summer hot water counts too). Problems become **repair issues** (Settings → Repairs) that clear
themselves once the cause is gone; the ones active are in the `active_issues` attribute.

## Repair issues

| Issue | Raised when | Clears |
|---|---|---|
| Not controlling the boiler | The setup keeps failing for 5 minutes (gateway unreachable, MQTT down). | When the setup succeeds. |
| Low water pressure | Below 0.8 bar for 10 minutes. | Above 0.9 bar. |
| Water pressure keeps falling | The standing pressure (pump off) falls by 0.05 bar a week or more, 0.1 bar in all. | When it stops falling. |
| The boiler reports a fault | A fault flag for a minute, with the manufacturer code. | When the boiler no longer reports it. |
| The boiler often loses its flame | 6 or more heating burns lost their flame in a day (worn or misplaced ionisation electrode, flue gas drawn back in, gas pressure). | 2 or fewer. |
| The heat exchanger may need cleaning | Over the last day of settled burns near minimum power the flue gas was 12 K or more warmer than the return. | 9 K or less. |
| Flow water too hot for the floor | Flow above the screed limit for 3 minutes. | A day later. |
| Too little water through the heating | Flow 20 K or more above the return for 5 minutes in settled burns (closed loops, a clogged filter, air). | 12 K or less. |
| Heating cools the hot water cylinder | The cylinder drops 2 K or more in the first minutes of a heating burn, median of the last burns (a diverter valve that does not close). | 1 K or less. |
| Gas use went up | Last week used 30 % more gas per degree day than the weeks before, at comparable weather. | Back within 15 %. |
| Boiler service due | The last service date plus the interval has passed. | When a new date is set. |
| Mould risk | The air at the coldest surfaces of a room (outside wall corners) averaged 80 % or more relative humidity over a day. | 75 % or less. |

## Boiler and flame

- **Flame health**: stuck on, stuck off (heat asked but no flame), short cycling, blocks cut short
  by the boiler.
- **Boiler health**: offline gateway, faults, missing data.
- **Flame losses** in heating burns are counted (`flame_losses_24h`); a lost flame far below the
  setpoint is told apart from a cut-out at the setpoint. A burn counts as a lost flame when its
  water was more than 3 °C below the setpoint for over 30 s, in at least two readings, and the
  flame went out before it warmed again (the temperature spike right after the ignition does not
  count), or when its water never came near the setpoint. When the boiler reports a heating limit
  of its own below the setpoint, that limit counts. Without a flow temperature reading a lost
  flame cannot be told and every burn that ends early counts as cut short by the boiler; with
  readings further apart than 30 s some short burns do too.
- **Hidden hot water reheats**: reheats the boiler does not flag; with a water meter, reheats no
  tap explains (`cylinder_reheats_without_draw`).
- **Pressure trend**: from the standing pressure, so the pump's head does not count; a top-up is
  recognised.

## Rooms and floor

- **Open loops**: how many of the room loops are open now.
- **Estimated water flow**: from the burner power and the flow/return spread of settled burns.
- **Loops to rebalance**: over a day the controller compares each room's temperature with its
  target and the time its valve stays open, and advises which rotameters to open or close a
  little.
- **Loop measurement**: measures each loop's flow; see [Actions](actions.md).

## Mould and airing

From each room's temperature and humidity (room thermostats or their device's humidity sensor,
and the inside humidity sensor) and the outside temperature, the controller estimates the air at
the coldest surfaces. The *Worth airing* sensor turns on while a room is humid (60 % or more, or
70 % at the surfaces) and the outside air is dry enough to take moisture out; it lists the rooms
and how much drier the air would get.

## Gas, heat and efficiency

- Running totals: burner starts and hours (heating and hot water), heat for heating and hot
  water (kWh), gas (m³) and its cost, heating degree days (base 18 °C). They fit the Energy
  dashboard and long-term statistics.
- **Boiler power** and **gas consumption** now, from the modulation and the gas use settings.
- **Estimated boiler efficiency** on the gross calorific value, from the flue gas temperature
  (or, for a condensing boiler without one, the return).
- **Yesterday's summary**: gas, heat, starts, burner hours, degree days, room minimum, mean and
  maximum, outdoor mean, flame losses, reheats and issues of the day before.
- **Energy signature**: gas per degree day, week against the weeks before; behind the *Gas use
  went up* issue.

## Plan accuracy

The *Plan accuracy* sensor closes each day at midnight: the heat the budget planned against the
heat the burner gave for space heating, and how far the room was from its target (mean, mean
absolute, largest). A room within 0.1–0.3 K on average with the heat given close to the plan
means the budget knows the house; a large share above 1 with a warm room, or below 1 with a cold
one, means it is still learning or something changed.

## Gas meter

With a real gas meter (Boiler settings) the controller compares, day by day, the gas the meter
counted with the gas estimated from the burner. Over the last week (at least 3 days with 0.5 m³
or more) the ratio, kept within 0.7–1.3, scales the burner power the heat budget plans and
learns with. A meter reset starts a fresh day.

Without a meter in Home Assistant, read the meter by hand: type the reading into the *Gas meter
reading* number (on the device page or a dashboard) now and then, for example once a week. Two
readings at least 3 days and 5 m³ apart, within the last 60 days, give the same correction from
the oldest and the newest. A lower reading than the last one (a new meter) starts over.

## Service report

The *Service report* button puts what the controller counted and noticed into one notification
for the service technician: the boiler; burner starts and hours, heating mode starts, gas and
heat; for the last day the flame losses, the cylinder drop at heating start, reheats, pressure
and its trend, flue gas above return; open repair issues; yesterday's summary; the fault codes
and boiler parameters reported over OpenTherm and their changes; the block setpoint and the
maximum flow temperature.
