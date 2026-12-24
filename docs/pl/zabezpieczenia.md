# Zabezpieczenia

## Pętle pokojowe i przepływ wody

- **Bez otwartej pętli nie ma zapłonu.** Z termostatami pokojowymi kocioł zapala tylko wtedy,
  gdy co najmniej jeden prosi o ciepło (jego `hvac_action` to grzanie albo, bez tego atrybutu,
  pokój jest poniżej celu o przesunięcie zaworu). Gdy wszystkie są zamknięte, budżet nie zbiera
  długu ciepła.
- **Czas otwarcia siłowników.** Siłowniki termiczne otwierają się minutami; kocioł czeka tyle
  po rozpoczęciu otwierania pętli (wystarczy jedna pętla otwarta dość długo).
- **Strażnik przepływu.** Gdy otwartych jest niewiele pętli, wody może płynąć za mało: palnik
  w minutę nagrzewa małą objętość i gaśnie. Strażnik uczy się, które zestawy otwartych pętli
  kończą się wyłączeniem (wyłączenie w ciągu 60 sekund; palenie, które trwało 3 minuty, się
  udało) i o ile woda rośnie przy zapłonie. Przy takim zestawie blok czeka, łącznie najwyżej
  *czekanie na otwartą pętlę* (45 minut), na otwarcie kolejnej pętli albo na wystygnięcie wody
  na tyle, by skok zmieścił się pod nastawą. Gdy woda zostaje za ciepła, czeka dalej z jedną
  próbą na 6 godzin; ciepło zostaje należne. Krótkie palenie, w którym kocioł stracił płomień
  przy chłodnej wodzie (zob. [Monitoring](monitoring.md)), niczego strażnika nie uczy. Atrybuty: `flow_guard_sets`, `flow_guard_waits`,
  `flow_guard_ignition_rise`.

## Ciepła woda

- **Wstrzymanie zapłonu.** Zaraz po dogrzaniu zasobnika wymiennik jest jeszcze gorący:
  zapalony od razu do ogrzewania, w kilka sekund podnosi zasilanie o jakieś 10 K i kocioł gaśnie.
  Nastawa bloku jest trzymana nisko co najmniej minutę i aż zasilanie spadnie o *margines
  zapłonu* poniżej nastawy bloku, najwyżej trzy minuty, a pompa przenosi ciepło do podłogi.
  Palenie, które trwa już 15 sekund, nie jest przerywane.
- **Ukryte dogrzania.** Niektóre kotły (m.in. Lumea) dogrzewają zasobnik bez sygnalizacji;
  palenie jest rozpoznawane jako ciepła woda po temperaturach.
- **Podczepienie bloku.** Dogrzanie pod koniec okresu przyspiesza blok tego okresu, póki kocioł
  jest ciepły.

## Ogrzewanie włączone między blokami

Niektóre kotły dwufunkcyjne przełączają zawór na zasobnik, gdy tylko ogrzewanie zostanie
wyłączone, więc wybieg pompy wyciąga ciepło z zasobnika do podłogi. Z opcją *Nie wyłączaj
ogrzewania między blokami* ogrzewanie zostaje włączone na nastawie wyłączającej, którą te kotły
podnoszą do własnej najniższej nastawy (25 °C w płytach Baxi), a przy tym:

- palenie bloku może zgasnąć samo (do 10 minut);
- gdy woda ostygnie do 1 K nad najniższą nastawą kotła, ogrzewanie jest wyłączane do
  następnego bloku, żeby kocioł się nie zapalił;
- kocioł, który mimo to zapala w przerwie (oceniane po minucie, żeby nie pomylić tego
  z niesygnalizowanym dogrzaniem), ma ogrzewanie wyłączane między blokami przez następną
  godzinę.

Termostat pokazuje wtedy *bezczynny* z `heating_kept_on: true`.

## Podłoga

- **Maksymalna temperatura zasilania** (domyślnie 45 °C) ogranicza każdą nastawę, także podczas
  modulacji.
- **Maksymalne zasilanie dla wylewki**: zasilanie powyżej przez 3 minuty zgłasza problem
  w Naprawach.

## Dom

- **Ochrona przed zamarzaniem** po wyłączeniu: pokój o temperaturze progu (6 °C) lub niższej
  jest grzany wodą 30 °C, aż ogrzeje się o 1 K, potem kocioł wraca do swojego termostatu.
- **Wyłączenie w ciepłe dni**: gdy średnia dobowa temperatura zewnętrzna (z prognozą na 12
  godzin) osiągnie próg, ogrzewanie jest wyłączone; wraca 2 K niżej.
- **Okna**: czujniki otwarcia albo wykrywanie po spadku temperatury wstrzymują grzanie (preset
  Aktywność) i przywracają cel po zamknięciu.
- **Awaria temperatury zewnętrznej** (czujnik nie działa, brak internetu dla encji pogody):
  ostatni odczyt jest trzymany, przesuwany o zmianę z prognozy godzinowej, do 6 godzin
  (`outside_temperature_source`: `held` albo `forecast`). Jako pierwszy wpisz lokalny czujnik.
- **Brak danych**: bez temperatury w pokoju, celu albo temperatury zewnętrznej ostatnia nastawa
  jest trzymana 10 minut, potem kocioł wraca do swojego termostatu.

## Oddanie kotła termostatowi

Bramka zwalnia nadpisanie, więc steruje termostat kotła, gdy:

- termostat zostanie wyłączony;
- integracja zostanie wyładowana, przeładowana albo usunięta, lub Home Assistant się zatrzyma;
- dane są niedostępne przez 10 minut.

Wyłączenie i wyładowanie najpierw przerywają trwającą kalibrację; pętla sterowania zawsze kończy
swój krok przed zwolnieniem kotła.
