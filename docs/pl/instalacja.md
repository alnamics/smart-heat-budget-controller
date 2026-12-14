# Instalacja i konfiguracja

## Co jest potrzebne

- Kocioł gazowy z OpenTherm (albo EMS dla Boscha, Junkersa, Buderusa) albo włączany
  przekaźnikiem.
- Jedno z połączeń:
  - **OpenTherm Gateway** (OTGW) przez port szeregowy lub sieć (`socket://host:25238` albo
    `/dev/ttyUSB0`);
  - **OpenTherm Gateway przez MQTT** (MQTT z firmware OTGW);
  - **EMS-ESP** przez MQTT;
  - urządzenie **ESPHome** z OpenTherm;
  - **przełącznik**, zawór albo pomocnik logiczny włączający kocioł.
- Czujnik temperatury w pokoju, najlepiej z dokładnością do 0,1 °C, i temperatura zewnętrzna
  (czujnik albo encja pogody).
- Opcjonalnie termostaty pokojowe (Better Thermostat, głowice, termostaty Zigbee) otwierające
  pętle podłogówki, czujnik mocy całego domu, godzinowa prognoza pogody.

## Instalacja

1. W HACS → Integracje → ⋮ → Własne repozytoria dodaj
   `https://github.com/alnamics/smart-heat-budget-controller`, typ *Integracja*.
2. Zainstaluj *Smart Heat Budget Controller* i uruchom ponownie Home Assistanta.
3. Ustawienia → Urządzenia i usługi → Dodaj integrację → *Smart Heat Budget Controller*.

OpenTherm Gateway w sieci (nazwa `otgw`) albo publikujący przez MQTT jest też wykrywany sam
i pojawia się w *Wykrytych*.

## Kroki konfiguracji

1. **Połączenie**: jak dostać się do kotła i nazwa. Dla OTGW przez port lub sieć konfiguracja
   łączy się raz, żeby sprawdzić adres; bramka przyjmuje jedno połączenie, więc najpierw wyłącz
   wszystko, co jest z nią połączone.
2. **Czujniki**: temperatura w środku, do której dąży sterowanie, temperatura na zewnątrz (można
   podać kilka; używany jest pierwszy, który podaje wartość, encje pogody na końcu; jako pierwszy
   wpisz lokalny czujnik, np. czujnik zewnętrzny kotła odczytywany przez bramkę) i opcjonalnie
   *Wilgotność w środku* (do ryzyka pleśni i porad o wietrzeniu).
3. **Dom**:
   - *Ogrzewana powierzchnia*: daje obce ciepło (6 W/m²), dopóki nie jest znany prąd;
   - *Początkowe straty ciepła* i *Początkowa pojemność cieplna*: od czego zaczyna się nauka,
     jeśli je znasz (0 uczy się od zera);
   - *Tylko nauka*: zob. niżej.
4. **Pokoje**:
   - *Termostat do naśladowania*: encja klimatu, której cel staje się celem tutaj (np. pokojowy
     termostat OpenTherm);
   - *Termostaty pokojowe*: termostaty, których zawory otwierają pętle podłogówki. Kocioł zapala
     tylko, gdy któraś jest otwarta, a strażnik przepływu uczy się, które zestawy przepuszczają
     dość wody. Zostaw puste, jeśli pętle są zawsze otwarte.
5. **Nastawa bloku** (nie dla przełącznika), od której zaczynają się bloki:
   - *Maksymalna temperatura zasilania* (zalecane): przy modulacji trzymanej na minimum kocioł nie
     podgrzeje wody ponad poziom, na którym się ustala, więc najwyższa nastawa jest bezpieczna;
     dopasowywanie nastawy bloku sprowadza ją potem w stronę tego poziomu, o pół kelwina na dobę;
   - *Wpisz własną wartość*: z poprzedniego sterownika (wartość ochrony przed przegrzaniem z SAT);
   - *Kalibruj*: prowadzi kocioł na minimalnej mocy do 40 minut i bierze zasilanie, na którym się
     ustali; zostaw otwarte pętle. Nieudana kalibracja podpowiada osiągniętą wartość.
6. **Producent**: wybrany z identyfikatora OpenTherm kotła, jeśli jest znany.

Wszystko można zmienić później: połączenie, czujniki i pokoje przez *Zmień konfigurację*, resztę
w *Konfiguruj* (zob. [Ustawienia](ustawienia.md)).

## Tylko nauka

W trybie *Tylko nauka* integracja czyta kocioł i się uczy, ale nic do niego nie wysyła: steruje
termostat kotła. Pozwala przez kilka dni obserwować plan przed przekazaniem sterowania: porównaj
`heat_need_kw` i `heat_block_minutes` z tym, co robi dom, a czujnik *Straty ciepła domu*
z oczekiwaną wartością. Wyłączysz w Konfiguruj → Ogólne.

W trybie tylko nauki płomień nie jest oceniany względem planu, ogrzewanie nie jest trzymane
między blokami, strażnik przepływu nie uczy się z zapłonów, czujniki synchronizacji są wyłączone,
a ochrona przed zamarzaniem, harmonogram ciepłej wody, kalibracja i pomiar pętli nic nie robią.

## Przejście z SAT

Integracja niczego nie bierze z SAT sama: konfigurujesz ją ręcznie, a dom poznaje od nowa.

1. W SAT (fork MPX, 5.2.0.65 lub nowszy) uruchom raz akcję `sat.export_learning` (Narzędzia
   deweloperskie → Akcje, cel: termostat SAT). Zapisuje plik `sat_export_<nazwa>_<data>.json`
   w folderze konfiguracji, bez adresu bramki: zapas na wypadek, gdyby nowa nauka poszła źle.
2. Zapisz atrybuty SAT `heat_loss_w_per_k` i `heat_capacity_kwh_per_k` oraz jego nastawę bloku
   (wartość ochrony przed przegrzaniem).
3. Wyłącz wpis SAT: OTGW przez port lub sieć przyjmuje jedno połączenie.
4. Dodaj tę integrację; zapisane wartości podaj jako początkowe straty, początkową pojemność
   i nastawę bloku.
5. W Konfiguruj ustaw to, co miał SAT: czujniki prądu, odbiorniki poza domem, ogrzewanie
   włączone między blokami, maksymalną temperaturę zasilania, presety, ciepłą wodę, obecność.

Powrót: wyłącz ten wpis i włącz z powrotem SAT; jego pliki nigdy nie były zmieniane.

Gdyby nowa nauka poszła źle, wybrane części eksportu przywraca akcja
[`restore_learning`](akcje.md#przywrócenie-nauki).

## Usuwanie

Usunięcie wpisu oddaje kocioł jego termostatowi i usuwa zapisane dane: budżet ciepła, historię
płomienia, liczniki, diagnostykę, ryzyko pleśni i pomiar pętli.
