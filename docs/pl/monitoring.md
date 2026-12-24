# Monitoring i naprawy

Sterownik obserwuje kocioł, podłogę i pokoje cały czas, także po wyłączeniu (letnia ciepła woda
też się liczy). Problemy stają się **zgłoszeniami w Naprawach** (Ustawienia → Naprawy), które
znikają same, gdy przyczyna ustąpi; aktywne są w atrybucie `active_issues`.

## Zgłoszenia w Naprawach

| Zgłoszenie | Kiedy się pojawia | Kiedy znika |
|---|---|---|
| Nie steruje kotłem | Konfiguracja nie udaje się przez 5 minut (bramka niedostępna, MQTT nie działa). | Gdy konfiguracja się uda. |
| Niskie ciśnienie wody | Poniżej 0,8 bara przez 10 minut. | Powyżej 0,9 bara. |
| Ciśnienie wody ciągle spada | Ciśnienie spoczynkowe (pompa stoi) spada o 0,05 bara tygodniowo lub więcej, łącznie 0,1 bara. | Gdy przestanie spadać. |
| Kocioł zgłasza usterkę | Flaga usterki przez minutę, z kodem producenta. | Gdy kocioł przestanie ją zgłaszać. |
| Kocioł często traci płomień | 6 lub więcej paleń na ogrzewanie straciło płomień w dobę (zużyta lub przesunięta elektroda jonizacyjna, zasysanie spalin, ciśnienie gazu). | 2 lub mniej. |
| Wymiennik może wymagać czyszczenia | W ostatniej dobie ustalonych paleń blisko minimalnej mocy spaliny były o 12 K lub więcej cieplejsze od powrotu. | 9 K lub mniej. |
| Za gorąca woda dla podłogi | Zasilanie powyżej limitu wylewki przez 3 minuty. | Dobę później. |
| Za mało wody w instalacji | Zasilanie o 20 K lub więcej cieplejsze od powrotu przez 5 minut w ustalonych paleniach (zamknięte pętle, zapchany filtr, powietrze). | 12 K lub mniej. |
| Ogrzewanie wychładza zasobnik | Zasobnik traci 2 K lub więcej w pierwszych minutach palenia na ogrzewanie, mediana ostatnich paleń (zawór przełączający, który się nie domyka). | 1 K lub mniej. |
| Zużycie gazu wzrosło | W ostatnim tygodniu 30 % więcej gazu na stopniodzień niż w poprzednich tygodniach przy podobnej pogodzie. | Z powrotem w granicach 15 %. |
| Czas na przegląd kotła | Minęła data ostatniego przeglądu plus odstęp. | Po ustawieniu nowej daty. |
| Ryzyko pleśni | Powietrze przy najzimniejszych powierzchniach pokoju (narożniki ścian zewnętrznych) miało średnio przez dobę 80 % wilgotności względnej lub więcej. | 75 % lub mniej. |

## Kocioł i płomień

- **Stan płomienia**: zawieszony wł., zawieszony wył. (ciepło zadane, a płomienia brak),
  taktowanie, bloki przerywane przez kocioł.
- **Stan kotła**: bramka offline, usterki, brak danych.
- **Zgaśnięcia płomienia** w paleniach na ogrzewanie są liczone (`flame_losses_24h`);
  zgaśnięcie daleko poniżej nastawy jest odróżniane od wyłączenia na nastawie. Za zgaśnięcie
  uznawane jest palenie, w którym woda przez ponad 30 s i w co najmniej dwóch odczytach była
  ponad 3 °C poniżej nastawy, a płomień zgasł, zanim znów się nagrzała (skok temperatury tuż po
  zapłonie się nie liczy), oraz palenie, w którym woda w ogóle nie doszła w pobliże nastawy. Gdy
  kocioł zgłasza własny limit temperatury ogrzewania niższy od nastawy, liczy się ten limit.
  Bez odczytu temperatury zasilania nie da się rozpoznać zgaśnięcia i każde przedwcześnie
  zakończone palenie liczy się jako przerwane przez kocioł; przy odczycie rzadszym niż co 30 s
  część krótkich paleń także.
- **Ukryte dogrzania zasobnika**: takie, których kocioł nie sygnalizuje; z licznikiem wody
  dogrzania bez poboru wody (`cylinder_reheats_without_draw`).
- **Trend ciśnienia**: z ciśnienia spoczynkowego, więc wysokość podnoszenia pompy się nie liczy;
  dopuszczenie wody jest rozpoznawane.

