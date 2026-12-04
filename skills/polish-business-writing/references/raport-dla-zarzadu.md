# Raport i prezentacja dla zarządu — wzorzec (badanie 4.12)

Wzorzec dla raportu lub strony dla zarządu o wyborze, wdrożeniu lub pokryciu funkcjonalnym systemu ERP. Powstał z przeglądu publikacji doradców (EY, KPMG, Deloitte, Panorama Consulting) i polskich opisów przedmiotu zamówienia na ERP; źródła i ograniczenia na końcu. Zasada nadrzędna: dokument jest opracowaniem doradczym, a nie relacją z prac; czytelnik podejmuje decyzję, a tekst ją umożliwia.

## 1. Struktura raportu

Kolejność typowa dla analizy przedwdrożeniowej i raportu z wyboru ERP. Nagłówki rzeczowe, jeden rozdział, jedna sprawa.

1. **Streszczenie dla zarządu** (do jednej strony): przedmiot opracowania, główny wniosek, rekomendacja, wymagane decyzje i terminy. Czytelnik, który przeczyta tylko ten rozdział, ma znać cały wynik.
2. **Cel i zakres opracowania**: co jest oceniane, czego opracowanie nie obejmuje, podstawa (wywiady, dokumentacja, próby w systemie), data stanu.
3. **Stan obecny (as-is)**: systemy, procesy, użytkownicy, wolumeny. Liczby zamiast przymiotników.
4. **Założenia i kryteria oceny**: wymagania krytyczne, ważne i pożądane; sposób klasyfikacji pokrycia (rozdz. 3 niżej).
5. **Zakres funkcjonalny w podziale na obszary**: dla każdego obszaru stan obecny, pokrycie w nowym systemie, luki, sposób ich zamknięcia.
6. **Rekomendacja i warianty**: warianty z oceną zalet, wad, kosztu i ryzyka; wskazanie wariantu zalecanego z uzasadnieniem.
7. **Ryzyka i sposoby ograniczania**: rejestr (opis, prawdopodobieństwo, wpływ, działanie, odpowiedzialny).
8. **Harmonogram i etapy**: kamienie milowe, zależności, termin przełączenia.
9. **Koszty i korzyści**: koszt jednorazowy, koszt roczny, horyzont (zwykle pięć lat, całkowity koszt posiadania), korzyści mierzalne i niemierzalne.
10. **Decyzje do podjęcia**: numerowana lista; przy każdej: treść, termin, skutek braku decyzji.
11. **Załączniki**: szczegółowe zestawienia, słownik pojęć, źródła, dokumentacja producenta.

Dla zwięzłej prezentacji (strona lub slajdy): rozdziały 1, 5 (w postaci tabeli pokrycia), 6, 7, 8, 10; reszta w załącznikach.

## 2. Rejestr językowy: lista kontrolna

Rejestr: formalny, bezosobowy, rzeczowy, jak w opracowaniach doradczych (EY pisze „należy”, „warto rozważyć”, „decyzja powinna być poprzedzona analizą”; opisy przedmiotu zamówienia: „zakres obejmuje”, „wykonawca realizuje”).

Rób:
- [ ] Formy bezosobowe i rzeczownikowe: „rekomenduje się”, „zakres obejmuje”, „zaleca się”, „należy”, „przewiduje się”, „wymaga decyzji”.
- [ ] Teza na początku akapitu, uzasadnienie po niej; jedno twierdzenie w zdaniu.
- [ ] Jedno pojęcie, jedna nazwa w całym dokumencie (słownik na początku załącznika). Nie „obszar”, „część”, „dział” i „moduł” zamiennie.
- [ ] Liczby, daty i zakresy zamiast ocen („37 z 39 kroków”, nie „prawie wszystko”). Przy szacunkach: podstawa i niepewność.
- [ ] Stan w jednej, stałej skali (rozdz. 3); status odnosi się do funkcji, nie do pracy zespołu.
- [ ] Ryzyko wraz z działaniem ograniczającym i właścicielem; decyzję wraz z terminem.
- [ ] Nazwa własna produktu raz w pełnym brzmieniu, potem skrót ustalony na początku.

