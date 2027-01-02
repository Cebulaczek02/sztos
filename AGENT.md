# Instrukcja dla agenta aktualizującego Sztos

Sztos to prywatna aplikacja z analizami meczów piłkarskich, po polsku. Strona `index.html` w tym
repozytorium jest zaszyfrowana PIN-em. PIN dostajesz w poleceniu zadania (zmienna `SZTOS_PIN`).
**Nigdy nie zapisuj PIN-u ani odszyfrowanej aplikacji w repozytorium.**

Strona ma dwa kody: pełny (cała aplikacja) i podglądowy (mecze widoczne, analizy usunięte i rozmyte). Zawsze szyfruj oba, inaczej kod podglądu przestanie działać.

## Praca z plikiem

```bash
export SZTOS_PIN=... SZTOS_DEMO_PIN=...                 # z polecenia zadania
python3 build.py decrypt index.html /tmp/app.html       # odszyfruj (pełny PIN)
# ... edytuj /tmp/app.html ...
python3 make_demo.py /tmp/app.html /tmp/demo.html       # wersja podglądu: bez treści analiz, rozmyta
python3 build.py encrypt /tmp/app.html index.html /tmp/demo.html   # zaszyfruj oba warianty
python3 build.py decrypt index.html /tmp/check.html && cmp /tmp/app.html /tmp/check.html   # weryfikacja
git add index.html && git commit -m "Aktualizacja danych: <co>" && git push
```

Przed edycją zrób `git pull --rebase`. Jeśli push się nie uda (ktoś zmienił plik w międzyczasie):
`git fetch && git reset --hard origin/main`, odszyfruj od nowa, nanieś zmiany ponownie, zaszyfruj, pushnij.
Strona (GitHub Pages) odświeża się ok. 1 minutę po pushu.

Sprawdź składnię JS przed zaszyfrowaniem, np. wyciągnij zawartość `<script>` do pliku i uruchom
`node --check plik.js`. Zepsuty skrypt = pusta strona dla użytkownika.

## Dane w aplikacji (w `<script>` w /tmp/app.html)

- `RANGE=['RRRR-MM-DD','RRRR-MM-DD']`: pierwszy i ostatni dzień w pasku dat. Trzymaj: od wczoraj do +7 dni.
- `ASOF`: data i godzina aktualizacji danych, np. `'22 grudnia 2026, 08:00'` (czas polski).
- `T`: drużyny `{'Nazwa':['KOD','#kolor']}`. Każda drużyna z `M` musi tu być.
- `CR`: herby jako `data:image/png;base64,...` (PNG 96 px). Nowe herby: pobierz z Wikipedii (infobox klubu,
  `iiurlwidth=250`), zmniejsz do 96 px (np. Pillow), wstaw base64. Jeśli się nie uda, pomiń: aplikacja
  pokaże kolorowe kółko z kodem z `T`.
- `S`: źródła `{klucz:['Nazwa','URL']}`.
- `M`: lista meczów. Mecz bez analizy: `{d:'RRRR-MM-DD',time:'HH:MM',l:'Liga',v:'Stadion, Miasto',h:'Gospodarz',a:'Gość',src:[...]}`.
  Mecz z analizą ma dodatkowo `an:{...}`. Wzoruj się dokładnie na istniejących meczach z `an`
  (ph/pd/pa = % 1/X/2, psrc = skąd szanse, s = przewidywany wynik, st = statystyki [nazwa, gosp., gość]
  w kolejności Gole, Rzuty rożne, Strzały celne, Faule, Kartki; mh/ma = ustawienia; sc = strzelcy;
  ctx = kontekst; inj = [[nieobecni gosp.],[nieobecni gościa]]; h2h; text = analiza; src = klucze z S).
  Mecze, które już się odbyły, usuwaj z `M` (po rozliczeniu, patrz niżej), chyba że są w RANGE na wczoraj.
- `NOTE`: notatki dla dni `{'RRRR-MM-DD':'tekst'}`, np. przerwa w lidze.
- `FORM`: ostatnie 5 meczów drużyny `[data 'DD.MM', rywal, rozgrywki, gole drużyny, gole rywala, (uwaga)]`, najnowszy ostatni.
- `H2H`: `'Gosp.|Gość'`: 5 ostatnich meczów tych drużyn `[data, gospodarz, gość, gole g., gole go., rozgrywki]`, najnowszy pierwszy.
- `FSRC`: źródła formy i H2H dla meczu `'Gosp.|Gość'`.
- `SK`: skuteczność kuponów wg kursu `{kurs:[trafione, rozliczone]}`, np. `{2:[3,5],5:[1,4],10:[0,3],1.3:[6,7],1.5:[4,6]}`.
- Tekst powitalny (info na górze listy) opisuje, skąd są dane. Zaktualizuj go, gdy zmienia się zakres lub stan danych.

Kupony w aplikacji liczy kod (`markets()`, `build()`) z pola `an`: kupon dnia (kursy 2, 5, 10 ze
wszystkich analizowanych meczów dnia) i kupon meczu (1.3, 1.5, 2, 5). Aby rozliczyć kupon, odtwórz
jego nogi: uruchom te funkcje w Node (wytnij potrzebny kod) dla danych sprzed meczu, albo odczytaj
nogi z opisu w historii commitów. Nogę sprawdź z prawdziwym wynikiem i statystykami meczu.
Kupon trafiony = wszystkie nogi weszły. Dodaj do `SK[kurs]`: +1 do rozliczonych, +1 do trafionych jeśli wszedł.
Każdy kurs liczy się razem dla wszystkich meczów. Kurs 2 i 5 występują w kuponie dnia i meczu: liczą się wspólnie.
**Zanim zaczniesz mecz, zapisz w wiadomości commita nogi wszystkich kuponów** (żeby po meczu było co rozliczać).

## Hasła

Trzy kody: administracyjny (wszystko, z balansem), klienta (wszystkie analizy, bez balansu, ważny do podanego dnia) i podglądowy.
`python3 -I make_client.py app.html klient.html RRRR-MM-DD`, potem `build.py encrypt app.html index.html demo.html klient.html`
ze zmiennymi `SZTOS_KLIENT_PIN` i `SZTOS_KLIENT_DO`. Kodów nigdy nie zapisuj w repozytorium.

## Tasiemki

Po każdym odświeżeniu kursów (`sb_tasiemki.py`) uruchom `python3 -I tasiemki.py app.html --nowa` (macOS, używa jsc).
Przy dobrej okazji zapisuje nową tasiemkę w bloku `/*TAS*/` i dopisuje wyniki do poprzednich. Najpierw uruchom `wyniki.py`.
Bez `--nowa` tylko dopisuje wyniki. Zapisanych tasiemek nie zmieniaj ani nie usuwaj.

**Od 28.12.2026 tasiemki rzadko, nie codziennie (decyzja właściciela).** `--nowa` układa zestaw tylko przy okazji: ostatnia jest starsza niż 7 dni, a tasiemka z kursem 20 oddaje średnio co najmniej 65 zł ze 100 (czyli nadal nie zarabia). Skrypt wypisuje „Okazja na tasiemkę: TAK/NIE”. Przy NIE nie układaj jej na siłę. `--teraz` pomija czekanie, używaj tylko na wyraźną prośbę właściciela.

**Od 30.12.2026 tasiemki z bet builderów (polecenie właściciela): mało meczów, a z każdego po kilka typów**, zamiast kilkunastu meczów po jednym typie. Kurs 20 to 5 meczów, 50 to 6, 100 to 7; mecze się nie powtarzają. Układa je `buildery.py` (podgląd bez zapisu: `python3 -I buildery.py`), metoda jest w jego opisie. Najważniejsze:
- Tylko gotowe bet buildery z oferty Superbetu, bo mają prawdziwy łączny kurs. Kursów typów z jednego meczu nigdy nie mnoż: ani kursu, ani szansy nie dostaniesz z mnożenia.
- Po 3 typy z meczu. Na 7248 zestawach (30.12) najlepsze trójki oddawały ok. 95 zł ze 100, a typowy zestaw z 4 typów 75 zł i z 5 typów 57 zł. W co najmniej 3 z 5 meczów zestaw zawiera wynik („X nie przegra” albo „X wygra”).
- Obron bramkarzy w gotowych zestawach nie ma (0 z 338 meczów), choć właściciel sam je gra.
- Tylko ligi, w których ESPN podaje rożne, kartki i celne (`LIGI`), bo inaczej nie da się rozliczyć. Mecz wchodzi, gdy wejdą wszystkie jego typy; aplikacja pokazuje ✅/❌ przy każdym osobno.

## Wirtualny balans (tylko pełny kod)

Kolejność przy aktualizacji: `wyniki.py` → `sb_tasiemki.py` → `tasiemki.py --nowa` → (nowe analizy) → `python3 -I saldo.py app.html`.
`saldo.py` „stawia” wirtualnie kupony dnia (piłka i koszykówka) i tasiemki. Stawkę liczy funkcja `stawka()` w aplikacji: 5% balansu razy szansa kuponu, od 1 zł do 3% balansu, a kupon dnia z kursem 2 co najmniej 50 zł i więcej przy szansie ponad 45% (od 26.12.2026; właściciel zostawił decyzję o stawkach nam). Nie podnoś stawek, żeby odrobić straty albo dojść do jakiejś kwoty. Stawia
tylko jeśli żaden mecz z kuponu się nie zaczął. Postawionych kuponów w `/*BET*/` nigdy nie zmieniaj. Kupon dnia jest od tej chwili zamrożony,
więc uruchamiaj skrypt dopiero, gdy analizy na dany dzień są kompletne. `make_demo.py` wycina balans z wersji podglądu.

## Automat (3 razy dziennie na komputerze właściciela)

