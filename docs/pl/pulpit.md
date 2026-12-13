# Pulpit i powiadomienia

## Karta na pulpit

Wklej jako kartę w *Edytuj pulpit → Dodaj kartę → Ręcznie*. Zamień `heating` na nazwę swojego
wpisu w identyfikatorach encji (np. `climate.ogrzewanie`); identyfikatory są angielskie bez
względu na język, ale nazwa wpisu w nich zostaje.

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
      blok {{ state_attr(c, 'heat_block_minutes') }} min
      {%- if start and end %}, następny {{ as_local(as_datetime(start)).strftime('%H:%M') }}–{{ as_local(as_datetime(end)).strftime('%H:%M') }}{% endif %}
      {%- if state_attr(c, 'modulating') %} · **modulacja**{% endif %}
      {%- if state_attr(c, 'learn_only') %} · **tylko nauka**{% endif %}

      **Nastawa bloku:** {{ state_attr(c, 'minimum_setpoint') }} °C ·
      **zasilanie teraz:** {{ state_attr(c, 'setpoint') }} °C wysłane

      **Nauczone:** {{ state_attr(c, 'heat_loss_w_per_k') }} W/K,
      {{ state_attr(c, 'heat_capacity_kwh_per_k') }} kWh/K,
      obce ciepło {{ state_attr(c, 'free_heat_kw') }} kW
      {%- if not state_attr(c, 'heat_budget_ready') %} (jeszcze się uczy){% endif %}

      **Na zewnątrz:** {{ state_attr(c, 'outside_temperature') }} °C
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

Pokazuje termostat; plan (zapotrzebowanie, minuty bloku, następny blok), czy kocioł moduluje
albo integracja tylko się uczy; nastawę bloku i wysłane zasilanie; czego budżet się nauczył;
temperaturę zewnętrzną i jej źródło (`sensor`, a przy awarii `held` albo `forecast`); dokładność
planu, straty ciepła, otwarte pętle i stan płomienia; trzy czujniki problemów; oraz ostatnią dobę
temperatury w pokoju na tle zapotrzebowania.

## Blueprinty

Z integracją przychodzą dwa blueprinty automatyzacji. Zaimportuj je w Ustawienia →
Automatyzacje i sceny → Blueprinty → *Importuj blueprint* z tych adresów:

- **Alert o problemie**:
  `https://github.com/alnamics/smart-heat-budget-controller/blob/main/blueprints/automation/smart_heat_budget/problem_alert.yaml`
  wysyła wiadomość, gdy *Sterowanie ogrzewaniem*, *Stan kotła* albo *Stan płomienia* jest
  włączony przez wybrany czas (domyślnie 5 minut), z listą problemów.
- **Poranne podsumowanie**:
  `https://github.com/alnamics/smart-heat-budget-controller/blob/main/blueprints/automation/smart_heat_budget/daily_summary.yaml`
  o wybranej godzinie wysyła wczorajszy gaz, ciepło, starty palnika, temperatury w pokoju i na
  zewnątrz, o ile pokój odbiegał od celu przy zaplanowanym i oddanym cieple oraz problemy dnia.

W obu pole *Send with* to dowolna akcja, np. `notify.mobile_app_<telefon>` z
`message: "{{ message }}"`. Wiadomości są po angielsku.
