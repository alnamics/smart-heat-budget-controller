# Encje

Identyfikatory encji są angielskie bez względu na język systemu (`climate.<nazwa>`,
`sensor.<nazwa>_heat_need`, …); wyświetlane nazwy są w języku systemu.

## Termostat (`climate`)

Grzanie albo wyłączony, temperatura docelowa i presety (brak, komfort, dom, sen, poza domem,
aktywność). Pokazuje *grzanie*, gdy kocioł grzeje dom, i *bezczynny* w przerwach (także gdy
ogrzewanie jest trzymane między blokami).

Najważniejsze atrybuty:

| Atrybut | Znaczenie |
|---|---|
| `setpoint`, `minimum_setpoint` | Wysłana teraz temperatura zasilania i nastawa bloku. |
| `block_setpoint_auto`, `block_setpoint_plateau`, `block_setpoint_cut_shorts_24h` | Dopasowywanie nastawy bloku. |
| `block`, `modulating` | Blok teraz (wł./wył.) i czy zamiast tego kocioł moduluje. |
| `learn_only` | Czy tylko nauka. |
| `heat_need_kw`, `heat_credit_kwh`, `heat_block_minutes`, `heat_block_active` | Plan. |
| `next_block_start`, `next_block_end` | Kiedy planowany jest następny blok, jeśli potrzeba się nie zmieni. |
| `heat_loss_w_per_k`, `heat_capacity_kwh_per_k`, `solar_gain_kw`, `free_heat_kw`, `free_heat_source` | Czego budżet się nauczył albo czego używa. |
| `wind_heat_loss_percent_per_10kmh`, `wind_correction_active` | Wpływ wiatru. |
| `heat_budget_ready`, `learning_samples`, `learning_paused` | Postęp nauki. |
| `heat_budget_target`, `heat_budget_coasting`, `heat_budget_room_too_warm` | Używany cel (z harmonogramem i dogrzewaniem), swobodne stygnięcie po obniżeniu celu, brak ciepła, gdy za ciepło. |
| `minimum_pause_minutes` | Przerwa między blokami w użyciu. |
| `hot_water_piggybacks` | Bloki przyspieszone przez dogrzanie zasobnika. |
| `valves_open`, `heating_kept_on` | Jakaś pętla jest otwarta; ogrzewanie zostawione włączone w przerwie. |
| `relative_modulation_value` | Wysłany limit modulacji. |
| `flow_guard_sets`, `flow_guard_waits`, `flow_guard_ignition_rise` | Strażnik przepływu. |
| `boiler_flame_timing`, `flame_losses_24h` | Średnia długość palenia, zgaśnięcia płomienia w dobę. |
| `boiler_temperature_derivative`, `boiler_temperature_tracking`, `boiler_temperature_cold` | Śledzenie temperatury zasilania. |
| `outside_temperature`, `outside_temperature_source`, `current_humidity`, `error` | Dane wejściowe; źródło temperatury zewnętrznej to `sensor`, `held` albo `forecast`; `error` to cel minus pokój. |
| `plan_accuracy` | Dzień do tej pory i wczoraj (także na czujniku *Dokładność planu*). |
| `gas_meter_factor`, `gas_meter_days`, `gas_meter_last_day` | Korekta mocy palnika z licznika gazu. |
| `pressure_trend_bar_per_week`, `flue_return_gap`, `cylinder_drop_at_heating_start`, `active_issues` | Diagnostyka kotła. |
| `mould_risk`, `airing` | Ryzyko pleśni i porady o wietrzeniu dla pokoi. |
| `outside_temperature_mean`, `warm_weather_shutdown` | Wyłączenie w ciepłe dni. |
| `occupancy`, `window_open_detected`, `frost_protection_active` | Dodatki. |
| `hot_water_setpoint_sent`, `hot_water_legionella_boost` | Harmonogram ciepłej wody. |
| `loop_measurement`, `loop_measurement_step` | Pomiar pętli. |

## Czujniki

