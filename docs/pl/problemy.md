# Rozwiązywanie problemów

**Konfiguracja nie może połączyć się z bramką.** OpenTherm Gateway przez port lub sieć przyjmuje
jedno połączenie: wyłącz SAT, integrację OpenTherm Gateway albo cokolwiek innego, co jest z nią
połączone. Sprawdź adres (`socket://host:25238` albo `/dev/ttyUSB0`).

**Kocioł nie zapala.** Zajrzyj do atrybutów termostatu:
- `learn_only: true`: nic nie jest wysyłane; wyłącz w Konfiguruj → Ogólne.
- `valves_open: false`: żaden termostat pokojowy nie prosi o ciepło.
- `heat_block_minutes: 0` z `heat_budget_room_too_warm` albo `heat_budget_coasting`: w pokoju
  jest dość ciepło.
- rosnące `flow_guard_waits`: bloki czekają na kolejną pętlę albo chłodniejszą wodę (każdy
  najwyżej 45 minut).
- `warm_weather_shutdown: true`: średnia dobowa na zewnątrz jest powyżej progu.
- Czujnik binarny *Sterowanie ogrzewaniem* i jego atrybut `problems`: bramka offline, brak
  danych.

**Pierwsze dni są za ciepłe albo za zimne.** Od zera budżet startuje ze 120 W/K i potrzebuje
około doby, żeby poznać dom; korekta po temperaturze w pokoju działa od pierwszej godziny. Podaj
*początkowe straty* i *pojemność*, jeśli je znasz. Obserwuj, jak ustala się czujnik *Straty
ciepła domu*.

**Kocioł przerywa bloki.** Nastawa bloku jest za blisko zasilania, które kocioł osiąga na
minimalnej mocy. Z włączonym *Dopasowuj nastawę bloku* podnosi się sama po dwóch przerwanych
blokach w ciągu doby; inaczej uruchom *Kalibruj nastawę bloku* przy kilku otwartych pętlach albo
podnieś ją o kilka kelwinów. Przy maksymalnej temperaturze zasilania nie ma już zapasu: płynie za
mało wody, więc otwórz więcej pętli albo sprawdź filtr (w logach *too little water flows, open
more loops*).

**Kocioł zapala w przerwach.** Z opcją *Nie wyłączaj ogrzewania między blokami* kocioł, który
zapala na własnej najniższej nastawie, ma ogrzewanie wyłączane w przerwach przez godzinę; jeśli
dzieje się to często, wyłącz tę opcję.

**Ciepła woda stygnie, gdy rusza ogrzewanie.** Zgłoszenie *Ogrzewanie wychładza zasobnik*
wskazuje na zawór przełączający; w kotłach, które przełączają zawór po wyłączeniu ogrzewania,
pomaga *Nie wyłączaj ogrzewania między blokami*.

**Problemy z synchronizacją.** W trybie tylko nauki są wyłączone; jeśli się pojawiają, kocioł nie
idzie za nastawą (tryb bramki, inny podłączony sterownik).

**Kalibracja się nie udaje.** Zostaw otwarte pętle, nie korzystaj w trakcie z ciepłej wody,
a jeśli kończy się limitem czasu, wpisz ręcznie osiągniętą wartość (podaje ją powiadomienie
o niepowodzeniu).

**Powrót do SAT.** Wyłącz ten wpis i włącz SAT; jego pliki nie były ruszane.

**Logi.** Dodaj do `configuration.yaml`:

```yaml
logger:
  logs:
    custom_components.smart_heat_budget: debug
```

Pobranie diagnostyki (menu ⋮ wpisu) zbiera ustawienia (bez adresu bramki), atrybuty termostatu
i ostatnie wiadomości kotła.
