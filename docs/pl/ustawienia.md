# Ustawienia

Wszystkie ustawienia są w Ustawienia → Urządzenia i usługi → Smart Heat Budget Controller →
*Konfiguruj*. Zapis przeładowuje integrację. Niektóre pojawiają się tylko dla kotłów przyjmujących
temperaturę zasilania (wszystko oprócz przełącznika) albo podających i przyjmujących modulację
(OpenTherm Gateway).

## Ogólne

| Ustawienie | Domyślnie | Co robi |
|---|---|---|
| Tylko nauka | wył. | Czyta kocioł i się uczy, nic do niego nie wysyła. Zob. [Instalacja](instalacja.md#tylko-nauka). |
| Maksymalna temperatura zasilania | 45 °C | Używana, gdy kocioł moduluje w największe mrozy. Dla wylewki najwyżej 45–50 °C. Nie wyżej niż limit ustawiony w samym kotle: nie każdy kocioł go zgłasza, a wtedy zwykłe wyłączenia na tym limicie wyglądają jak zgaśnięcia płomienia. |
| Nastawa bloku | z konfiguracji | Temperatura zasilania, którą kocioł utrzymuje na minimalnej mocy; na niej palą się bloki. |
| Dopasowuj nastawę bloku | wł. | Podnosi ją o 1 K po dwóch przerwanych blokach w ciągu doby i obniża o 0,5 K na dobę, gdy długie palenia bloków ustalają się 3 K lub więcej poniżej niej. Zob. [Jak to działa](jak-to-dziala.md#nastawa-bloku). |
| Tryb po starcie bez zapisanego stanu | grzanie | Grzanie albo wyłączony, gdy nic nie zostało przywrócone. |
| Ochrona przed zamarzaniem po wyłączeniu | 6 °C | Po wyłączeniu pokój o tej temperaturze jest grzany wodą 30 °C, aż ogrzeje się o 1 K. 0 wyłącza. |
| Maksymalny wiek odczytu temperatury | 6 h | Starszy odczyt oznacza zawieszony czujnik. |
| *Zaawansowane*: krok temperatury docelowej | 0,5 °C | Krok celu w termostacie. |
| *Zaawansowane*: Kalibracja: czekanie na płomień | 10 min | Jak długo kalibracja czeka na zapłon. |
| *Zaawansowane*: Kalibracja: czekanie na stałe zasilanie | 40 min | Jak długo czeka, aż zasilanie się ustali (co najmniej 5 minut). |
| *Zaawansowane*: maksymalna modulacja | 100 % | Ogranicza moc kotła podczas modulacji (OpenTherm). |

## Presety

| Ustawienie | Domyślnie |
|---|---|
| Komfort | 22 °C |
| Dom | 21 °C |
| Sen | 19 °C |
| Poza domem | 16 °C |
| Aktywność (także przy otwartym oknie) | 10 °C |
| Przekazuj temperaturę docelową do termostatu kotła | wył. |

Wybranie temperatury równej presetowi wybiera ten preset. *Przekazywanie celu* utrzymuje
termostat pokojowy podłączony do kotła na tym samym celu, jako zapas, gdyby Home Assistant
przestał działać.

## Budżet ciepła

| Ustawienie | Domyślnie | Co robi |
|---|---|---|
| Ogrzewana powierzchnia | 0 m² | Obce ciepło 6 W/m², dopóki nie jest znany prąd. 0 je pomija. |
| Początkowe straty ciepła | 0 W/K | Od czego zaczyna się nauka; budżet od razu z nimi steruje. 0 zaczyna od 120 W/K. Liczą się, dopóki niczego się nie nauczył. |
| Początkowa pojemność cieplna | 0 kWh/K | Od czego zaczyna się pojemność. 0 wylicza ją ze strat (80 godzin). |
| Prąd całego domu | brak | Czujnik mocy całego domu (W lub kW). Jego średnia tygodniowa to obce ciepło. |
| Prąd zużywany poza domem | brak | Czujniki mocy odbiorników poza ogrzewanymi pomieszczeniami (ładowarka auta, pompa w ogrodzie), odejmowane. |
| Moc poza domem powyżej | 0 kW | Odczyty prądu domu powyżej tej wartości to odbiornik poza domem bez własnego czujnika i są pomijane. 0 bierze wszystkie. |
| Prognoza pogody | brak | Prognoza godzinowa: jej trend w horyzoncie i zachmurzenie dla słońca. |
| Horyzont prognozy | 3 h | Jak daleko do przodu liczy się prognoza. Wylewka chce 6–8. |
| Harmonogram komfortu | brak | Encja `schedule` włączona, gdy w domu ma być temperatura docelowa. |
| Obniżenie poza harmonogramem | 0 K | O ile chłodniej poza harmonogramem. |
| Wyłączenie przy ciepłej pogodzie | 0 °C | Ogrzewanie wyłączone, gdy średnia dobowa na zewnątrz osiągnie tę wartość, włączone 2 K niżej. Ciepła woda działa. 0 nigdy. |
| *Zaawansowane*: stałe straty ciepła | 0 W/K | Ustala H na stałe: nic nie jest uczone. 0 oznacza naukę (zalecane). |
| *Zaawansowane*: stała pojemność cieplna | 0 kWh/K | Ustala C. 0 oznacza naukę (zalecane). |
| *Zaawansowane*: okres | 60 min | Jeden blok na okres: 30, 60, 90 albo 120 minut. Dłuższy to rzadsze, dłuższe palenia. |
| *Zaawansowane*: minimalne palenie | 10 min | Najkrótszy blok wart zapłonu; mniej ciepła czeka na następny okres. |

## Pokoje i okna

| Ustawienie | Domyślnie | Co robi |
|---|---|---|
| Czas otwarcia siłowników | 0 | Jak długo otwierają się siłowniki termostatów pokojowych; kocioł czeka tyle na pętlę, która właśnie się otwiera. |
| Próg otwarcia zaworu termostatu pokojowego | 0 K | Dla termostatów, które nie podają, czy grzeją: pokój chce ciepła, gdy jest co najmniej tyle poniżej swojego celu. |
| Czujniki okien i drzwi | brak | Gdy któryś jest otwarty przez minimalny czas, grzanie się wstrzymuje (preset Aktywność) do zamknięcia. |
| Minimalny czas otwarcia okna | 15 s | |
| Wykrywaj otwarte okna po temperaturze | wył. | Bez czujników otwarcia: spadek o 0,8 K w 10 minut albo 0,3 K w 30 minut wstrzymuje grzanie, aż pokój przestanie stygnąć (najwyżej 2 godziny). Wymaga dokładności 0,1 °C. |
| Czekanie na otwartą pętlę | 45 min | Gdy zapłony przy niewielu otwartych pętlach gasną, blok czeka najwyżej tyle na kolejną pętlę albo chłodniejszą wodę. 0 nie czeka. |

## Kocioł

| Ustawienie | Domyślnie | Co robi |
|---|---|---|
| Nie wyłączaj ogrzewania między blokami | wył. | Dla kotłów dwufunkcyjnych, które po wyłączeniu ogrzewania przełączają zawór na zasobnik (Baxi, De Dietrich Lumea). Zob. [Zabezpieczenia](zabezpieczenia.md). |
| Margines zapłonu po ciepłej wodzie | 10 K | Po dogrzaniu zasobnika ogrzewanie zapala, gdy zasilanie spadnie o tyle poniżej nastawy bloku (1–3 minuty). 0 od razu. |
| Blokada ponownego zapłonu w kotle | 0 | Własna przerwa kotła przed ponownym zapłonem. 0 uczy się jej z paleń (10 minut, dopóki nieznana). |
| Maksymalne zasilanie dla wylewki | 55 °C | Zasilanie powyżej przez 3 minuty zgłasza problem w Naprawach. 0 wyłącza. |
| Kocioł kondensacyjny | wł. | Do szacowania sprawności bez czujnika spalin. |
| Zużycie gazu na minimalnej mocy | 0 m³/h | Do szacowania gazu i mocy, gdy kocioł jej nie podaje. |
| Zużycie gazu na maksymalnej mocy | 0 m³/h | |
| Ciepło z metra sześciennego gazu | 10,2 kWh/m³ | Około 24 dla propanu. |
| Licznik gazu | brak | Prawdziwy licznik gazu (narastający, m³). Z ostatniego tygodnia jego zużycie wobec szacowanego koryguje moc palnika, z którą budżet planuje i się uczy (0,7–1,3, po 3 dniach). Bez niego odczyty wpisujesz ręcznie w pole *Odczyt licznika gazu*. |
| Cena gazu za metr sześcienny | 0 | Z dystrybucją, w Twojej walucie. 0 wyłącza czujnik kosztu. |
| Ostatni przegląd kotła | brak | W Naprawach pojawi się przypomnienie o kolejnym. |
| Odstęp między przeglądami (miesiące) | 12 | |

## Ciepła woda

Dla kotłów, w których można ustawić temperaturę ciepłej wody.

| Ustawienie | Domyślnie | Co robi |
|---|---|---|
| Temperatura ciepłej wody | 0 °C | 0 zostawia ciepłą wodę kotłowi. |
| Temperatura eko | 0 °C | Poza godzinami harmonogramu; 0 utrzymuje temperaturę ciepłej wody przez cały dzień. |
| Harmonogram ciepłej wody | brak | Encja `schedule` włączona w godzinach, w których używa się ciepłej wody. |
| Licznik wody | brak | Licznik całkowity: kontrole zasobnika pomijają wtedy starty przy odkręconym kranie. |
| Dzień przegrzewu (legionella) | wył. | Raz w tygodniu zasobnik jest utrzymywany przez godzinę w 60 °C (rezygnacja po 4 godzinach). |
| Godzina przegrzewu | 03:00 | |

## Obecność

| Ustawienie | Domyślnie | Co robi |
|---|---|---|
| Obecność | brak | Osoby, urządzenia śledzące, strefy, grupy, czujniki binarne. Po 30 minutach nieobecności wszystkich preset Poza domem, po powrocie poprzedni. |
| Odległość od domu | brak | Czujnik odległości z integracji Proximity, żeby wolna podłoga zaczęła grzać wcześniej. |
| Odległość powrotu | 0 km | Jak blisko ktoś musi być, żeby grzanie wróciło; 0 czeka, aż będzie w domu. |
| Wilgotność na zewnątrz | brak | Do czujnika *Warto wietrzyć*; bez niej bierze ją encja pogody. |