Ma pierwszeństwo przed starszym opisem „Praca z plikiem” i „Tryby zadań”. Jawna aplikacja to `../index.html` (bez odszyfrowywania), publikuje tylko `../publikuj.py`, kody są w `../kody.json` (nie wypisuj ich i nie kopiuj).
1. `python3 -I ../publikuj.py start`. Gdy zajęte: zakończ.
2. `python3 -I wyniki.py ../index.html`, `python3 -I sb_tasiemki.py ../index.html <dziś> <jutro>`. Kursy na dalsze dni zostają; aktualizacja główna podaje jako drugi dzień dziś + 5.
3. Najpierw `python3 -I druzyny.py ../index.html <dziś> <jutro>` (ok. minuty): jak gra każda drużyna, policzone od nowa z wszystkich wyników sezonu. Zasady użycia są w „Jak gra drużyna”. Potem analizy i kontuzje według zasad niżej. Sprawdzone publiczne źródła: ESPN API (`scoreboard?dates=RRRRMMDD`, tylko pojedynczy dzień; `summary?event=`), Fantasy Premier League (`fantasy.premierleague.com/api/bootstrap-static/`: xG, kontuzje, zawieszenia), oficjalny raport NBA (`ak-static.cms.nba.com/referee/injury/Injury-Report_RRRR-MM-DD_GG_MMAM.pdf`, godzina nowojorska, co 15 min). Meczów, które się zaczęły, i postawionych kuponów (`/*BET*/`) nie zmieniaj.
4. Po nowych analizach jeszcze raz `sb_tasiemki.py`, potem `python3 -I lamaki.py ../index.html --nowe` (patrz „Prawdziwe linie”). `python3 -I tasiemki.py ../index.html --nowa` (tylko aktualizacja główna; przed meczami bez `--nowa`), potem `python3 -I saldo.py ../index.html` i `python3 -I proba.py ../index.html` (próba krótkich kuponów poza aplikacją). Kupony rozlicza się wyłącznie po zakończeniu wszystkich ich meczów.
5. `ASOF` = teraz. `python3 -I ../publikuj.py wyslij "Aktualizacja: ..."`. Przy błędzie, którego nie umiesz naprawić: `przywroc`.

## Zasady merytoryczne (bezwzględne)

- Tylko prawdziwe dane z wyszukiwania w sieci, z co najmniej dwóch źródeł gdzie się da. Żadnych zmyśleń.
- Zakres: top 5 lig (Premier League, La Liga, Serie A, Bundesliga, Ligue 1) i duże turnieje
  (Liga Mistrzów, Liga Europy, Liga Konferencji, krajowe puchary i superpuchary z udziałem znanych klubów,
  mecze reprezentacji na turniejach). **Nigdy polska liga.** Znane kluby, maks. ok. 10 meczów dziennie.
- Godziny zawsze w czasie polskim (Europe/Warsaw).
- Pełna analiza (`an`) dopiero gdy są wiarygodne zapowiedzi, zwykle 1–2 dni przed meczem. Wcześniej
  mecz bez `an`: aplikacja pokaże „Analiza wkrótce”.
- Wartości oszacowane oznaczaj w tekstach jako „szac.” albo przez psrc. Sprzeczne źródła: napisz to wprost.
- Nie wymyślaj kursów bukmacherskich ani zawodników. Jeśli czegoś nie wiesz, napisz „brak pewnych danych”.
- Krótkie zdania, prosty polski, bez żargonu.

## Koszykówka

- Dane w `BK` (format w komentarzu nad `BK`), drużyny i kolory w `BT`, źródła w `BS`, `BINFOC` = karta „Do uzupełnienia”.
- NBA (i Euroliga, gdy terminarz jest potwierdzony w oficjalnym źródle). Godziny w czasie polskim: mecz o 19:00 ET to 01:00 następnego dnia.
- Termin dodawaj, gdy jest w co najmniej jednym oficjalnym źródle (NBA.com, terminarz stacji TV); z jednego nieoficjalnego źródła = `tbc:1`.
- **Analiza tylko dla najpewniejszych meczów:** duża różnica bilansów, przewaga parkietu, znany raport kontuzji, najlepiej realne kursy.
  Mecz z dużą liczbą niewiadomych dostaje `note` z wyjaśnieniem zamiast analizy.
- `s` = przewidywany wynik (z ratingów ofensywy/defensywy i tempa, z korektą na kontuzje i back-to-back), `ph` = szansa gospodarza.
- Raport kontuzji NBA zmienia się do ok. 30 min przed meczem: tryb przedmeczowy powinien go sprawdzić.
  Oficjalny raport to PDF co 15 minut (czas nowojorski): `https://ak-static.cms.nba.com/referee/injury/Injury-Report_RRRR-MM-DD_GG_MMAM.pdf`; tekst wyciąga `swift "../kursy/pdf.swift" PLIK.pdf`. Gdy najnowszy zwraca 403, weź poprzedni.

## Standard analizy: własna analiza, nie przepisywanie zapowiedzi

**Lista 100 czynników (`../LISTA-100.md`, polecenie właściciela z 29.12.2026):** przeczytaj ją na początku każdej aktualizacji i przejdź dla każdego meczu z kuponów, zanim typ wejdzie do kuponu. Rozpiski nie pokazuj, chyba że właściciel poprosi. Po meczu przy każdym nietrafionym typie podaj powód: nasz błąd, zdarzenie losowe albo zwykły pech. W trybie Ja nic nie zmieniaj bez zgody.

Zapowiedzi i strony to tylko surowiec. Szanse, przewidywany wynik, statystyki i typy liczysz **sam**,
a potem porównujesz z rynkiem i ekspertami. Dla każdego meczu z `an`:

1. **Zbierz twarde dane** (prawdziwe, z datą i źródłem):
   - tabela: punkty, bilans bramek, miejsce;
   - forma z ostatnich 5–10 meczów, osobno u siebie i na wyjeździe;
   - średnie na mecz: gole strzelone i stracone, xG i xGA (jeśli są: FBref, Understat, FotMob, Sofascore),
     rzuty rożne, strzały celne, faule, kartki;
   - kontuzje i zawieszenia z wagą zawodnika (kluczowy strzelec, bramkarz, obrońca);
   - terminarz: zmęczenie (mecz 3 dni wcześniej, puchary), rotacje, motywacja (walka o tytuł, spadek, puchar);
   - sędzia i jego średnia kartek, jeśli jest znany;
   - H2H tylko jako tło, z małą wagą (stare mecze mało mówią).
2. **Policz własny model**:
   - siła ataku i obrony obu drużyn względem średniej ligi, z korektą za dom/wyjazd i xG;
   - oczekiwane gole λ gospodarza i gościa, z korektą za braki kadrowe i kontekst;
   - z λ rozkład Poissona: 1/X/2, wynik, over/under, BTTS; podobnie oczekiwane rogi, kartki, strzały.
3. **Porównaj z rynkiem**: jeśli znasz realne kursy (z podaniem źródła), przelicz je na szanse bez marży.
   Duża różnica między Twoim modelem a rynkiem: sprawdź jeszcze raz dane i wyjaśnij w tekście, skąd różnica.
   Ostateczne ph/pd/pa ustala sekcja „Jak gra drużyna”, która ma pierwszeństwo przed tym punktem.
4. **Tekst analizy** (`text`) ma tłumaczyć „dlaczego”: 2–4 konkretne argumenty z liczbami, np.
   „Villa traci średnio 1,6 xG na wyjeździe”, oraz główne ryzyko typu. Bez ogólników.
5. **Wartości w `st`** to Twoje oczekiwane wartości z modelu, nie przepisane z jednej strony.
6. **Jakość ponad ilość**: lepiej 3 dobrze przeanalizowane mecze niż 10 słabych.
   Jeśli danych jest za mało na rzetelną analizę, zostaw mecz bez `an` (aplikacja pokaże „Analiza wkrótce”).
7. Po każdym rozliczeniu porównaj, co model przewidział, a co się stało. Jeśli model się systematycznie myli
   (np. zawyża gole), skoryguj podejście i zapisz wniosek krótko w sekcji „Wnioski z rozliczeń” na końcu tego pliku.

Nie da się zagwarantować wysokiej skuteczności: celem są typy dobrze uzasadnione liczbami, a nie
zgadywanie. Nie podnoś sztucznie szans, żeby typy wyglądały pewniej.

## Tryby zadań

**DZIENNY (8:00):**
1. Rozlicz kupony meczów z poprzedniego dnia (`SK`), usuń stare mecze, przesuń `RANGE` (wczoraj … +7 dni).
2. Dodaj terminarz meczów w nowym zakresie (bez `an`). Zaktualizuj `NOTE` dla dni bez meczów.
3. Dla meczów dziś i jutro: dodaj lub odśwież `an`, `FORM`, `H2H`, `FSRC`, kontuzje i przewidywane składy.
4. Zaktualizuj `ASOF` i tekst powitalny. Zaszyfruj, sprawdź, pushnij.

**PRZEDMECZOWY (co godzinę w porze meczów):**
1. Sprawdź w `M`, czy jakiś mecz zaczyna się za 15–40 minut (czas polski). Jeśli nie: zakończ bez zmian, bez commita.
2. Jeśli tak: znajdź **oficjalne składy** (ogłaszane ok. 60 min przed meczem) i ostatnie wiadomości.
   Zaktualizuj ustawienia `mh/ma`, nieobecnych `inj`, ewentualnie kontekst i analizę, jeśli skład wiele zmienia.
   Zaktualizuj `ASOF`. Zaszyfruj, sprawdź, pushnij.

## Jak gra drużyna (`druzyny.py`)

