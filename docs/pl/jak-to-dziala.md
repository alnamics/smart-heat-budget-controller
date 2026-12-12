# Jak to działa

## Jaki problem rozwiązuje

Nowoczesny kocioł gazowy 20–35 kW nie zejdzie z palnikiem poniżej około 4–6 kW. Dobrze ocieplone
mieszkanie z podłogówką w wylewce potrzebuje często tylko 1–3 kW. Termostat, który zadaje
temperaturę zasilania (krzywa grzewcza z PID, jak w SAT), sprawia wtedy, że kocioł zapala, w kilka
minut osiąga nastawę, gaśnie, czeka i zapala znowu: taktowanie, mnóstwo zapłonów, gorsza
sprawność i zużycie.

Wylewka magazynuje ciepło przez wiele godzin, więc nie ma znaczenia, *kiedy* w ciągu godziny
ciepło dotrze, tylko *ile* go będzie. Sterownik liczy więc, ile ciepła potrzebuje dom, i oddaje je
jednym długim paleniem na minimalnej mocy kotła, mniej więcej raz na godzinę.

## Budżet ciepła

W każdym kroku sterowania (co 30 sekund i przy każdej zmianie) budżet liczy, ile ciepła dom
potrzebuje teraz, w kW:

```
potrzeba = H × (cel + przesunięcie − na zewnątrz) × czynnik wiatru − S × słońce − obce ciepło
           + H × (8 × odchyłka w pokoju + całka)
```

- **H**, straty ciepła (kW na kelwin różnicy między wnętrzem a otoczeniem), uczone.
- **przesunięcie**: o ile pokoje są średnio cieplejsze lub chłodniejsze od czujnika w pokoju
  (z termostatów pokojowych, w granicach ±3 K).
- **na zewnątrz**: zmierzona temperatura zewnętrzna plus trend prognozy godzinowej na najbliższe
  godziny (*horyzont prognozy*, domyślnie 3 godziny, najwyżej ±5 K).
- **czynnik wiatru**: dodatkowe straty przy wietrze mocniejszym niż zwykle, uczone, najwyżej
  3 % na 10 km/h i używane dopiero, gdy wiatr zmieniał się na tyle, by to było widać.
- **S × słońce**: zyski od słońca, uczone z godzin słonecznych; słońce wynika z wysokości słońca
  w Twojej lokalizacji i prognozowanego zachmurzenia.
- **obce ciepło**: ludzie, gotowanie, urządzenia. Prawie cały prąd zużyty w środku zamienia się
  w ciepło, więc to tygodniowa średnia prądu domu (bez odbiorników poza ogrzewanymi
  pomieszczeniami, np. ładowarki auta); dopóki nie ma doby pomiarów, 6 W na m² ogrzewanej
  powierzchni.
- **odchyłka w pokoju** (cel − pokój) sprowadza pokój z powrotem w ciągu godzin; **całka**
  przejmuje to, w czym model się myli. Działa tylko do 1,5 K od celu i nie podczas dogrzewania po
  podniesieniu celu, więc zmiana celu jej nie nakręca; ograniczona do ±8 K.

Pokój o 0,5 K lub więcej powyżej celu nie dostaje ciepła wcale. Po obniżeniu celu dom stygnie
swobodnie do nowego celu; grzanie wraca 0,2 K nad nim, na tyle wcześnie, by wylewka utrzymała
tam pokój.

## Bloki na minimalnej mocy

Potrzeba sumuje się w **kredyt** należnego ciepła. Na początku każdego **okresu** (domyślnie
60 minut) budżet planuje jeden blok:

```
długość bloku = (kredyt + potrzeba × okres) ÷ minimalna moc
```

- Blok krótszy niż **minimalne palenie** (10 minut) nie jest wart zapłonu: ciepło przechodzi na
  następny okres.
- Przerwa krótsza niż własna blokada ponownego zapłonu kotła też nie jest go warta: blok pali
  cały okres.
- Między blokami kocioł czeka co najmniej swoją blokadę (ustawioną albo nauczoną z tego, ile
  kocioł sam czeka przed ponownym zapłonem; 10 minut, dopóki nieznana).
- Blok pali się na **nastawie bloku**: temperaturze zasilania, którą kocioł utrzymuje na
  minimalnej mocy, znalezionej przez kalibrację. Modulacja jest trzymana na minimum.
- Między blokami idzie nastawa wyłączająca (10 °C) i ogrzewanie jest wyłączone (albo, w kotłach,
  które tego potrzebują, zostaje włączone, aż woda zbliży się do najniższej nastawy kotła; zob.
  [Zabezpieczenia](zabezpieczenia.md)).
- Dogrzanie zasobnika w ostatniej jednej trzeciej okresu od razu uruchamia blok tego okresu,
  póki kocioł jest ciepły.
- Dwa wyłączenia przez kocioł w jednym bloku go kończą (woda nie przyjmie ciepła); cztery
  zgaśnięcia płomienia też, na długo zanim kocioł się zablokuje. Ciepło zostaje należne
  następnemu blokowi.

Plan widać na termostacie: `heat_need_kw`, `heat_credit_kwh`, `heat_block_minutes`,
`heat_block_active`, `next_block_start`, `next_block_end`.

## Nastawa bloku

Na minimalnej mocy zasilanie rośnie do poziomu kilka kelwinów ponad powrotem (wyżej, gdy płynie
mniej wody) i tam się ustala. Nastawa bloku musi leżeć tuż nad nim: niższa, a kocioł dojdzie do
nastawy i przerwie blok; dużo wyższa, a kocioł, który nie w każdej chwili trzyma się limitu
modulacji (np. przy zapłonie), podkręci moc.

