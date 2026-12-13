# Dashboard and notifications

## A dashboard card

Paste this as a card in *Edit dashboard → Add card → Manual*. Replace `heating` with the name
of your entry as it appears in the entity IDs (for example `climate.heating`); the entity IDs are
English whatever the language.

```yaml
type: vertical-stack
cards:
  - type: thermostat
    entity: climate.heating
  - type: markdown
    content: >-
      {% set c = 'climate.heating' %}
      {% set start = state_attr(c, 'next_block_start') %}
      {% set end = state_attr(c, 'next_block_end') %}
      **Plan:** {{ state_attr(c, 'heat_need_kw') }} kW,
      block {{ state_attr(c, 'heat_block_minutes') }} min
      {%- if start and end %}, next {{ as_local(as_datetime(start)).strftime('%H:%M') }}–{{ as_local(as_datetime(end)).strftime('%H:%M') }}{% endif %}
      {%- if state_attr(c, 'modulating') %} · **modulating**{% endif %}
      {%- if state_attr(c, 'learn_only') %} · **learning only**{% endif %}

      **Block setpoint:** {{ state_attr(c, 'minimum_setpoint') }} °C ·
      **flow now:** {{ state_attr(c, 'setpoint') }} °C sent

      **Learned:** {{ state_attr(c, 'heat_loss_w_per_k') }} W/K,
      {{ state_attr(c, 'heat_capacity_kwh_per_k') }} kWh/K,
      free heat {{ state_attr(c, 'free_heat_kw') }} kW
      {%- if not state_attr(c, 'heat_budget_ready') %} (still learning){% endif %}

      **Outside:** {{ state_attr(c, 'outside_temperature') }} °C
      ({{ state_attr(c, 'outside_temperature_source') }})
  - type: entities
    entities:
      - sensor.heating_plan_accuracy
      - sensor.heating_heat_loss_of_the_house
      - sensor.heating_open_loops
      - sensor.heating_flame_status
      - binary_sensor.heating_heating_control
      - binary_sensor.heating_boiler_health
      - binary_sensor.heating_flame_health
  - type: history-graph
    hours_to_show: 24
    entities:
      - entity: climate.heating
      - entity: sensor.heating_heat_need
```

It shows the thermostat; the plan (need, block minutes, the next block), whether the boiler
modulates or the integration only learns; the block setpoint and the flow sent; what the budget
learned; the outside temperature and where it comes from (`sensor`, `held` or `forecast` during
an outage); the plan accuracy, heat loss, open loops and flame status; the three problem
sensors; and the last day of the room temperature against the heat need.

## Blueprints

Two automation blueprints come with the integration. Import them under Settings → Automations
& scenes → Blueprints → *Import blueprint* with these addresses:

- **Problem alert**:
  `https://github.com/alnamics/smart-heat-budget-controller/blob/main/blueprints/automation/smart_heat_budget/problem_alert.yaml`
  sends a message when *Heating control*, *Boiler health* or *Flame health* stays on for the
  chosen time (5 minutes by default), with the problems they list.
- **Morning summary**:
  `https://github.com/alnamics/smart-heat-budget-controller/blob/main/blueprints/automation/smart_heat_budget/daily_summary.yaml`
  sends yesterday's gas, heat, burner starts, room and outside temperatures, how far the room
  was off target with the heat planned and given, and the day's issues, at the chosen time.

In both, *Send with* is any action, such as `notify.mobile_app_<phone>` with
`message: "{{ message }}"`.