Przy każdej aktualizacji oceniaj drużyny na nowo, nie kopiuj wczorajszych opinii.
- **Piłka: szanse `ph/pd/pa`, gole i `st` bierz z raportu bez zmian.** Szanse to średnie kursy wielu bukmacherów bez marży. Na 1505 meczach (sprawdzian z 26.12.2026) były dokładniejsze od każdego modelu, a dokładanie własnego modelu tylko je psuło. Nie uśredniaj ich z „samymi wynikami i xG”. Zmień je tylko wtedy, gdy po pobraniu kursów doszła ważna wiadomość (np. wypadł bramkarz), najwyżej o 3 pkt proc., i napisz dlaczego.
- **Nowe prognozy statystyk (28.12.2026):** wagi `WAGI` w `pilka.py` pochodzą z 13 202 meczów z ośmiu sezonów i wygrały ze starymi na sezonach, których nie widziały. Rożne: także strzały, na które pozwala rywal. Celne: wszystkie strzały i spodziewane gole. Kartki: faule, sędzia, derby, wyrównany mecz. `saldo.py` (przez `druzyny.py --wpisz`) sam wpisuje do analizy `st` (bez goli), pogodę i `lic.kl`.
- **Najpierw własna analiza, kursy do pomocy (właściciel, 28.12.2026).** Raport podaje „WŁASNA OCENA bez kursów” (`lic.wl`), aplikacja pokazuje ją obok szans z kursów. Zacznij od niej, potem porównaj z kursem i wyjaśnij różnicę (kto nie gra, rotacja, szczęście w wynikach). Szanse `ph/pd/pa` nadal bierz z kursów: na 7826 meczach mieszanie własnej oceny z kursami w żadnej proporcji nie pomagało, a przy różnych faworytach nasz wygrał w 27%, ten z kursów w 44%. Własne liczby decydują przy rożnych, celnych i kartkach.
- **Karta „Co rozstrzyga ten mecz” (`lic.kl`, `lic.pog`)** powstaje sama. Tekst analizy ma zaczynać się od tego, co rozstrzyga akurat ten mecz, i dodać to, czego skrypt nie wie (kontuzje, rotacja, trener); nie powtarzaj zdań z karty. Każdy sport i mecz analizuj po swojemu (właściciel, 28.12).
- **O co grają (`tabela.py`, 29.12.2026, życzenie właściciela):** każdy mecz pięciu największych lig i NBA ma kartę `lic.tab`: miejsce i punkty, straty i przewagi, co daje wygrana, następny mecz (także w pucharach), a w Premier League i innych ligach z zapowiedzią Sports Mole przewidywany skład. Powstaje sama w `druzyny.py --wpisz` (czyli w `saldo.py`). Szans nie zmienia: test na 19 754 meczach z 14 sezonów (`tabela.py --test`) dał najwyżej +2,5 pkt proc. (±1,5) przy walce o utrzymanie pod koniec sezonu i +1,9 (±0,8), gdy wygrana wyciąga ze strefy spadkowej, za mało na poprawkę przy tylu sprawdzanych sytuacjach. W tekście analizy wspomnij o stawce i rotacji, gdy są ważne w tym meczu.
- **Próba „kupony meczu” (`mecze.py`, 29.12.2026, pomysł właściciela):** 32 kupony na niby (8 meczów po 4 kursy), poza balansem. Przy aktualizacji po `wlasne.py`: `python3 mecze.py ../index.html` i podaj właścicielowi wynik, także po podatku.
- **Pogoda (`pogoda.py`):** szans nie zmienia. Bardzo silny wiatr (średnio od 29 km/h w ciągu doby) to jedyny wyraźny ślad: mniej goli, niż mówią kursy; sprawdza to `nasze.py`.
- Rożne, celne strzały, faule i kartki liczy model Sztos: na 1651 meczach wyraźnie lepszy od średniej ligi. `psrc`: „średnie kursy wielu bukmacherów bez marży (1 / X / 2), statystyki: model Sztos z dwóch sezonów”, źródło `fdco`.
- Gdy nie ma jeszcze średnich kursów, `pilka.py` sam bierze kursy Superbetu z ostatniego `sb_tasiemki.py` (raport pisze „kursy Superbetu”, tak samo podaj w `psrc`). Gdy raport pisze „MODEL (brak kursów)”, użyj kursów z Superbetu bez marży, a gdy i ich nie ma, zaznacz w analizie, że szanse są mniej pewne.
- Różnica między kursami a „samymi wynikami i xG” ponad 10 pkt proc. to temat do tekstu analizy: znajdź powód (kontuzje, rotacja, szczęście w wynikach) i nazwij ryzyko. To nie jest okazja do typu.
- **NBA:** skrypt podaje ocenę drużyn z całego sezonu, ale nie jest lepsza od zwykłych średnich (zwycięzca trafiony w 62%). Punkt wyjścia to kursy Superbetu bez marży, a kontuzje z oficjalnego raportu korygują je najwyżej o 3 pkt proc.
- Tekst analizy: 1) kto jest lepszy i w czym, z liczbami (np. „pozwala rywalom na 30% mniej niż średnia ligi”, xG z ostatnich 6 meczów), 2) co zmieniają braki kadrowe, 3) największe ryzyko typu. Tylko fakty ze źródeł. Liczby w tekście muszą zgadzać się z `ph/pd/pa` i `st`.
- Kartę „Dokładne liczby” (`an.lic`: szanse na wyniki, gole, forma u siebie i na wyjeździe, xG, zakresy, sędzia, odpoczynek) wpisuje sam `saldo.py`. Nie edytuj jej ręcznie. Tekst analizy ma tłumaczyć te liczby, a nie je powtarzać.
- Pisz precyzyjnie: każde zdanie oceny ma liczbę albo nazwisko, każda kontuzja ma wagę (ile meczów zaczynał, ile goli lub punktów daje). Na ok. godzinę przed meczem zamień przewidywany skład na oficjalny.
- W poniedziałki uruchom `druzyny.py --test`. Jeśli kursy przestaną być lepsze od modelu albo statystyki przestaną bić średnią ligi, zapisz to we „Wnioskach”.

- **Marża (28.12.2026):** szanse z kursów liczy metoda Shina (`bez_marzy` w `pilka.py` i `sb_tasiemki.py`). Na 25 984 meczach z 13 sezonów była dokładniejsza od zwykłego podziału marży dla wyniku (4 odchylenia) i goli (2,4); poprawa jest mała. Zwykły podział zaniżał szanse wyraźnych faworytów o 1–2 pkt proc. NBA: od 28.12 także handicapy i sumy punktów (rozkład z 4158 meczów pasował do Shina lepiej w 10 z 12 przedziałów, ale linie były tylko z 2 meczów; sprawdź jeszcze raz, gdy będzie ich więcej). Rożne, kartki, celne strzały i gole jednej drużyny: zwykły podział, bo nie ma na czym tego sprawdzić.
- **Rozrzut NBA (28.12.2026):** na 4158 meczach z lat 2023–2026 wyniki odbiegały od linii bukmacherów o 13,7 pkt (różnica) i 17,8 pkt (suma). Wcześniejsze 12,6 zawyżało szanse typów „przegra najwyżej…”. Granie dzień po dniu, wysokie linie i duzi faworyci: linia już to uwzględnia, nie poprawiaj jej z tego powodu.

- **Z czego składać kupon (28.12.2026, 26 tys. meczów):** z 100 zł wracało: wygrana faworyta z kursem 1,20–1,55 ok. 99,5 zł, „nie przegra” 96–97 zł, „ktoś wygra” 94–97 zł, gole 2,5 95–97 zł. Im więcej typów z małym kursem, tym więcej marży. Aplikacja układa kupony po staremu; wersję z faworytów sprawdza `proba.py` („FAWORYCI”). Zmień aplikację tylko na polecenie właściciela.

## Zakładki NFL, Hokej i Tenis (od 28.12.2026)

**Od 30.12.2026 NFL, tenis i hokej liczą się do Statystyk (polecenia właściciela: „Tenis i NFL do statystyk”, potem „dolicz hokej”).** W widoku „Wszystko” ich rozliczone typy i kupony dnia wchodzą do „Kupony dnia”, „Pojedyncze typy”, „W czym jesteśmy dobrzy”, kolumny „Weszło” i śledzenia kursów, w obu trybach tak samo. Balans, stawki i kwoty zostają bez zmian. Listę sportów trzyma `STX` w aplikacji. Stary kupon hokejowy z jednym kursem (3,49, bez 2/5/10) ma w tabeli wiersz „Inny kurs”. Typ z kuponu liczy się raz, nawet gdy jest w kilku kuponach, a kupon dopiero po końcu wszystkich jego meczów.

**Układ jak w piłce (polecenie właściciela z 29.12.2026):** `python3 sporty.py` (bez `-I`) uruchamiaj po `tenis.py` i `nhl.py`, a przed `nfl.py`. Dodaje każdy mecz NFL, NHL i dużych turniejów tenisa z oferty na 7 dni z analizą, rozlicza je i układa kupony dnia 2, 5 i 10 (na niby, poza balansem). Zasady są w opisie skryptu. Przed uruchomieniem sprawdź wiadomości o kontuzjach i rozgrywających i popraw `../sporty-notatki.json` (usuń nieaktualne). Porównuj wiadomości z danymi: przy Rune artykuł mówił o powrocie po 11 miesiącach, a dane pokazały, że gra od września. Dane: `../sporty.json`, loga: `../sporty-loga.json`; do aplikacji wpisuje je `nfl.py` (`SPO.x`), a widok rysuje `nowe(g)`.

Przy każdej aktualizacji po `tenis.py` uruchom `python3 -I nfl.py ../index.html`: rozlicza typy (ESPN), dodaje nowe, układa kupon NFL (kurs 1,90–3,00), odświeża kontuzje i wpisuje blok `/*SPO*/` razem z typami tenisowymi. Bloku nie edytuj ręcznie. **Drużynę wybiera nasza analiza, a nie kurs** (właściciel: „stawiamy na nasze analizy, nie na faworytów”); zasada i test są w opisie `nfl.py`. To próba: nie wchodzi do balansu ani kuponów dnia. Kolejny sport dodawaj dopiero po sprawdzeniu na dawnych wynikach.
Porównanie z 28.12 (szansa × kurs na faworytach od 70% u Superbetu): dart 0,969 (brak danych historycznych), NFL 0,967, tenis 0,964, NBA 0,961, piłka i Euroliga 0,959, NCAA 0,955, siatkówka 0,952. Żaden sport nie wychodzi pewnie na plus.