Nie rób:
- [ ] Zwrotów do czytelnika i zaimków osobowych: „my”, „nasz”, „nam”, „widzimy”, „wiemy”, „napiszemy” (pierwsza i druga osoba).
- [ ] Mowy potocznej i obrazowej: „dobudowaliśmy”, „czeka na”, „zostaje”, „działa bez błędów”, „nikt tego nie zdecydował”.
- [ ] Narracji o pracy zespołu („jest w przygotowaniu”, „jest w sprawdzaniu”, „czeka na wydanie”): raport opisuje stan i kierunek, nie plan sprintu.
- [ ] Stopniowania bez miary: „bardzo”, „ponad połowa” bez podstawy, „kilkanaście”, „kilkadziesiąt”, „w większości”.
- [ ] Skrótów myślowych i żargonu wewnętrznego („produkcja” w znaczeniu środowiska, „próba”, „gałąź”, „wdrożenie” w trzech znaczeniach).
- [ ] Wykrzykników, pytań retorycznych, równoważników bez orzeczenia w tekście ciągłym (poza tabelą).
- [ ] Zdań z „na razie”, „jeszcze”, „już” jako jedynym nośnikiem informacji: podać stan lub datę.

## 3. Słownictwo pokrycia funkcjonalnego (fit-gap)

W publikacjach doradczych wynik analizy luk jest klasyfikowany stałą, krótką skalą, a luki dodatkowo wagą wpływu (niski, umiarkowany, duży, warunkowy). Dla Odoo rekomenduje się skalę czteropunktową plus kategorię zakresu:

| Kategoria | Znaczenie | Zastępuje (do uniknięcia) |
|---|---|---|
| **Standard** | Funkcja dostępna w oprogramowaniu bez ustawień wykraczających poza parametryzację podstawową. | „działa”, „Odoo robi to samo” |
| **Konfiguracja** | Funkcja dostępna po włączeniu i ustawieniu (w tym w płatnej edycji objętej licencją), bez programowania. | „do włączenia” |
| **Rozszerzenie** | Funkcja wymaga dodatkowego oprogramowania napisanego na zamówienie lub zakupionej aplikacji zewnętrznej; wskazać zakres i pracochłonność. | „dobudowaliśmy”, „do zbudowania” |
| **Poza zakresem** | Funkcja świadomie pozostaje w innym systemie lub u innego wykonawcy; wskazać system i powód. | „zostaje poza Odoo” |

Dodatkowo, osobno od kategorii, **stan realizacji**: *uruchomione*, *skonfigurowane, do uruchomienia (data)*, *w realizacji*, *planowane*, *do decyzji*. Pokrycie (kategoria) i stan realizacji to dwie osie; nie łączyć ich w jednej etykiecie.

Terminy pomocnicze: luka funkcjonalna; wymaganie krytyczne / ważne / pożądane; pokrycie wymagań (w %, ze wskazaniem mianownika); parametryzacja; dostosowanie; integracja; migracja danych; przełączenie (uruchomienie produkcyjne); okres równoległej pracy; całkowity koszt posiadania (TCO); rejestr ryzyk; kamień milowy.

## 4. Typowe wizualizacje

- Tabela pokrycia: wiersz = obszar, kolumny = Standard / Konfiguracja / Rozszerzenie / Poza zakresem (liczba wymagań lub procent z mianownikiem), z komentarzem o lukach.
- Pasek skumulowany pokrycia na obszar (te same cztery kategorie, stała paleta, legenda).
- Mapa procesów (łańcuch wartości) z kolorem kategorii.
- Macierz ryzyk (prawdopodobieństwo × wpływ) lub zwykła tabela rejestru.
- Oś czasu / wykres Gantta z kamieniami milowymi i terminem przełączenia.
- Porównanie wariantów w tabeli kryteriów (koszt, ryzyko, czas, zgodność z przepisami), wariant zalecany wyróżniony.
- Wykres kosztów w horyzoncie pięcioletnim (jednorazowe i roczne).

