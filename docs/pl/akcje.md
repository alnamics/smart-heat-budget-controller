# Akcje

Uruchamiasz je w Narzędzia deweloperskie → Akcje albo z automatyzacji i skryptów.

## Pomiar pętli

`smart_heat_budget.measure_loops`, cel: termostat.

Mierzy przepływ wody w każdej pętli. Wszystkie termostaty pokojowe są wyłączane, a palnik pracuje
na minimalnej mocy, żeby zmierzyć przepływ bazowy pętli bez siłownika; potem każdy pokój jest
otwierany osobno (cel 30 °C), a przepływ jego pętli to przyrost ponad bazę. Każdy krok czeka czas
otwarcia siłowników (6 minut, jeśli nie jest ustawiony) plus 5 minut i zbiera 10 ustalonych
próbek: około 15 minut na pokój. Termostaty wracają do poprzednich ustawień (także po restarcie
w trakcie), a wynik przychodzi jako powiadomienie i w atrybucie `loop_measurement`.

Wymaga termostatów pokojowych, kotła przyjmującego nastawę i termostatu w trybie grzania, nie
w trybie tylko nauki. W trakcie nie korzystaj z ciepłej wody.

```yaml
action: smart_heat_budget.measure_loops
target:
  entity_id: climate.heating
```

## Przywrócenie z eksportu SAT

`smart_heat_budget.restore_from_sat_export`: tylko awaryjnie.

Przywraca wybrane części tego, czego nauczył się SAT, z pliku zapisanego w folderze konfiguracji
przez jego akcję `sat.export_learning`. Bez `force: true` nic się nie dzieje; przyjmowana jest
tylko nazwa pliku w folderze konfiguracji. Wpis jest wyładowywany, części zapisywane, a potem wpis
jest uruchamiany ponownie, więc jego własny stan nie nadpisze przywróconego. To, czego integracja
sama się nauczyła w tych częściach, zostaje zastąpione.

| Pole | Znaczenie |
|---|---|
| `config_entry_id` | Wpis, do którego przywrócić (wybór w interfejsie). |
| `file` | Nazwa pliku eksportu, np. `sat_export_salon_20261212_2130.json`. |
| `force` | Musi być `true`. |
| `parts` | Dowolne z `heat_budget` (straty, pojemność, obce ciepło, słońce, wiatr, całka), `flame` (historia paleń, blokada zapłonu), `boiler_stats` (liczniki), `boiler_diagnostics`, `mould`, `block_setpoint`; bez wyboru wszystkie. |

```yaml
action: smart_heat_budget.restore_from_sat_export
data:
  config_entry_id: 01JXXXXXXXXXXXXXXXXXXXXXXX
  file: sat_export_salon_20261212_2130.json
  force: true
  parts: [heat_budget]
response_variable: restored
```

Odpowiedź podaje przywrócone części i datę eksportu.