**Rozgrywający NFL (od 30.12.2026):** plik nflverse potrafi pokazywać kogoś innego niż wiadomości (30.12 zgadzało się 13 z 16 meczów). Przy każdej aktualizacji porównaj wypisane nazwiska z `injuries` i `teams/<id>/depthcharts` w ESPN, a potwierdzone wpisz jako `"qb"` w `../sporty-notatki.json`. Nowy rozgrywający startuje od -2 pkt: 219 debiutantów od 2006 r. grało średnio o 2,6 pkt gorzej, niż liczyła analiza, a z tą poprawką analiza myli się mniej (3829 meczów od 2012).

**NHL (od 28.12.2026):** przy każdej aktualizacji uruchom `python3 -I nhl.py` po `tenis.py`, a przed `nfl.py` (to `nfl.py` wpisuje hokej do `/*SPO*/`). Typ jest tam, gdzie szansa z analizy (Elo, bramkarze, zmęczenie, połączone z kursem) razy kurs daje co najmniej 0,99. Test na 6209 meczach: z 100 zł wracało 99,7 zł (±1,7), na samym kursie 95 zł. Zasady i pełny wynik są w opisie `nhl.py`. Najlepiej uruchamiać wieczorem, bo wtedy bramkarze są potwierdzeni. Sezon zaczyna się pod koniec września, więc przy nowym sezonie dociągnij też wrzesień (30.12 dopisane 8 brakujących meczów, bilanse zgadzają się z tabelą). Typ na bardzo słabą drużynę (np. Vancouver 8–33) wygląda dziwnie, ale jest sprawdzony: takie typy wchodziły tak często, jak liczyła analiza (324 typy, 51 na 100).
**Dart:** nie dodany, bo Superbet nie daje dawnych kursów i nie ma na czym sprawdzić typów. Siatkówka i inne ligi koszykówki mają za wysoką marżę.
Od 28.12 NFL, Hokej i Tenis to osobne zakładki obok piłki i koszykówki (`nowe(g)`), a nie wspólna „Inne sporty”. Te zakładki i „Statystyki” widzi tylko pełny kod. Przycisk z tasiemkami nazywa się „Tasiemki” (dawniej „Bonus”).

## Tenis (typy widoczne w zakładce „Tenis”)

Przy każdej aktualizacji uruchom `python3 tenis.py` (bez `-I`, potrzebuje openpyxl). Zapisuje typy w `../tenis/typy.json` i rozlicza je z wyników Superbetu. Typ: faworyt z szansą od 75%, któremu Elo daje co najmniej 70%, tylko duże turnieje. Na meczach z lat 2024–2026 z każdych 100 zł wracało 96–100 zł, a własne Elo było wyraźnie gorsze od kursów (typy „kurs za wysoki według Elo” traciły ok. 8%). Od 28.12 właściciel chce tenis widoczny w zakładce. Do balansu i kuponów dnia go nie dodawaj, dopóki nie będzie ok. 100 rozliczonych typów i polecenia właściciela.

## Wnioski z rozliczeń

- 30.12.2026, 23:45: przy kartkach program nie znał sędziego, gdy kursy szły z Superbetu, więc typ mógł wyglądać lepiej, niż był wart. Trzy typy na kartki z nowego kursu 5 na 1.01 (Barnsley powyżej 3,5, Swindon poniżej 4,5, Reading poniżej 3,5) po doliczeniu sędziów spadły poniżej szansa razy kurs 1 i kupon nie powstał. `pilka.py` pobiera teraz sędziów z komunikatu EFL (`sedziowie`, kopia w `../kursy/sedziowie.json`). Sędziego Premier League sprawdzaj przy każdej aktualizacji na stronie gospodarza albo premierleague.com i wpisz do pola `r` tego pliku: `["2027-01-01", "Leeds United", "Everton", "F Hallam"]` (pierwsza litera imienia i nazwisko, jak w football-data). Sędziowie są podawani zwykle 2-4 dni przed meczem; typ na kartki postawiony wcześniej sprawdź ponownie, gdy już będą.
- 30.12.2026, 23:30: kurs 5 z 30.12 miał dwa typy z zawyżoną szansą: Arsenal poniżej 5,5 celnych (daliśmy 61%, kurs i podobne mecze 55%, było 8) i Newcastle poniżej 4,5 celnych (51%, kurs 45%, podobne mecze 40%, było 7). To błąd oceny. Zasada z 29.12 ich nie zatrzymała, bo porównywała ze zwykłą średnią z podobnych meczów. Od teraz prognoza rożnych i celnych w trybie Claude to w 60% własna, a w 40% regresja na 1500 meczach o najbliższych kursach (`podobne`, `WSP`). Test na 1383 meczach od października, każdy liczony tylko z wcześniejszych: połączenie lepsze od samej własnej prognozy (rożne 1,6, celne 1,7 odchylenia), a gdy własna była dużo wyższa, zgodne z wynikami (własna 60%, połączenie 54%, weszło 53%). Przy takim liczeniu oba typy odpadłyby (szansa razy kurs poniżej 1). Przy kartkach podobne mecze psuły prognozę (1893 mecze: gdy nasza szansa była o ponad 5 pkt wyższa, dawaliśmy 62%, podobne 50%, weszło 61%), więc zasada „ponad 5 pkt” (`za_wysoka`) jest usunięta. Zasada `trafnosc` (linia w mniej niż połowie meczów) zostaje: takie typy wchodziły w 56% przy zakładanych 57%, więc ani nie pomaga, ani nie szkodzi.
- 30.12.2026, 23:30: football-data odświeża się ok. 2 razy w tygodniu, więc tabela w karcie „O co grają” i dane do prognoz nie widziały kolejki z 29–30.12 (Leeds miało w aplikacji 27 punktów zamiast 30). `pilka.py` dokłada brakujące mecze z ostatnich 5 dni z ESPN (`dograne`, jedno zapytanie na ligę i dzień, zakończone dni zapisane w `../kursy/fd/dograne.json`).
- 29.12.2026, 23:55: tryb Claude zawyżał szanse w NBA o ok. 1,5 pkt proc., bo porównywał linie DraftKings i Superbetu bez ich cen (wygrana Hornets 53,5% zamiast ok. 52%). Od teraz wygrana idzie wprost z kursu DraftKings na zwycięzcę, a handicapy i sumy z linii razem z ceną (`draftkings`, `poprawka_b`).
- 29.12.2026: w NBA to, ile razy suma punktów padała u siebie i na wyjeździe, nic nie mówi o następnym meczu (ten sezon: gdy padała częściej niż w połowie meczów, było ponad średnią 50 z 133, gdy rzadziej 64 z 121). Zasady „linia w mniej niż połowie meczów” nie stosuj do sum NBA.
- 29.12.2026, podsumowanie dnia: pojedyncze typy trybu Ja od 23.12 weszły 95 razy na 128 (zakładane 89,5), więc szanse są dobre. Przegrywa liczba typów na kuponie: kurs 5 miał średnio 6, a kurs 10 średnio 7, i każdy dokłada marżę bukmachera (ze 100 zł wraca średnio ok. 68 zł, przy 3-4 typach ok. 85). Krótsze kupony z `proba.py` z 29.12: 3 z 6 (kurs 2 dwa razy i kurs 10 z piłki), Ja 1 z 6. Mała próba. Skrócenie kursów 5 i 10 w Ja tylko na polecenie właściciela.
- 29.12.2026: typ na zawodnika (Barry, 1+ celny strzał) postawiony dzień przed meczem padł, bo zawodnik zaczął na ławce, choć wcześniej zaczynał wszystkie 17 meczów. Przy trzech meczach w tygodniu bierz zawodników dopiero po ogłoszeniu składów. W Ja zmienić tylko na polecenie właściciela.
- 29.12.2026: kupony z jednego meczu (Bet Builder) za 4,50 i 5,00 miały uczciwe kursy ok. 8 i 11. Przed ułożeniem takiego kuponu zawsze `python3 -I razem.py …`, najwyżej 2-3 typy z jednego meczu.
- 29.12.2026, 22:45: rożne Hull powyżej 3,5 (tryb Claude, daliśmy 61%, skończyło się na 2) to błąd oceny, nie pech: kurs, podobne mecze i sezon mówiły ok. 55%. `wlasne.py` porównuje teraz rożne, celne i kartki z co najmniej 60 meczami o podobnych kursach (`podobne`, `za_wysoka`) i odrzuca typ, gdy nasza szansa jest o ponad 5 pkt proc. wyższa, a przy typie na jedną drużynę patrzy też, na co pozwalał rywal (`trafnosc`). Pierwszy odrzucony: Brentford poniżej 5,5 rożnych 30.12 (daliśmy 57%, podobne mecze 50%, u rywali Coventry 4 z 9). Ocenić po ok. 100 typach.
- 29.12.2026, 18:30: w trybie Claude zdjęte przed meczami typy, których linia rzadko wchodziła w tym sezonie (Burnley ponad 5,5 rożnych u siebie 2 z 11, Benfica poniżej 10,5 rożnych 1 z 7, Barnsley 3 z 10, Swansea 4 z 11). `wlasne.py` robi to teraz sam (`trafnosc`), także dla goli i „obie strzelą”. Zasada nie jest jeszcze sprawdzona na historii: ocenić po ok. 100 typach. Sprawdzaj też sędziego (kartki) i dopisuj odrzucone typy do `../kursy/kontuzje-off.json`. Kurs 2 w trybie Claude tylko przy szansie razy kurs od 1. `tenis.py` i `sporty.py` uruchamiaj bez `-I`.

Uczenie się jest częścią każdej aktualizacji: `tasiemki.py` sam uruchamia `nauka.py`, który porównuje zakładane szanse z wynikami i zapisuje poprawki w bloku `/*NAU*/` (od następnego dnia; bloku nie edytuj ręcznie). Przeczytaj jego raport i:
- uwzględnij go w nowych analizach (np. gdy gospodarze NBA wypadają gorzej od naszych przewidywań, ostrożniej licz przewagę parkietu);
- po głównej aktualizacji sprawdź 1–3 typy, które przegrały: czy powodem były dane, których zabrakło (kontuzja, rotacja, zmęczenie), czy zwykły pech. Wniosek dopisz tu z datą tylko wtedy, gdy powtarza się w co najmniej 3 meczach. Jeden przegrany mecz to nie wniosek;
- nigdy nie podnoś szans dlatego, że coś ostatnio wchodziło, i nie układaj ryzykowniejszych kuponów, żeby odrobić stratę.