## Pokoje i podłoga

- **Otwarte pętle**: ile pętli pokojowych jest teraz otwartych.
- **Szacowany przepływ wody**: z mocy palnika i różnicy zasilanie/powrót w ustalonych
  paleniach.
- **Pętle do wyregulowania**: przez dobę sterownik porównuje temperaturę każdego pokoju z jego
  celem i czas otwarcia zaworu, i podpowiada, które rotametry lekko otworzyć albo przymknąć.
- **Pomiar pętli**: mierzy przepływ każdej pętli; zob. [Akcje](akcje.md).

## Pleśń i wietrzenie

Z temperatury i wilgotności każdego pokoju (termostaty pokojowe albo czujnik wilgotności ich
urządzenia i czujnik wilgotności w środku) oraz temperatury zewnętrznej sterownik szacuje
powietrze przy najzimniejszych powierzchniach. Czujnik *Warto wietrzyć* włącza się, gdy w pokoju
jest wilgotno (60 % lub więcej, albo 70 % przy powierzchniach), a powietrze na zewnątrz jest na
tyle suche, że zabierze wilgoć; wymienia pokoje i o ile powietrze by przeschło.

## Gaz, ciepło i sprawność

- Liczniki: starty i godziny palnika (ogrzewanie i ciepła woda), ciepło na ogrzewanie i ciepłą
  wodę (kWh), gaz (m³) i jego koszt, stopniodni grzania (baza 18 °C). Pasują do panelu Energia
  i statystyk długoterminowych.
- **Moc kotła** i **zużycie gazu** teraz, z modulacji i ustawień zużycia gazu.
- **Szacowana sprawność kotła** względem ciepła spalania, z temperatury spalin (albo, w kotle
  kondensacyjnym bez czujnika spalin, z powrotu).
- **Wczorajszy bilans**: gaz, ciepło, starty, godziny palnika, stopniodni, minimum, średnia
  i maksimum w pokoju, średnia na zewnątrz, zgaśnięcia płomienia, dogrzania i problemy z dnia
  poprzedniego.
- **Sygnatura energetyczna**: gaz na stopniodzień, tydzień wobec poprzednich tygodni; za nią stoi
  zgłoszenie *Zużycie gazu wzrosło*.

## Dokładność planu

Czujnik *Dokładność planu* zamyka każdą dobę o północy: ciepło zaplanowane przez budżet wobec
ciepła oddanego przez palnik na ogrzewanie oraz o ile pokój odbiegał od celu (średnio, średnio
bezwzględnie, najbardziej). Pokój średnio w granicach 0,1–0,3 K od celu przy cieple oddanym
bliskim planu oznacza, że budżet zna dom; stosunek wyraźnie powyżej 1 przy za ciepłym pokoju albo
poniżej 1 przy za zimnym oznacza, że jeszcze się uczy albo coś się zmieniło.

## Licznik gazu

Z prawdziwym licznikiem gazu (ustawienia Kotła) sterownik porównuje dzień po dniu gaz z licznika
z gazem szacowanym z palnika. Z ostatniego tygodnia (co najmniej 3 dni po 0,5 m³ lub więcej)
stosunek, w granicach 0,7–1,3, skaluje moc palnika, z którą budżet ciepła planuje i się uczy.
Wyzerowanie licznika zaczyna nową dobę.

Bez licznika w Home Assistancie odczytuj licznik ręcznie: co jakiś czas, np. raz w tygodniu,
wpisz stan w pole *Odczyt licznika gazu* (na stronie urządzenia albo na pulpicie). Dwa odczyty
odległe o co najmniej 3 dni i 5 m³, z ostatnich 60 dni, dają tę samą korektę z najstarszego
i najnowszego. Odczyt niższy od poprzedniego (nowy licznik) zaczyna od nowa.

## Raport dla serwisu

Przycisk *Raport dla serwisu* zbiera w jednym powiadomieniu to, co sterownik zliczył i zauważył,
dla serwisanta: kocioł; starty i godziny palnika, włączenia trybu c.o., gaz i ciepło; z ostatniej
doby zgaśnięcia płomienia, spadek temperatury zasobnika przy starcie grzania, dogrzania,
ciśnienie i jego trend, spaliny ponad powrotem; otwarte zgłoszenia; wczorajszy bilans; kody
usterek i parametry kotła podane przez OpenTherm oraz ich zmiany; nastawę bloku i maksymalną
temperaturę zasilania.
