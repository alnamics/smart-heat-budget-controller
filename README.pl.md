# Smart Heat Budget Controller

🇬🇧 [English version](README.md)

> [!WARNING]
> Prace w toku. Termostat, połączenia z kotłem i monitoring są gotowe; ekrany konfiguracji
> dojdą w 0.4, więc integracji nie da się jeszcze dodać z interfejsu. Sterowanie zostaw
> obecnemu termostatowi.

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

## Plan

1. Moduły nauki i monitoringu z testami (0.1).
2. **Połączenia z kotłem** (0.2): OpenTherm Gateway przez port/sieć i MQTT, ESPHome,
   EMS-ESP, przełącznik wł./wył.; śledzenie płomienia i stan kotła; kalibracja minimalnej
   nastawy; producenci; tryb tylko nauki, w którym nic nie jest wysyłane do kotła.
3. **Termostat** (0.3): jedna ścieżka sterowania przez budżet ciepła, z przejściem na
   modulację w największe mrozy, i jego encje; przy pierwszym starcie przejmuje to, czego SAT
   nauczył się dla tego samego kotła, a pliki SAT zostawia bez zmian na wypadek powrotu.
4. Ustawienia, pętle pokojowe, harmonogramy, obecność, okna, ciepła woda, komunikaty
   w Naprawach; dokumentacja.

## Raport z testów

To, co pokazały kocioł, podłoga i budżet ciepła w trakcie prac, opisuje
[raport z testów forka SAT MPX](docs/sat-mpx/pl/README.md).

## Pochodzenie i licencja

Na bazie [Smart Autotune Thermostat](https://github.com/Alexwijn/SAT) Alexa Wijnholdsa
i [SAT v2](https://github.com/bellini666/SAT) Thiago Bellini Ribeiro, przez
[fork MPX](https://github.com/alnamics/sat), w którym budżet ciepła powstał i był testowany.
Licencja GNU GPL v3, tak jak u nich.