- 25.12.2026: „poniżej X pkt” w NBA i europejskiej koszykówce weszło 7 z 12 razy przy zakładanych 69%. Suma punktów myli się średnio o ok. 20 pkt, a model zakładał 17. Oba wnioski uwzględnia już `nauka.py`.
- 25.12.2026: w 17 meczach NBA gospodarze wypadli średnio o ok. 3 pkt gorzej, niż przewidywaliśmy. To za mało, żeby zmieniać model (jeden mecz przesunął tę liczbę z 5 na 3). Sprawdzaj w raporcie, czy się utrzymuje.

- 23.12.2026: wygrana i handicap tej samej drużyny zawierają się w sobie, więc na kuponie dnia koszykówki (od 25.12) może być tylko jedno z nich. Inaczej łączny kurs jest zawyżony.

- 27.12.2026, przegląd wszystkich 175 rozliczonych typów: weszło ok. 80% przy zakładanych ok. 71%, więc pojedyncze typy są dobre, a kupony przegrywały przez liczbę typów (12 kuponów dnia z 18 przegrało, z tego 7 przez jeden typ). Od 28.12 kupon dnia ma najwyżej 8 typów i z jednego meczu 2 (przy małej liczbie meczów 3).
- 27.12.2026: kupony piłkarskie brały linie i kursy z naszych szacunków, więc trafiały na nie zakłady, których Superbet nie pokazuje. Od 28.12 wszystkie kupony biorą typy tylko z pola `lm` (patrz „Prawdziwe linie”).
- 28.12.2026, po meczach z 27.12: im więcej typów, tym gorsza szansa przy tym samym kursie, bo marża (ok. 6-7% na typ) liczy się za każdym razem. Na prawdziwych kursach z 29.12: kurs 2 z 3 typów 44%, z 2 typów 47%; kurs 5 z 6 typów 14%, z 3 typów 18%; kurs 10 z 6 typów 7%, z 3 typów 9%. Na 600 zestawach meczów z dwóch sezonów krótkie kupony były lepsze przy każdym kursie (z 100 zł wracało: kurs 2 89 zamiast 88 zł, kurs 5 82 zamiast 73 zł, kurs 10 94 zamiast 85 zł), ale różnice mieszczą się w granicach przypadku. **Właściciel chce, żeby w aplikacji zostały kupony po staremu (`dayBest`), a krótkie były sprawdzane poza aplikacją: po każdym `saldo.py` uruchom `python3 -I proba.py ../index.html` i podaj mu porównanie. Aplikację zmień tylko na jego polecenie.**
- 28.12.2026: „drużyna strzeli gola” i „wygrana drużyny” z jednego meczu zawierają się w sobie, więc łączny kurs takiego kuponu jest zawyżony. Poprawione 28.12: `dayBest` nie bierze goli jednej drużyny do kuponu dnia; trzy nierozpoczęte kupony wymienione na polecenie właściciela.
- 28.12.2026: 13 meczów piłkarskich: faworyt wygrał 7 razy (zakładane 6,8), remisy 3 (zakładane 3,2), rożne, celne i kartki średnio blisko prognoz. Goli było mniej (1,15 na drużynę zamiast 1,44), ale to za mała próba, żeby zmieniać szanse. Sprawdzić po ok. 40 meczach.
- 28.12.2026, drugi przegląd kuponów z 27 i 28.12: piłka 27.12 weszło 16 z 19 różnych typów (84% przy zakładanych 77%), NBA 27.12 12 z 13, NBA 28.12 8 z 13 (62% przy 68%). Wszystkie trzy kupony piłkarskie przegrały przez 3 różne typy (remis Palace–Arsenal, celne Man United, gol Nottingham). To za mało, żeby zmieniać szanse; wszystkich kuponów dnia weszło 7 z 24 przy oczekiwanych ok. 5.
- 28.12.2026: sprawdzone na 1746 meczach pięciu lig: nasze szanse na rożne, celne strzały i kartki zgadzają się z wynikami (różnice zwykle do 3 pkt proc.), więc modelu nie zmieniaj. Czy są lepsze od kursów Superbetu, sprawdza próba poza aplikacją: **po `sb_tasiemki.py` i `wyniki.py` uruchom `python3 -I nasze.py ../index.html`**. Duża różnica między nami a kursem częściej oznacza nasz błąd niż okazję, dopóki próba nie pokaże inaczej. Do kuponów dopiero po ok. 100 rozliczonych typach i na polecenie właściciela.

## Prawdziwe linie, piłkarze i łamaki

- `sb_tasiemki.py` po pobraniu kursów uruchamia `linie.py`: wpisuje do każdej analizy `lm` (prawdziwe rynki Superbetu). Nie edytuj `lm` ręcznie. **Dlatego po napisaniu nowych analiz uruchom `sb_tasiemki.py` jeszcze raz, a dopiero potem `tasiemki.py --nowa` i `saldo.py`.** Mecz bez `lm` nie wchodzi do kuponów. Czytaj linie „UWAGA” w wyniku.
- `strzelcy.py`: celne strzały piłkarzy (ESPN, składy z całego sezonu, pamięć w `../strzelcy.json`). Typ „1+ celny strzał” wchodzi tylko, gdy piłkarz zaczyna mecze od 1. minuty, nie ma go w `inj` i nasze liczby nie są gorsze od kursu. Kto nie zagrał, liczy się jako zwrot. Przed meczem sprawdź skład.
- `lamaki.py` (zakładka Łamaki): przy każdej aktualizacji uruchom `python3 -I lamaki.py ../index.html --nowe` po `sb_tasiemki.py`. Rozlicza i dokłada łamak tylko przy dobrej okazji. Nie dodawaj ich na siłę ani do balansu. Od 28.12 bierze pod uwagę wszystkie ligi świata z oferty (bez polskich); wzór i test na 49 818 meczach są w opisie skryptu. W małych ligach Superbet daje na łamaki wyraźnie gorsze kursy (szansa razy kurs zwykle ok. 0,74, w dużych ok. 0,98), więc rzadko się łapią.

## Tasiemki (zakładka Bonus)

`sb_tasiemki.py` pobiera kursy wszystkich meczów piłki nożnej i koszykówki z publicznej oferty Superbetu (bez lig polskich). Do 28.12 układały się z nich tasiemki, dziś służą kuponom dnia i analizom; nowe tasiemki pobierają ofertę same (`buildery.py`).
Odśwież kursy przed wgraniem (dni w czasie polskim, od dziś do jutra):

```bash
python3 sb_tasiemki.py /tmp/app.html 2026-12-21 2026-12-22
```

## Pakiety na mecze (1, 3 albo 30 dni)
Klient kupuje mecze zaczynające się w wybranym czasie, a nie dostęp na godziny: `python3 -I make_client.py app.html klient.html okno:RRRR-MM-DDTGG:MM/DNI`. Z dopiskiem `/zamazane` pozostałe dni są widoczne jako terminarz, a kupony i analizy są zamazane (pod spodem wypełniacz, nie prawdziwe typy). Kolejne kody pakietów: `SZTOS_EXTRA2_PIN`/`SZTOS_EXTRA2_DO`, `SZTOS_EXTRA3_…` i następne pliki w `build.py encrypt`.
Start: od chwili zakupu albo wybrana data i godzina, najpóźniej 3 dni naprzód. Pliku nie blokuje czas. Kupon dnia jest tylko wtedy, gdy pierwszy mecz dnia zaczyna się w pakiecie.

## Strona z ofertą i płatność
`python3 -I oferta.py ../index.html` tworzy `oferta.html`, `regulamin.html` i `prywatnosc.html`; uruchamiaj przy każdej aktualizacji. Kto nie wpisał jeszcze kodu, trafia z adresu głównego na ofertę; „Mam kod” prowadzi do `./#kod`.
Dane sprzedawcy i adres serwera zamówień są w `oferta.json` (plik publiczny, bez haseł i kluczy API). Strona wysyła na serwer POST z JSON `{dni,start,email,wiek18,regulamin,kodPrzed14Dniami}` (`start`: `od razu` albo `RRRR-MM-DD`) i oczekuje `{url}` do płatności w domenie tpay.com. Serwera jeszcze nie ma; bez niego płatności nie da się włączyć. Płatność włącza `"wlaczone": true`, dopiero po zgodzie Tpay na typy sportowe, sprawdzeniu regulaminu i na wyraźne polecenie użytkownika.

## Serwer kodów (`serwer/worker.js`, `serwer.py`)
- Cloudflare Worker + D1. Uruchomienie: `serwer/INSTRUKCJA.md`. Klucze wpisuje właściciel w Cloudflare; klucz ADMIN jest w `../serwer-klucz.txt` (nigdy w repozytorium).
- Kupione kody mają 8 cyfr i sprawdza je serwer. Kody 6-cyfrowe otwiera `index.html` jak dotąd. Gdy `serwer` w `oferta.json` jest pusty, ekran kodu przyjmuje tylko 6 cyfr.
- Punkty: `/zamow` (cena liczona na serwerze, zwraca `{url}`), `/tpay` (powiadomienie; o wpłacie decyduje zapytanie do Tpay), `/stan` (powrót z płatności, `?z=id.token`), `/kod` (jedno urządzenie, 2 przeniesienia), `/admin/*`.
- Po każdej aktualizacji, gdy serwer działa: `python3 -I serwer.py wyslij ../index.html`. Kod bez płatności: `serwer.py kod DNI [data]`; pomoc klientowi: `lista`, `odblokuj KOD`, `wylacz KOD`.
- `zloz()` w Workerze ma te same zasady co `strip_window()` w `make_client.py`: zmieniaj oba naraz i porównaj wyniki.