Każdy rysunek i tabela mają numer i podpis; kolor nigdy nie jest jedynym nośnikiem znaczenia.

## 5. Przykłady z naszej strony „Czy Odoo pokryje całą firmę?” (przed → po)

Źródło: `scripts/atlas_pokrycie_dane.py` (strona `docs/atlas/czy-odoo-pokryje-optiguard.html`), stan z 4.12.

| # | Przed | Po | Zasada |
|---|---|---|---|
| 1 | „Odoo robi to samo bez naszego kodu i firma już może z tego korzystać.” | „Funkcja dostępna w standardzie systemu i uruchomiona w środowisku produkcyjnym.” | bez „my”, definicja bezosobowa |
| 2 | „Odoo tego nie miało; napisaliśmy własny dodatek, który działa albo jest w sprawdzaniu.” | „Funkcja nieobecna w standardzie; zrealizowano rozszerzenie na zamówienie (uruchomione lub w fazie testów akceptacyjnych).” | rozszerzenie zamiast „dobudowaliśmy” |
| 3 | „Jeszcze nikt tego nie zbudował; wiemy, co trzeba zrobić.” | „Rozszerzenie zdefiniowane, niezrealizowane.” | stan zamiast narracji |
| 4 | „Zostaje poza Odoo: świadomie zostaje w innym programie albo u innego wykonawcy.” | „Poza zakresem: funkcja pozostaje w wyodrębnionym systemie lub u zewnętrznego wykonawcy.” | kategoria stała |
| 5 | „Ponad połowa funkcji już działa.” | „Uruchomiono 6 z 10 funkcji obszaru (60%).” | liczba i mianownik |
| 6 | „Zgoda na cenę poniżej ceny referencyjnej to na razie nasza blokada (docelowo zatwierdzenia Odoo).” | „Zatwierdzanie cen poniżej ceny referencyjnej realizuje obecnie rozszerzenie blokujące; docelowo przewiduje się standardowy mechanizm zatwierdzeń.” | „na razie” → stan i kierunek |
| 7 | „Jak to rozwiązać, opisuje następna część.” | „Warianty rozwiązania przedstawiono w rozdziale 6.” | odesłanie rzeczowe |
| 8 | „Do rozstrzygnięcia: czy BookStack zostaje, czy artykuły przechodzą do Odoo. Dziś nikt tego nie zdecydował.” | „Do decyzji zarządu: pozostawienie bazy wiedzy BookStack albo migracja artykułów do modułu Wiedza.” | decyzja bez „nikt nie zdecydował” |
| 9 | „Odoo nie liczy polskich płac (ZUS, PIT, PPK, chorobowe, umowy cywilne).” | „Standardowa edycja systemu nie obejmuje naliczania wynagrodzeń według prawa polskiego (składki ZUS, zaliczki PIT, PPK, zasiłek chorobowy, umowy cywilnoprawne).” | pełne terminy, pełne zdanie |
| 10 | „Zbliża się termin odnowienia tokenu (9 grudnia); alarm przed wygaśnięciem jest w budowie.” | „Ważność tokenu dostępu do KSeF upływa 9 grudnia; mechanizm ostrzegania przed wygaśnięciem jest w realizacji.” | data jako fakt, „w realizacji” |
| 11 | „To najmniej rozpoznany obszar: proces nie jest jeszcze przeglądany krok po kroku z użytkownikami.” | „Obszar o najniższym stopniu rozpoznania; analiza procesu z użytkownikami nie została przeprowadzona.” | stan, nie postęp |
| 12 | „Dokument zrobiony tylko w Odoo nie trafia do Graffiti.” | „Dokument wystawiony wyłącznie w Odoo nie jest przekazywany do Graffiti.” | „zrobiony” → „wystawiony” |

