# Smart Heat Budget Controller

🇬🇧 [English version](README.md)

> [!WARNING]
> Wczesna wersja. Zacznij w trybie tylko nauki i zostaw sterowanie obecnemu termostatowi, aż
> plan w atrybutach termostatu będzie wyglądał dobrze.

Integracja Home Assistanta dla **ogrzewania podłogowego z kotłem gazowym, którego najmniejsza
moc jest większa od tego, czego potrzebuje dom**. Zamiast krzywej grzewczej i PID prowadzi
budżet ciepła: uczy się, ile ciepła dom traci, i oddaje je długimi blokami na minimalnej mocy
kotła, więc kocioł startuje mniej więcej raz na godzinę zamiast taktować.

Powstała dla kotła dwufunkcyjnego lub jednofunkcyjnego 20–35 kW w mieszkaniu lub dobrze
ocieplonym domu potrzebującym 1–3 kW, z podłogówką w wylewce i limitem zasilania 45 °C,
na kotle De Dietrich Lumea (platforma Baxi Nuvola Duo-tec) przez OpenTherm Gateway.

## Funkcje

- **Budżet ciepła**: uczy się strat ciepła (H), pojemności cieplnej (C), zysków od słońca
  i wpływu wiatru; obce ciepło z prądu domu (bez odbiorników poza domem, np. ładowarki auta) albo
  z powierzchni; planuje z prognozą pogody; koryguje po temperaturze w pokoju.
- **Bloki na minimalnej mocy**, jeden na okres, na nastawie bloku skalibrowanej raz i potem
  dopasowywanej do paleń; **modulacja**
  przy maksymalnej temperaturze zasilania, ograniczona do potrzeby, w największe mrozy.
- **Wartości początkowe** z poprzedniego sterownika albo nauka od zera; tryb **tylko nauki**,
  który czyta kocioł i nic nie wysyła.
- **Harmonogram komfortu** z obniżeniem i nauczonym dogrzewaniem; **presety**; naśladowanie
  celu **termostatu**.
- **Zabezpieczenia**: pętle pokojowe i czas otwarcia siłowników, **strażnik przepływu**, który
  uczy się, przy których otwartych pętlach zapłon się utrzyma, **wstrzymanie zapłonu** po ciepłej
  wodzie, **ogrzewanie włączone między blokami** dla kotłów przełączających zawór, ochrona przed
  zamarzaniem, wyłączenie w ciepłe dni, okna (czujniki albo wykrywanie po temperaturze),
  obecność i odległość powrotu, oddanie kotła termostatowi przy braku danych.
- **Ciepła woda**: temperatury komfort i eko według harmonogramu, cotygodniowy przegrzew na
  legionellę.
- **Monitoring i naprawy**: ciśnienie wody i jego trend, usterki kotła, zgaśnięcia płomienia,
  brudny wymiennik, przegrzanie wylewki, za mały przepływ, wychładzanie zasobnika przez
  ogrzewanie, zużycie gazu względem pogody, termin przeglądu, ryzyko pleśni; porady
  o wietrzeniu, regulacja pętli i pomiar pętli; gaz, ciepło, sprawność i bilanse dzienne; raport
  dla serwisu.
- **Połączenia**: OpenTherm Gateway (port szeregowy, sieć albo MQTT), EMS-ESP, ESPHome
  OpenTherm, przełącznik wł./wył.
- **Odporność i kontrola**: temperatura zewnętrzna trzymana przy awarii, kopia zapasowa nauki,
  dzienny czujnik dokładności planu, korekta mocy palnika z licznika gazu, karta na pulpit
  i blueprinty alertów oraz porannego podsumowania.
- Po polsku i angielsku.

## Dokumentacja

- [Jak to działa](docs/pl/jak-to-dziala.md)
- [Instalacja i konfiguracja](docs/pl/instalacja.md), w tym przejście z SAT
- [Ustawienia](docs/pl/ustawienia.md)
- [Zabezpieczenia](docs/pl/zabezpieczenia.md)
- [Encje](docs/pl/encje.md)
- [Monitoring i naprawy](docs/pl/monitoring.md)
- [Akcje](docs/pl/akcje.md)
- [Pulpit i powiadomienia](docs/pl/pulpit.md)
- [Rozwiązywanie problemów](docs/pl/problemy.md)

## Instalacja

W HACS dodaj `https://github.com/alnamics/smart-heat-budget-controller` jako własne repozytorium
typu Integracja, zainstaluj i uruchom ponownie Home Assistanta. Potem dodaj **Smart Heat Budget
Controller** w Ustawienia → Urządzenia i usługi. Zob. [Instalacja i konfiguracja](docs/pl/instalacja.md).

## Raport z testów

To, co pokazały kocioł, podłoga i budżet ciepła w trakcie prac, opisuje
[raport z testów forka SAT MPX](docs/sat-mpx/pl/README.md).

## Pochodzenie i licencja

Na bazie [Smart Autotune Thermostat](https://github.com/Alexwijn/SAT) Alexa Wijnholdsa
i [SAT v2](https://github.com/bellini666/SAT) Thiago Bellini Ribeiro, przez
[fork MPX](https://github.com/alnamics/sat), w którym budżet ciepła powstał i był testowany.
Licencja GNU GPL v3, tak jak u nich.