## Śledzenie kursów, składy i Statystyki (od 28.12.2026)
- **`python3 -I kursy.py ../index.html`** przy każdej aktualizacji, po `saldo.py`, `tenis.py` i `nfl.py`: zapisuje aktualny kurs każdego naszego typu przed meczem (`../kursy/historia.json`) i blok `/*STA*/`. Najwięcej daje zapis tuż przed meczem. Wnioski dopiero po ok. 100 sprawdzonych typach.
- **`python3 -I sklady.py ../index.html`** gdy jakiś mecz zaczyna się w ciągu 100 minut: oficjalne składy Premier League, stali zawodnicy poza składem, strzelcy z kuponów, kontuzje NBA. Uwzględnij to w kuponach jeszcze nieułożonych i w opisie meczu. Postawionych kuponów nie zmieniaj.
- **`python3 -I braki.py`** przy każdej aktualizacji z meczami NBA w ciągu 36 godzin: ile punktów kosztują braki i które wiadomości są NOWE. Sam wpływ braków jest już w kursie tuż przed meczem (test w opisie pliku), więc szans z góry nie poprawiaj; sprawdź tylko, czy kurs zareagował na nową wiadomość.
- **Inne sporty (NFL, tenis i kolejne) są tylko na pełny kod** (właściciel, 28.12): przycisk, strona, blok `/*SPO*/` i kod są w `/*ADM*/`.
- W Statystykach „ile weszło” liczą się tylko kupony dnia (piłka, koszykówka, a od 30.12.2026 także NFL i tenis). Tasiemki, bonusy i łamaki nie (tasiemki mają własny przycisk).
- 28.12, 14:40: na polecenie właściciela kurs 5 NBA z 29.12 zmieniony przed meczami (wypadła wygrana Raptors, kurs wzrósł z 1,42 do 1,50). Przy 3 typach po ok. 1,68 szansa była większa niż przy 6 krótkich (17,7% i 14,6%), bo marża bierze się od każdego typu.
- **Zakładka „📊 Statystyki” jest tylko na pełny kod** (decyzja właściciela). Kod, styl i dane są w blokach `/*ADM*/`, a `make_client.py` i `make_demo.py` przerywają budowanie, gdyby zostały w innej wersji. Nie przenoś jej poza te bloki bez jego zgody.

## Wyniki na żywo (od 28.12.2026)

Aplikacja sama pobiera wyniki z ESPN (`lvPoll`, co 30 s, tylko gdy jest otwarta i trwa mecz; komputer właściciela nie jest potrzebny). Trafiają do `LV` w pamięci telefonu i **nigdy nie rozliczają kuponów, balansu ani skuteczności**: to robi tylko `FIN` przy aktualizacji (`wyniki.py`, `saldo.py`). Opis typu (`lvEl`/`lvTxt`) pokazuje „już wszedł”, gdy wynik nie może się cofnąć, a w trakcie tylko migającą czerwoną kropkę z wynikiem (właściciel nie chce napisu „na razie wchodzi”). Nowa liga w tasiemkach: dopisz ją do `LVG`, a drużynę o innej nazwie do `LVA`. Tenis nie ma wyników na żywo. **Nigdy nie pobieraj z ESPN masowo** (30.12 ok. 2000 zapytań w 2 minuty skończyło się kilkuminutową blokadą adresu, z którego korzysta też telefon właściciela). Gdy ESPN nie odpowiada, aplikacja bierze wynik, zegar, rożne i kartki z publicznej oferty Superbetu (`lvSbA`, `lvSbP`); celnych strzałów i końca meczu tam nie ma. Zegar zapisujemy słowami („1. kwarta, jeszcze 7 min”), bo „7:20” właściciel wziął za wynik. Test z 28.12: 20 wyników i 55 typów z kuponów z 27–28.12 zgodnych z oficjalnym rozliczeniem.

**Pasek szans (od 30.12.2026, pomysł właściciela):** pod każdym trwającym typem z kuponu i pod całym kuponem. Środek to szansa sprzed meczu, w prawo zielone (idzie lepiej), w lewo czerwone (gorzej), w obie strony na bieżąco. Właściciel chce, żeby lekko ruszał go już każdy pojedynczy strzał, rożny czy kosz, a nie dopiero trafiony typ, dlatego miejsce na pasku (`szX`) liczy się ze zmiany szansy względem startu. Szansę liczy `szZyw` (blok `/*SZN*/`): wynik, czas do końca, rodzaj typu; w hokeju z pustą bramką, w koszykówce z faulami w końcówce i dogrywką. Kupon to iloczyn szans typów, a typ bez danych na żywo wchodzi z szansą sprzed meczu. Gdy wynik jest starszy niż 5 minut, pasek znika. Pasek niczego nie rozlicza i nie zmienia szans ani kuponów. Tenis i ligi spoza `LVG` go nie mają.
- Po każdej zmianie w `/*SZN*/` uruchom `python3 -I zywo.py ../index.html nba nfl nhl pilka` (kilka minut, dane w `../zywo`, nic nie pobiera). Wynik z 30.12, ponad 400 tysięcy sprawdzeń: gdy pasek pokazywał ok. 65 na 100, siadało 60–72, zwykle 63–67. Z 51 kursami na żywo bez marży różnił się średnio o 3 punkty na 100.

## Przełącznik ON/OFF (od 28.12.2026, tylko pełny kod)

- W aplikacji i w rozmowie nazwy to **„Ja” (ON)** i **„Claude” (OFF)**; w kodzie i tym pliku zostały ON/OFF.
- **ON** (domyślnie) = dotychczasowa metoda: `an`, `BETS`, balans. Nie zmieniaj jej bez polecenia użytkownika.
- **OFF** = metoda, którą dobierasz sam (użytkownik: „masz wolną rękę, decydujesz ty”): opis na górze `wlasne.py`. Wygrana, gole i NBA z kursów (NBA porównana z DraftKings), rożne, celne i kartki jako średnia prognozy i kursu, a kupon tylko z typów, w których szansa × kurs ≥ 1. Są więc dni bez kuponu i użytkownik o tym wie. Blok `/*WLA*/` (`A` analizy, `B` kupony) jest wewnątrz drugiego bloku `/*ADM*/`. Funkcja `tryb(on)` podmienia dane meczów i `BETS`, więc historia, skuteczność, statystyki i balans (start 919,36 zł (tyle co Ja 28.12, na życzenie użytkownika; wcześniej 1000 zł)) liczą się osobno.
- **Przy każdej aktualizacji, po `saldo.py`, a przed `kursy.py`: `python3 -I wlasne.py ../index.html`** (i drugi raz krótko przed meczami, gdy zmienią się kontuzje). Analizy zamrażają się z początkiem meczu, kupony w chwili ułożenia. Nie usuwaj wpisów z `A` po meczu, bo z nich liczy się skuteczność.
- **Inne ligi w OFF** (`LIGI2` w `wlasne.py`, dane w `WLA.X`, wyniki w `WLA.F`): tylko mecze z typem, w którym szansa × kurs ≥ 1, najwyżej 12 na dzień, i te z ułożonych kuponów. Skrypt sam je dobiera, liczy i rozlicza z ESPN; w ON ich nie ma. Szanse na wynik i gole: średnia wielu bukmacherów z football-data, a gdy jej nie ma, Superbet z DraftKings. Nieznane nazwy drużyn dopisuj do `INNE` w `pilka.py`. Pliki football-data leżą w `../kursy/fd` (serwer blokuje szybkie pobieranie).
- **Kontuzje w OFF** (polecenie użytkownika z 28.12): najpierw `python3 -I wlasne.py ../index.html --proba` (nic nie zapisuje w aplikacji), potem `python3 -I kontuzje.py`, przeczytaj akapity i wpisz braki do `../kursy/kontuzje-off.json`, dopiero potem zwykłe `wlasne.py`. Odrzucaj typ (celne, gole, wynik) tylko wtedy, gdy braki działają przeciwko niemu. Na rożne składy nie wpływają.
- **Sprawdzanie procentów w OFF** działa samo (`WLA.P`, `WLA.K`): od 30 rozliczonych typów danego rodzaju szanse mogą tylko spaść. Podawaj wynik przy aktualizacji. Przy przegranym typie OFF pokazuje czerwoną kartkę albo kontuzję z relacji ESPN (`WLA.Z`); takich meczów nie wyłączaj ze statystyk.
- **Krótkie kupony tylko w OFF** (decyzja użytkownika): kurs 2 do 2 typów, 5 do 4, 10 do 5, z meczu jeden typ, a każdy mecz najwyżej w jednym kuponie dnia (żeby jeden pechowy mecz nie psuł wszystkich). ON układa po staremu.
- Składy wyjściowe sprawdzone na 2015 meczach: dla rożnych nic nie dają, dla celnych ok. 3%, dla goli nic pewnego, więc nie ma ich w obliczeniach.
- Podawaj użytkownikowi wyniki obu trybów obok siebie. Tryb OFF startuje 28.12.2026; wnioski dopiero po ok. 200 typach.
- Bloków `/*ADM*/` muszą zostać dokładnie 3, a `const WLA=`, `sztosTryb` i `trybbtn` nie mogą wyjść do wersji klienta (pilnują tego make_client.py i make_demo.py).