Konfiguracja zaczyna od maksymalnej temperatury zasilania, od własnej wartości albo od poziomu
znalezionego przez kalibrację. Potem, o ile *Dopasowuj nastawę bloku* nie jest wyłączone,
każde palenie bloku czegoś uczy:

- dwa palenia bloku przerwane przez kocioł w ciągu doby podnoszą nastawę o 1 K (nie liczą się
  wyłączenia przy za małym przepływie, zgaśnięcia płomienia ani przerwy na ciepłą wodę), najwyżej
  do 1 K poniżej maksymalnej temperatury zasilania;
- gdy ostatnie sześć lub więcej długich paleń bloku (10 minut i dłużej) ustaliło się 3 K lub
  więcej poniżej nastawy, a przez dwie doby nic nie zostało przerwane, nastawa schodzi o 0,5 K,
  najwyżej raz na dobę i nigdy bliżej niż 2 K nad najwyższym z nich.

Wartość jest zapisywana jako nastawa bloku w ustawieniach. Termostat pokazuje
`block_setpoint_plateau` (najwyższy ostatni poziom) i `block_setpoint_cut_shorts_24h`.

## Modulacja w największe mrozy

Gdy dom potrzebuje więcej niż minimalna moc kotła (potrzeba uśredniona z godziny przez dwie
godziny przekracza 1,1 × minimalna moc, a pokój jest co najmniej 0,2 K poniżej celu), bloki się
kończą i kocioł **moduluje** przy maksymalnej temperaturze zasilania (domyślnie 45 °C). Jego
modulacja jest ograniczona do części zakresu mocy, której potrzebuje dom, plus 10 punktów
procentowych, i nigdy ponad ustawienie *maksymalnej modulacji*. Bloki wracają, gdy potrzeba
przez godzinę jest poniżej 0,85 × minimalna moc. Termostat pokazuje wtedy `modulating: true`
i `heat_budget_overloaded: true`.

## Czego się uczy i jak

Co godzinę budżet zapisuje oddane ciepło (moc palnika × czas palenia, bez ciepłej wody),
temperatury, słońce, wiatr i prąd. Co godzinę dopasowuje bilans z ostatniej doby:

```
ciepło + obce ciepło + S × słońce = H × kelwinogodziny + C × nagrzanie
```

- **H** jest dopasowywane z godzin bez słońca, **S** z wyraźnie słonecznych ponad tym, **wiatr**
  z godzin ciemnych.
- **C**, pojemność cieplna (kWh na kelwin temperatury w pokoju), koryguje bilans, gdy pokój
  w ciągu doby się nagrzewa lub stygnie. Uczona powoli i trzymana w wiarygodnej stałej czasowej
  (C ÷ H między 30 a 200 godzin).
- Pamięć to około dwóch tygodni: starsze dni ważą coraz mniej.
- Godziny, które niczego nie uczą, są pomijane: długie przerwy bez grzania (4 godziny lub
  więcej i 3 godziny, w których wylewka nadrabia), wietrzone pokoje (spadek o 0,3 K w 30 minut
  i godzina po nim), godziny z lukami w danych.
- Do około 12 dopasowań (mniej więcej 30 godzin) budżet jest *nienauczony*: już steruje, ale
  całka się nie nakręca i kocioł nie przechodzi na modulację.

Nauczone wartości są na termostacie (`heat_loss_w_per_k`, `heat_capacity_kwh_per_k`,
`solar_gain_kw`, `free_heat_kw`, `wind_heat_loss_percent_per_10kmh`, `learning_samples`) i na
czujniku *Straty ciepła domu*.

### Wartości początkowe

Od zera budżet startuje ze 120 W/K i poznaje prawdziwą wartość w ciągu około doby. Jeśli znasz
straty i pojemność (z poprzedniego sterownika albo pomiaru), podaj je jako *początkowe straty
ciepła* i *początkową pojemność cieplną*: budżet od razu z nimi steruje i uczy się dalej od nich.
Start waży mniej więcej tyle, co dwa dni pomiarów, więc błędny start i tak koryguje się w ciągu
dni. Liczą się tylko, dopóki budżet niczego się nie nauczył.

*Stałe* straty lub pojemność (Budżet ciepła → Zaawansowane) nigdy nie są uczone: tylko do testów.

## Harmonogram komfortu i obniżenie

Z harmonogramem komfortu (encja `schedule` Home Assistanta, włączona wtedy, gdy w domu ma być
temperatura docelowa) cel poza harmonogramem jest obniżany o *obniżenie*. Dogrzewanie zaczyna się
na tyle wcześnie, by zdążyć na włączenie harmonogramu: budżet uczy się, ile godzin zajmuje kelwin
(do 8 godzin). Wylewka oddaje ciepło jeszcze po zgaśnięciu palnika, więc grzanie może skończyć się
do godziny przed końcem harmonogramu. Przy wylewce duże obniżenia dają niewiele: zwykle wystarczy
0,5–1 K.

## Jedna pętla na wszystko

W każdym kroku sterowania, po kolei:

1. Monitoring (liczniki, diagnostyka, pętle, pleśń), średnia do wyłączenia w ciepłe dni,
   harmonogram ciepłej wody.
2. Wyłączony, wstrzymany albo bramka offline: tylko ochrona przed zamarzaniem.
3. Obecność i wykrywanie okien.
4. Brak danych (temperatura w pokoju, cel albo na zewnątrz): ostatnia nastawa jest trzymana
   10 minut, potem kocioł wraca do swojego termostatu.
5. Wyłączenie w ciepłe dni: ogrzewanie wyłączone, ciepła woda działa.
6. Budżet ciepła się uczy i planuje; idzie blok, przerwa albo modulacja, z zabezpieczeniami
   wokół.