Uwaga: zdania po przepisaniu wymagają weryfikacji faktów u autora strony; przykłady ilustrują rejestr, nie treść.

## 6. Źródła i ograniczenia

Czytane 4.12.2026. Wykorzystano wzorce struktury i rejestru; treść nie jest kopiowana.

- EY Polska, „System ERP: co warto wiedzieć przed wdrożeniem” (gotowość, wymagania krytyczne/ważne/pożądane, TCO ok. pięć lat, formy bezosobowe): https://www.ey.com/pl_pl/insights/digital-first/system-erp-co-warto-wiedziec-przed-wdrozeniem
- KPMG Polska, doradztwo w projektach ERP (analiza procesów i wymagań, kryteria oceny ofert, plan wdrożenia): https://kpmg.com/pl/pl/uslugi/doradztwo-technologiczne/doradztwo-w-projektach-erp.html
- EY Polska, wybór systemu ERP i dostawcy: https://www.ey.com/pl_pl/insights/digital-first/jak-wybrac-system-erp-kluczowe-aspekty-wyboru-systemu-i-jego-dostawcy
- Deloitte, ERP planning and vendor selection criteria (zgodność funkcjonalna nie jest jedynym kryterium; architektura, rozszerzalność, zgodność regulacyjna, TCO): https://www.deloitte.com/us/en/insights/topics/strategy/erp-planning-and-vendor-selection-criteria.html
- Panorama Consulting, „Before You Rip and Replace: What an ERP Assessment Can Reveal” (luka konfiguracyjna a ograniczenie platformy; business case z pełnym kosztem cyklu życia): https://panorama-consulting.com/?p=269629 oraz 2017 ERP Report: https://www.panorama-consulting.com/wp-content/uploads/2017/07/2017-ERP-Report.pdf
- Analiza luk ERP, wagi luk i struktura raportu (podsumowanie i gotowość, przejrzane obszary, luki, zalecenia, następne kroki): https://sgsystemsglobal.com/pl/?p=273356
- Elementy analizy przedwdrożeniowej (zakres funkcjonalny, analiza potrzeb, analiza ryzyka): https://yadda.icm.edu.pl/baztech/element/bwmeta1.element.baztech-5c131fae-314f-4644-bba9-13e256a18e6a/c/ZNPKosz_2013_5_12.pdf oraz https://www.benchmark.pl/uchwycic-stan-i-cele-przedsiebiorstwa-7263096794759745a
- Polskie opisy przedmiotu zamówienia na ERP (etapy, analiza przedwdrożeniowa jako produkt, rejestr „zakres obejmuje”): Zarząd Dróg Miejskich w Krakowie, https://zdmk.krakow.pl/wp-content/uploads/2022/10/Zał.-08-OPZ.pdf (nie udało się odczytać treści automatycznie; użyto tylko tytułu i opisu wyszukiwarki); Urząd Zamówień Publicznych, poradnik dla postępowań na systemy informatyczne (czerwiec 2020).

Ograniczenia: nie znaleziono publicznego pełnego raportu Big4 ani polskiego studium wykonalności ERP z gotową strukturą; PwC, BCC, Comarch, Asseco, Sygnity, IT Integra nie zweryfikowano. Struktura w rozdz. 1 jest syntezą źródeł powyżej, nie cytatem. Kategorie Standard / Konfiguracja / Rozszerzenie / Poza zakresem są rekomendacją na podstawie tych źródeł; żaden z nich nie podaje tej dokładnej czteropunktowej skali. Wersja angielska raportów Panorama (ERP Report) opisuje przede wszystkim statystyki projektów, nie szablon dokumentu.