- **Kurs 2 od 29.12.2026, 22:30 (polecenie właściciela, oba tryby i zakładki NFL, Hokej, Tenis): łączny kurs kuponu dnia musi mieć co najmniej 2,10** (`K2MIN` w aplikacji, `KURSY` w `sporty.py`). Gdy się nie da, kuponu nie ma. Postawionych wcześniej nie ruszaj. Kupony meczu zostają po staremu. Jeden wyjątek za zgodą właściciela (29.12, 23:52, „wyjatkowo moze byc kurs 1,87”): kupon Claude NBA na 30.12, powyżej 220,5 pkt w Pacers – Clippers za 1,87, stawka 50 zł, dopisany ręcznie do `WLA.B`. Zasada 2,10 obowiązuje dalej, następny wyjątek tylko na jego polecenie. Drugi wyjątek (30.12, 15:37, na jego „Ułóż teraz”): kupon Claude NBA na 31.12, poniżej 217,5 pkt w Pistons – Pelicans za 2,12, stawka 50 zł. Kurs mieści się w zasadzie, ale szansa razy kurs to 0,95 i szansa 45%, więc sam skrypt by go nie ułożył. Taki kupon ma w `WLA.B` znacznik `pr:1`: `wlasne.py` pisze wtedy w pierwszym zdaniu analizy, że typ się nie opłaca, a z kuponu meczu odpadają typy, które przeczą kuponowi dnia (`w_kuponie`). Poniższy opis przedziału 1,90–2,20 jest nieaktualny, reszta zasad (liczba typów, pewność typów) obowiązuje.
- **Kurs 2 od 29.12.2026, 09:50 (właściciel, oba tryby):** kurs ma być naprawdę około 2, czyli 1,90–2,20 (nie 1,67). `dayTwo` w aplikacji: jeden typ albo dwa z różnych meczów, jak największa szansa w tym przedziale. Ja (od 10:00): 2–3 typy z różnych meczów, każdy po co najmniej 70%, a najlepiej 75–80% (`dayThree`), bez typów na jednego piłkarza; pojedynczy typ tylko, gdy meczów jest za mało; Claude: tylko przy szansie od 50%. Gdy szansa razy kurs jest poniżej 1, stawka minimalna 50 zł.

## Wspólne dni i kod na dobę (wyjątek, 30.12.2026)

Właściciel poprosił jednorazowo, żeby kupony na piłkę 30.12 i koszykówkę 31.12 były w trybie Ja takie same jak w trybie Claude. Po meczach 31.12 wszystko jest znowu osobno.
- Dni są w stałej `WSPD` w aplikacji (`{"f":[…],"b":[…]}`; puste listy wyłączają wyjątek). `tryb()` bierze wtedy mecze i analizy z `WLA` także w trybie Ja, a `make_client.py` dokłada je do zwykłych kodów.
- Kupony dnia kopiuje `wspolne.py` (sam uruchamia go `wlasne.py`), ze stawką z balansu Ja i znacznikiem `kl:1`. Rozpoczętych nie rusza. Gdy Claude nie ma kuponu, w trybie Ja zostaje dotychczasowy.
- Skrypty (`tasiemki.js` ustawia `SKRYPT`) widzą czysty tryb Ja, żeby próby i nauka się nie mieszały.
- Kod na dobę: w `kody.json` wpis z `okno`, `do` i `claude:1`. Pokazuje dokładnie to, co zakładka Claude z dni z okna: piłkę, koszykówkę i hokej, także historię od 28.12 (NFL był przez chwilę, usunięty na prośbę właściciela 30.12) (`wspolne()`, `jak_claude()` i `sporty()` w `make_client.py`). Gdy Claude nie ma kuponu dnia, jest sam komunikat, nigdy kupon z trybu Ja. Nie ma w nim balansu, statystyk, tenisa, tasiemek ani łamaków, a o godzinie `do` się zamyka. Zakładkę Claude, NFL i hokej dawaj innemu kodowi tylko na wyraźne polecenie właściciela.

## Przegląd typów z 30.12.2026 (zrobiony 31.12, na polecenie właściciela)

Kupony z 30.12: Ja 0 z 6 (NBA i piłka po 3), Claude 1 z 4 (piłka 0 z 3, te same kupony co Ja; wszedł NBA 1,87). Co było naszym błędem, a nie pechem:
- **Zaniżone celne i rożne.** Na 4309 meczach z 2026 roku celnych było stale o 3,4% więcej, niż mówiła prognoza, a rożnych tym więcej, im większy faworyt. Dlatego „poniżej” na faworytów wyglądało lepiej, niż było. Poprawione w `pilka.py` (WAGI). Typy z 30.12 na celne Arsenalu, Newcastle i Chelsea oraz rożne Brentfordu po poprawce się nie opłacają, więc by nie powstały.
- **Ten sam pomysł w trzech kuponach.** Zasada „niepewny typ najwyżej w 2 z 3 kuponów” porównywała napis, więc Orlando +9,5, +7,5 i +5,5 ją omijało (w 7 z 15 dni był taki pomysł we wszystkich trzech). Od kuponów na 2.01.2027 liczy się mecz i strona (`pomysl` w aplikacji i w `sporty.py`). To jedyna zmiana w układaniu kuponów Ja.
- **Ręczna zamiana kuponu omijała zasady.** Wymieniony 30.12 kurs 10 Claude miał Villa – Liverpool, który był już w kursie 2. `wlasne.py` wypisuje teraz UWAGA. Zamieniając kupon ręcznie, sprawdź: mecz tylko w jednym kuponie Claude i pomysł najwyżej w 2 kuponach Ja.

Co obserwować, bo próba jest mała (nic jeszcze nie zmieniać):
- po naszym typie kurs częściej rośnie, niż spada (58 do 44 na 127 typach, ze 100 zł wg kursu końcowego 94,4 zł). `kursy.py` liczy to przy każdej aktualizacji. Kupon wstępny układaj zawsze ze świeżych kursów;
- NBA „powyżej” punktów w kuponach Ja: dawaliśmy 56%, weszło 50%, a „poniżej” 57% i 67% (40 meczów). Wrócić do tego po ok. 100 typach;
- celne strzały na prawdziwych liniach (10 meczów): Superbet dokładniejszy od nas, dlatego nasze zdanie waży 1/3 (WCEL w `wlasne.py`).

Sprawdzone i odrzucone: święta nie dają więcej goli, strzałów ani rożnych (3373 mecze); inny rozrzut rożnych i celnych oraz większa waga podobnych meczów nic nie poprawiają.

## Zmiany z 31.12.2026

- **Zerowanie statystyk od 2.01.2027 (polecenie właściciela z 29.12).** W aplikacji `ZER='2027-01-02'`, `odZ()`, `odMs()` i `odB(kupon)`: od północy 2.01 zakładka Statystyki i „Weszło” przy balansie biorą tylko mecze od tego dnia, w obu trybach. Kafelki kuponów od 2.01, 10:45 znów liczą od początku (zob. „siadło X z Y” na końcu pliku). Do tego czasu widać stare liczby. Balans, historia i rozliczone kupony zostają. Skrypty (`nauka`, `wlasne`, `proba`, `nasze`, `mecze`, `nfl`, `nhl`, `tenis`, `kursy`) mają ten sam filtr, więc poprawki szans też uczą się od nowa. Starych danych nikt nie kasuje: żeby je policzyć, uruchom skrypt z wcześniejszą datą albo weź `../kopie/przed-zerowaniem-2026-12-31/`.
- **Kupon dnia w piłce zapisuje się najwcześniej 26 godzin przed pierwszym meczem dnia** (`ZAMH` w aplikacji; pilnują `saldo.py` i `wlasne.py`, oba tryby). Wcześniej jest widoczny z dopiskiem „To kupon wstępny”, nie wchodzi do balansu i może się zmieniać. Powód: analizy piszemy 2 dni wcześniej, a trenerzy mówią o składach dzień przed meczem. Koszykówka bez zmian.
- **Mecz w `M` zapisuj z pojedynczymi cudzysłowami** przy `d`, `time`, `l`, `v`, `h`, `a` (`h:'Arsenal'`). Z podwójnymi `linie.py` go nie widzi i mecz nie dostaje kursów, a kupon jest pusty.
- **Sędziowie Premier League sami:** `pilka.py` (`sedziowie`) czyta komunikaty ligi, pole `p` w `../kursy/sedziowie.json`. API: `https://api.premierleague.com/content/premierleague/TEXT/EN/?limit=100&offset=N` z nagłówkiem `Origin: https://www.premierleague.com`, filtry `&tagNames=franchise%3Areferees` i `&references=SDP_FOOTBALL_MATCH%3A<id>`; mecze kolejki: `https://sdp-prem-prod.premier-league-prod.pulselive.com/api/v1/competitions/8/seasons/2026/matchweeks/<nr>/matches`.
- **Skąd świeże kontuzje:** Premier League: FPL `bootstrap-static` i zapowiedzi Sports Mole (strona drużyny ma link do zapowiedzi 1–2 dni przed meczem, także Championship i League One; League Two zwykle nie ma). Serie A: milannews.it (też zawieszeni i sędziowie kolejki), lalaziosiamonoi.it, violanews.com. Hiszpania: marca.com/futbol/<klub>.html, mundodeportivo.com, fcbarcelona.com. as.com i kilka lokalnych gazet odrzuca automaty (403), nie obchodź tego.
- **Forma i mecze bezpośrednie z ESPN:** `soccer/all/teams/<id>/schedule?season=2026` (wszystkie rozgrywki) i `soccer/<liga>/teams/<id>/schedule?season=RRRR`; beniaminkom sprawdź też niższą ligę. `summary?event=` daje składy z ustawieniem i strzelców. Pojedyncze zapytania z przerwami.

## Zmiany z 1.01.2027

- **Mecze 2–3.01 nie rozliczyłyby się same.** Miały stadion w podwójnych cudzysłowach (`v:"…"`), a `wyniki.py` szukał pojedynczych i omijał 20 meczów bez żadnego komunikatu. Skrypt czyta teraz oba zapisy. Po dodaniu meczów sprawdź, że `wyniki.py` widzi wszystkie.
- **Nazwy drużyn:** w `wyniki.py` doszły Real Madryt i PSG, w `pilka.py` Inter, Rennes, Deportivo i Köln. Przy nowej drużynie sprawdź, czy ESPN i football-data mają tę samą nazwę.
- **Wycofany mecz w kuponie wstępnym (tenis, Noskova).** `sporty.py` brał do kuponów także mecze zapisane wcześniej, których nie ma już w ofercie. Teraz do nowych kuponów idą tylko mecze z bieżącej oferty, a wycofane znikają z listy (zostają tylko te, które są w zapisanym kuponie).
- **Imiona i rodzaje urazów tylko ze źródła.** Przy analizach na 2.01 dopisałem z pamięci kilka szczegółów, których źródło nie podawało, i trzeba było je poprawiać. Jeśli źródło podaje samo nazwisko, wpisz samo nazwisko.

