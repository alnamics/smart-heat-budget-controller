# Smart Heat Budget Controller

🇬🇧 [English version](README.md)

> [!WARNING]
> Wczesna wersja. Zacznij w trybie tylko nauki i zostaw sterowanie obecnemu termostatowi, aż
> plan w atrybutach termostatu będzie wyglądał dobrze.

Integracja Home Assistanta dla **ogrzewania podłogowego z kotłem gazowym, którego najmniejsza
moc jest większa od tego, czego potrzebuje dom**. Zamiast krzywej grzewczej i PID prowadzi
budżet ciepła:

- uczy się, ile ciepła dom traci na kelwin (H) i ile magazynuje (C), a obce ciepło od ludzi
  i urządzeń bierze z licznika prądu albo z powierzchni;
- co okres liczy, ile ciepła dom potrzebuje, z prognozy i powolnej korekty temperatury
  w pokoju;
- spala to ciepło jednym długim blokiem na minimalnej mocy kotła, więc kocioł startuje mniej
  więcej raz na godzinę zamiast taktować;
- chroni zapłony: czeka, aż przez pętle popłynie dość wody, a po dogrzaniu zasobnika, aż woda
  ostygnie; uczy się, o ile woda skacze przy zapłonie;
- pilnuje kotła: zaniki płomienia, ukryte dogrzania zasobnika, ciśnienie (bez wpływu pompy),
  brudny wymiennik, temperatura podłogi, zużycie gazu względem pogody, wyregulowanie pętli
  i ryzyko pleśni przy zimnych ścianach.

Dla jakich kotłów: dwufunkcyjny albo jednofunkcyjny 20–35 kW w mieszkaniu albo dobrze
ocieplonym domu, który potrzebuje 1–3 kW, z podłogówką w wylewce i limitem zasilania 45 °C.
Powstał na kotle De Dietrich Lumea (platforma Baxi Nuvola Duo-tec) przez OpenTherm Gateway.

## Instalacja

W HACS dodaj `https://github.com/alnamics/smart-heat-budget-controller` jako własne repozytorium
typu Integracja, zainstaluj i uruchom ponownie Home Assistanta. Potem dodaj **Smart Heat Budget
Controller** w Ustawienia → Urządzenia i usługi.

## Przejście z SAT

Integracja niczego nie bierze z SAT: konfigurujesz ją ręcznie, a dom poznaje od nowa.

1. W SAT uruchom raz akcję `sat.export_learning` (Narzędzia deweloperskie → Akcje), na zapas.
   Zapisuje plik `sat_export_<nazwa>_<data>.json` w folderze konfiguracji, bez adresu bramki.
2. Wyłącz wpis SAT: OpenTherm Gateway przez port lub sieć przyjmuje jedno połączenie.
3. Dodaj integrację. W kroku **Dom** podaj powierzchnię i, jeśli je znasz, początkowe straty
   ciepła (SAT pokazuje je jako `heat_loss_w_per_k`): budżet od razu z nimi steruje i uczy się
   dalej od nich. Zaznacz **Tylko nauka**, jeśli przez pierwsze dni ma sterować termostat
   kotła: integracja wtedy czyta kocioł, ale nic do niego nie wysyła. Porównaj plan
   (`heat_need_kw`, `heat_block_minutes`) z tym, co robi dom, a potem wyłącz tylko naukę
   w Konfiguruj → Ogólne.
4. Powrót: wyłącz ten wpis i włącz z powrotem SAT.

### Awaryjne przywrócenie z eksportu SAT

Tylko gdy sam wskażesz plik i wymusisz, akcja `smart_heat_budget.restore_from_sat_export`
przywraca wybrane części eksportu: budżet ciepła (straty, pojemność, obce ciepło), historię
płomienia, liczniki, diagnostykę kotła, ryzyko pleśni albo nastawę bloku. Termostat się
przeładowuje, a to, czego sam się nauczył w tych częściach, zostaje zastąpione.

```yaml
action: smart_heat_budget.restore_from_sat_export
data:
  config_entry_id: <wpis>
  file: sat_export_salon_20261212_2130.json
  force: true
  parts: [heat_budget]
```

## Ustawienia

Konfiguracja pyta o połączenie z kotłem, temperaturę w środku i na zewnątrz, termostaty
pokojowe otwierające pętle podłogówki i nastawę bloku, którą kalibracja znajduje, prowadząc
kocioł na minimalnej mocy do 40 minut. Reszta jest w Konfiguruj:

- **Ogólne**: tylko nauka, maksymalna temperatura zasilania (gdy kocioł moduluje w największe
  mrozy), nastawa bloku, ochrona przed zamarzaniem, wiek odczytów; zaawansowane: krok
  temperatury, limity czasu kalibracji, maksymalna modulacja.
- **Presety**: temperatury pokojowe presetów.
- **Budżet ciepła**: powierzchnia, początkowe straty i pojemność, prąd domu jako obce ciepło, odbiorniki poza domem
  (ładowarka auta), prognoza pogody i jej horyzont, harmonogram komfortu z obniżeniem,
  wyłączenie w ciepłe dni; zaawansowane: stałe straty i pojemność, okres, najkrótszy blok.
- **Pokoje i okna**: czas otwarcia siłowników, czujniki okien albo wykrywanie po temperaturze,
  czekanie bloku na kolejną pętlę.
- **Kocioł**: ogrzewanie włączone między blokami, margines zapłonu po ciepłej wodzie, blokada
  zapłonu kotła, limit wylewki, zużycie i cena gazu, data przeglądu.
- **Ciepła woda** i **Obecność**: harmonogram zasobnika i przegrzew na legionellę; wyjście
  i powrót.

## Plan

1. Moduły nauki i monitoringu z testami (0.1).
2. Połączenia z kotłem (0.2).
3. Termostat i jego encje (0.3).
4. Ekrany konfiguracji i ustawień, HACS (0.4).
5. **Nauka od nowa**; wymuszone przywrócenie z eksportu SAT na wypadek awarii (0.5).

## Raport z testów

To, co pokazały kocioł, podłoga i budżet ciepła w trakcie prac, opisuje
[raport z testów forka SAT MPX](docs/sat-mpx/pl/README.md).

## Pochodzenie i licencja

Na bazie [Smart Autotune Thermostat](https://github.com/Alexwijn/SAT) Alexa Wijnholdsa
i [SAT v2](https://github.com/bellini666/SAT) Thiago Bellini Ribeiro, przez
[fork MPX](https://github.com/alnamics/sat), w którym budżet ciepła powstał i był testowany.
Licencja GNU GPL v3, tak jak u nich.