| Czujnik | Kiedy | Znaczenie |
|---|---|---|
| Zapotrzebowanie na ciepło | zawsze | Ciepło liczone teraz przez budżet (kW); kredyt i minuty bloku w atrybutach. |
| Straty ciepła domu | zawsze | Nauczone H (W/K); atrybut `ready`. |
| Dokładność planu | zawsze | Wczorajsze średnie bezwzględne odchylenie pokoju od celu (K); `yesterday` i `today`: ciepło zaplanowane i oddane, ich stosunek, średnie i największe odchylenie, godziny grzania. |
| Odchyłka temperatury | zawsze | Cel minus temperatura w pokoju. |
| Stan płomienia | zawsze | W porządku, bezczynny, zawieszony wł., zawieszony wył., bloki przerywane, taktowanie, za mało danych. |
| Stan kotła | zawsze | Ciepła woda, rozgrzewanie, nagrzewanie, na nastawie lub blisko, stygnięcie, blokada, rozruch pompy, czekanie na płomień, bezczynny, … |
| Zapłony w ostatniej godzinie | zawsze | |
| Producent kotła | zawsze | |
| Starty palnika, Godziny pracy palnika, Ciepło na ogrzewanie, Ciepło na ciepłą wodę, Stopniodni grzania, Starty palnika na c.w.u., Godziny palnika na c.w.u., Włączenia trybu c.w.u., Godziny w trybie c.w.u. | zawsze | Liczniki narastające do statystyk i panelu Energia. |
| Włączenia trybu c.o., Godziny w trybie c.o. | gdy kocioł to podaje | |
| Szacowane zużycie gazu | ustawione zużycie gazu albo OpenTherm | Licznik w m³. |
| Szacowany koszt gazu | z ceną gazu | |
| Moc kotła, Zużycie gazu przez kocioł | OpenTherm (zużycie przy obu ustawieniach zużycia gazu) | Teraz, z modulacji. |
| Szacowana sprawność kotła | zawsze | Z temperatury spalin (albo powrotu). |
| Szacowany przepływ wody | zawsze | l/min z mocy palnika i różnicy zasilanie/powrót w ustalonych paleniach. |
| Wczorajszy bilans | zawsze | Gaz (stan), ciepło, starty, godziny palnika, stopniodni, min/średnia/maks w pokoju, średnia na zewnątrz, zgaśnięcia płomienia, dogrzania zasobnika, problemy. |
| Wychładzanie zasobnika przez ogrzewanie | zawsze | Spadki temperatury zasobnika w ostatniej dobie, które zaczęły się przy starcie lub końcu grzania. |
| Otwarte pętle, Pętle do wyregulowania | z termostatami pokojowymi | Ile pętli jest otwartych; porady do rotametrów dla pokoi. |
| Kod usterki kotła | OpenTherm przez MQTT | |

## Czujniki binarne

| Czujnik binarny | Kiedy | Włączony oznacza |
|---|---|---|
| Sterowanie ogrzewaniem | zawsze | Sterownik powinien sterować kotłem, ale tego nie robi (`problems`: bramka offline, brak danych, brak danych kotła, pętla sterowania stoi). |
| Stan kotła, Stan płomienia | zawsze | Problem z kotłem albo płomieniem. |
| Synchronizacja nastawy, Synchronizacja modulacji, Synchronizacja ogrzewania | sterowanie nastawą / modulacją | Kocioł nie poszedł za nastawą przez minutę (wyłączone w trybie tylko nauki). |
| Warto wietrzyć | prognoza pogody albo wilgotność na zewnątrz | W mieszkaniu jest wilgotno, a powietrze na zewnątrz jest na tyle suche, że wietrzenie pomoże; porady dla pokoi w atrybutach. |
| Okno | czujniki okien | Okno jest otwarte. |
| Usterka kotła | OpenTherm przez MQTT | |

## Przyciski i liczba

| Encja | Znaczenie |
|---|---|
| Kalibruj nastawę bloku | Uruchamia kalibrację (do 40 minut) i zapisuje wartość; nie w trybie tylko nauki. |
| Raport dla serwisu | Powiadomienie z tym, co sterownik widział w kotle, na wizytę serwisu. |
| Skanuj identyfikatory OpenTherm | OTGW przez port lub sieć: pyta kocioł, które dane OpenTherm obsługuje (czujnik `Identyfikatory OpenTherm`). |
| Temperatura ciepłej wody (liczba) | Temperatura zasobnika, gdy kocioł ją przyjmuje. |
| Odczyt licznika gazu (liczba) | Bez encji licznika gazu: wpisujesz stan licznika; zob. [Monitoring](monitoring.md#licznik-gazu). |

## Encje OpenTherm Gateway

Z OTGW przez port lub sieć dochodzą odczyty samej bramki, nazwane ze źródłem (termostat albo
kocioł): flagi stanu, temperatury (zasilanie, powrót, ciepła woda, na zewnątrz, spaliny,
wymiennik), ciśnienie, modulacja, obroty wentylatora, nastawy i limity, starty i godziny palnika
i pomp, wersje OpenTherm i produktów oraz ustawienia bramki. Niepotrzebne wyłączysz
w ustawieniach encji.