### 1.01.2027, wieczór

- **Kafelki kuponów dnia mówią od razu, czy kupon wszedł** (prośba użytkownika, wszystkie sporty i oba tryby): „✅ wszedł”, „❌ nie wszedł” (czerwone), „w grze” po pierwszym gwizdku, „czeka”, gdy inne kupony tego dnia już grają, „brak”, gdy kuponu nie było. Przed meczami zostaje procent. Wynik pojawia się dopiero po wszystkich meczach danego kuponu (`kupW`, `kaf`, `dayKaf` w aplikacji, `spW` i `spKaf` dla NFL, hokeja i tenisa). Między aktualizacjami telefon liczy to sam z końcowych wyników na żywo (piłka, NBA, NFL, NHL; tenis dopiero przy aktualizacji). Balans i skuteczność dalej zmienia tylko aktualizacja.
- **Mecz przełożony, odwołany albo przerwany:** czekamy 48 godzin od planowanej godziny, potem typ liczy się jako zwrot (kurs 1,00), a reszta kuponu normalnie. Tak ma działać Superbet według meczyki.pl; samego regulaminu Superbetu nie udało się odczytać. `wyniki.py` i `wlasne.py` piszą „PRZEŁOŻONY … czeka do …”, a po 48 godzinach zapisują wynik `{"s":[0,0],"off":1}`. Takie typy nie liczą się do statystyk. Pierwszy przypadek: Colchester – Rotherham i Swindon – Crawley z 1.01.
- **Stara średnia kursów dawała fałszywe okazje.** `fixtures.csv` z football-data bywa sprzed wielu godzin. 1.01 wieczorem cały nowy kupon Claude na kurs 5 wyglądał dobrze tylko przez tę średnią (Clermont – Pau przesunęło się o 5 pkt proc.). `wlasne.py` porównuje ją teraz ze świeżymi kursami Superbetu i DraftKings razem; przy różnicy ponad 1,5 pkt proc. liczą się świeże. Typy na gole wchodziły do tej pory 12 razy na 29 zamiast spodziewanych 18, możliwe, że właśnie dlatego. Sprawdzić po kolejnych 30 typach.
- **Tenis i hokej:** `sporty.py` dopisuje do formy tenisistów wyniki z ostatnich dni z naszej aplikacji (plik z wynikami jest opóźniony), podaje datę ostatniego meczu zamiast liczby dni, a na początku roku bilans z poprzedniego sezonu. W hokeju przerwa liczy się od godziny ostatniego meczu, nie z polskich dat.

### 1.01.2027, przegląd błędów z tego dnia

- **Wynik dnia:** 57 różnych typów (Ja, Claude, tasiemki, hokej, tenis), spodziewane 35,8, weszło 35 (kosz 12 z 14, piłka 19 z 32, hokej 1 z 6, tenis 3 z 5). Faworyt z naszej analizy wygrał w 6 z 9 meczów piłki i 3 z 4 meczów NBA. Szanse były więc uczciwe, a kupony psuły pojedyncze typy.
- **Błąd: celny strzał piłkarza, który nie ma pewnego miejsca w składzie.** Thierno Barry był w kuponach Ja na 29.12 i na 1.01; oba mecze zaczął na ławce, a w 7 ostatnich występach miał celny strzał raz. Kto zaczął poprzedni mecz na ławce, następny zaczyna w ok. 53 przypadkach na 100 (722 przypadki, 4 ligi), a kto grał od początku, w ok. 82. Od teraz `strzelcy.py` bierze tylko piłkarza, który zaczął ostatni mecz drużyny i miał celny strzał w co najmniej 2 z 5 ostatnich występów. To zmiana także w trybie Ja (Claude nie bierze typów na piłkarzy); właściciel dostał o niej informację i na słowo „cofnij” wraca po staremu.
- **Błąd: za wysokie szanse na celny strzał piłkarza.** Na 931 występach z szansą od 50% mówiliśmy 55, 64 i 76 na 100, a wchodziło 51, 58 i 72, bo stały zawodnik czasem siada na ławce. Średnia jest teraz mnożona przez 0,9 (`ZM`); po obu poprawkach 54, 64 i 76 wobec 53, 62 i 77.
- **Słaby punkt: dzień z jednym meczem w trybie Ja.** Wszystkie trzy kupony na 1.01 były z Leeds – Everton, a kurs 2 był jednym typem z szansą 42 na 100 (poniżej 3,5 kartki; czwarta kartka padła w 90. minucie). Z jednego meczu nie da się ułożyć 2–3 pewniejszych typów, więc lepiej wtedy nie grać. Właściciel dostał pytanie, czy odpuszczać takie dni; bez jego „tak” nie zmieniaj. Następny taki dzień: 4.01 (Betis – Alavés).
- **Sprawdzone i odrzucone podejrzenia** (nie wracać do nich bez nowych danych): rezerwowy bramkarz w NHL (faworyt z kursem na 60% wygrywa w 61% także wtedy, 586 meczów; kurs już to uwzględnia), „mecz w dwóch setach” przy wyrównanych rywalach (60% dla każdego faworyta od 50 do 65%, ponad 12 tys. meczów), faworyt w tenisie z mało znanym rywalem (kursy 70%, wygrywał w 72%, 1048 meczów), zawyżone „poniżej” w hokeju (ostatnie 24 mecze miały dużo goli, ale z całego sezonu wychodzi tyle, ile mówimy).
- **Kafelki w panelu użytkownika:** pod wynikiem stoi „67% · 2 z 3”, osobno dla każdego kursu, w piłce, koszu, NFL, hokeju i tenisie; na kafelkach kuponu meczu „22 z 27”. Wszystko siedzi w bloku ADM (`ileZ`, `mpA`, `spIz`), w wersjach dla innych kodów zostało po staremu. Napis „Zobacz kupon meczu” na karcie meczu i przeskok prosto do kuponu były tylko przez jeden wieczór: 2.01 właściciel kazał je cofnąć, bo nie widział analiz. Karta ma mówić „Zobacz analizę”, a mecz otwierać się od góry. W hokeju, NFL i tenisie procent na kafelku to odtąd skuteczność, a nie szansa kuponu; szansa jest w otwartym kuponie.

**2.01.2027, 10:00, pierwsza aktualizacja po zerowaniu:** liczniki ruszyły od zera, balans i historia zostały. Ostatni stan starych liczników (kurs 2, 5, 10): Ja piłka 1 z 7, 1 z 7, 0 z 7; Ja koszykówka 8 z 12, 5 z 12, 2 z 12; Claude piłka 2 z 3, 0 z 3, 0 z 1; Claude koszykówka 3 z 3; hokej 2 z 3, 2 z 3, 0 z 2; tenis 0 z 1, 1 z 1. Kopia: `kopie/przed-zerowaniem-2027-01-02-po-wszystkich/`. (Te stany liczników na kafelkach wróciły jeszcze tego samego dnia, wpis niżej).
Ja, NBA 2.01: kurs 2 wszedł, kurs 5 i 10 przegrały każdy przez jeden typ na sumę punktów (214 przy linii 216,5 i 223 przy linii 218,5).

**2.01.2027, 10:45, „siadło X z Y” na kafelkach:** po zerowaniu właściciel zobaczył wszędzie „0 z 0”, także w dniach z grudnia, i uznał to za awarię. Jego zasada: kafelek danego dnia mówi, ile kuponów z tym kursem weszło w dniach PRZED tym dniem. Weszły kupony z 30 i 31.12, więc 1.01 stoi „siadło 2 z 2”; kupon z 1.01 dolicza się dopiero od 2.01 („3 z 3” albo „2 z 3”). Grudzień liczy się dalej, bez zerowania. Tak samo procent obok, kupony meczu, NFL, hokej i tenis, w obu trybach.
- Kod (blok ADM): `skN(id,t)` liczy dla wybranego dnia `sel` albo otwartego meczu, `dzW` bierze wynik kuponu tak samo jak napis „wszedł / nie wszedł”, więc kupon dolicza się zaraz po swoim ostatnim meczu, a nie po całym dniu; `SK.x` to lista kuponów meczu z datą, `spSk(g,t,d)` robi to samo w NFL, hokeju i tenisie. Gdy wcześniej nie było takiego kuponu, stoi „jeszcze nie było”, nigdy „0 z 0”. Wersje dla innych kodów mają po staremu sam procent.
- Zerowanie z 29.12 zostało w zakładce Statystyki i przy „Weszło” w balansie, bo tego właściciel nie cofnął.
- Test po każdej zmianie kafelków: `python3 ../narzedzia/testsiadlo.py` (z folderu `github/`), ma wypisać „BŁĘDY: 0”. Sprawdza dzień po dniu, czy licznik rośnie dokładnie o kupon z poprzedniego dnia.

**2.01.2027, 11:30, kosz w trybie Claude na 3.01:** właściciel pytał o kupon w tej zakładce (napisał „3 grudnia”, chodzi o 3 stycznia). Zasada trybu Claude (kurs 2 tylko przy szansie od 45%, `dayTwo`) nie dała kuponu na 1, 2 i 3.01, bo w NBA żaden typ nie miał kursu lepszego niż szansa. Dodany ręcznie, poza progiem: Minnesota najwyżej −6, Brooklyn najwyżej −15, Suns – Kings powyżej 211,5 pkt, razem 2,11 i szansa 40%, stawka 50 zł. Wybrany z wszystkich linii Superbetu: szansa z kursów prawie najwyższa z możliwych (rekord 42,6%), a w sezonie te linie wchodziły w 55 z 69, 55 z 68 i 57 z 66 meczów obu drużyn. Pominięte mecze Dallas, Utah i Bostonu, bo nie podały jeszcze składu. Przy rozliczeniu ocenić tak samo jak inne kupony.
