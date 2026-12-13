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

## Eksport nauki

`smart_heat_budget.export_learning`, cel: termostat.

Zapisuje to, czego integracja się nauczyła (budżet ciepła, historię płomienia, liczniki,
diagnostykę kotła, ryzyko pleśni), i ustawienia z nastawą bloku do pliku
`smart_heat_budget_export_<nazwa>_<data>.json` w folderze konfiguracji. Adres bramki jest
pomijany. Powiadomienie podaje nazwę pliku. Zachowaj go jako kopię przed reinstalacją,
przeniesieniem na inny serwer albo aktualizacją.

```yaml
action: smart_heat_budget.export_learning
target:
  entity_id: climate.heating
```

## Przywrócenie nauki

`smart_heat_budget.restore_learning`: na wypadek awarii albo przeprowadzki.

Przywraca wybrane części eksportu: własnego (`export_learning`) albo z SAT
(`sat.export_learning`). Bez `force: true` nic się nie dzieje; przyjmowana jest tylko nazwa
pliku w folderze konfiguracji. Wpis jest wyładowywany, części zapisywane, a potem wpis jest
uruchamiany ponownie, więc jego własny stan nie nadpisze przywróconego. To, czego integracja sama
się nauczyła w tych częściach, zostaje zastąpione. `restore_from_sat_export` to ta sama akcja pod
wcześniejszą nazwą.

| Pole | Znaczenie |
|---|---|
| `config_entry_id` | Wpis, do którego przywrócić (wybór w interfejsie). |
| `file` | Nazwa pliku eksportu. |
| `force` | Musi być `true`. |
| `parts` | Dowolne z `heat_budget` (straty, pojemność, obce ciepło, słońce, wiatr, całka), `flame` (historia paleń, blokada zapłonu), `boiler_stats` (liczniki), `boiler_diagnostics`, `mould`, `block_setpoint`; bez wyboru wszystkie. |

```yaml
action: smart_heat_budget.restore_learning
data:
  config_entry_id: 01JXXXXXXXXXXXXXXXXXXXXXXX
  file: smart_heat_budget_export_ogrzewanie_20261213_1300.json
  force: true
  parts: [heat_budget, block_setpoint]
response_variable: restored
```

Odpowiedź podaje przywrócone części i datę eksportu.
