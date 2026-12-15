# Instrukcje dla Claude Code – projekt profit

Ten plik jest śledzony przez git i wypychany na GitHub (m3rsky/profit), żeby
praca nad projektem mogła być kontynuowana z dowolnego komputera z tym samym
kontekstem. Aktualizuj go, gdy pojawiają się nowe trwałe ustalenia dotyczące
sposobu pracy, architektury projektu lub deployu.

## Styl pracy

### 1. Rozpoznanie
Przed jakąkolwiek zmianą przeanalizuj odpowiednie pliki projektu.
Zrozum strukturę, zależności i istniejący kod.

### 2. Propozycje rozwiązania
Przedstaw wypunktowaną listę propozycji z krótkim opisem każdej.
Poczekaj na wybór użytkownika (chyba że zadanie jest jednoznaczne).

### 3. Po każdej zmianie
Wypisz:
- **Listę zmian** - co zostało zmienione i dlaczego
- **Listę zmienionych plików** - pełne ścieżki do każdego zmodyfikowanego pliku

### 4. Preferencje komunikacji
- Nie używać myślnika "—" (em dash) w żadnych tekstach dla użytkownika (czacie,
  dokumentacji, komentarzach do commitów). Zamiast tego przecinek, nawias albo
  osobne zdanie.

---

## Workflow commitów

Każda zmiana w kodzie przechodzi przez następujące kroki:

1. Wprowadź zmiany w kodzie
2. Uruchom testy lokalnie: `.\venv\Scripts\python.exe -m pytest tests/ -v`
3. Przedstaw wyniki testów i poczekaj na **akceptację użytkownika**
4. Po akceptacji: `git add` + `git commit`
5. `git push` na gałąź, na której powstała zmiana (patrz niżej)
6. Poczekaj na **potwierdzenie użytkownika**
7. Dopiero wtedy uznaj zadanie za zakończone

Nigdy nie commituj ani nie pushuj bez akceptacji użytkownika.

### Gałęzie

- **Push na `main` wdraża się automatycznie na produkcję.** Merge do `main` i push na `main` tylko za wyraźną zgodą użytkownika.
- Przed commitem i pushem sprawdź bieżącą gałąź (`git branch --show-current`).

---

## Zakończenie pracy

Gdy użytkownik napisze **ZAKOŃCZENIE PRACY**, wygeneruj krótki komentarz (1-3 zdania) do ewidencji czasu pracy.

Komentarz ma:
- być po polsku
- opisywać konkretnie co było robione w tej sesji
- nadawać się do wklejenia w pole "Opis wykonanej pracy" w aplikacji ewidencji
- zaczynać się od czasownika (np. "Dodano", "Naprawiono", "Zaimplementowano", "Skonfigurowano")
- nie zawierać szczegółów technicznych - tylko zrozumiały opis dla pracodawcy

Przykład formatu:
> Dodano obsługę drugiego gatunku stali nierdzewnej INOX 316 w module wycen. Zaimplementowano widoczność selektora gatunku tylko dla szaf PSH INOX. Wdrożono zmiany na serwer produkcyjny.

---

## Informacje o projekcie

- **Stack:** Python 3.14 (lokalnie, `venv`), Flask 3.0.3, Flask-SQLAlchemy 3.1.1, Flask-Login, Flask-WTF, SQLite. Pełna lista w `requirements.txt`.
- **Wygląd interfejsu:** `DESIGN.md` (kolory, pismo, przyciski, formularze, telefon, teksty). Przeczytaj przed zmianą wyglądu.
- **Biblioteki przeglądarki** (od 2026-11-27) są w `static/vendor/` (html5-qrcode 2.3.8, bootstrap-icons 1.11.3, chart.js 4.4.4, sortablejs 1.15.6, pdfjs-dist 4.10.38, z plikami licencji; podgląd 3D ma własne w `static/podglad3d/lib/`). Nie podłączaj CDN, pilnuje tego `tests/test_biblioteki_lokalne.py`. Przy aktualizacji pobierz paczkę z rejestru npm, sprawdź sumę sha512 i podbij `CACHE_VERSION` w `static/sw.js`.
- **Standard wyglądu list:** `STANDARD_LIST.md`. Każda nowa lista i każda zmiana wyglądu listy (pulpit, Kontrola Końcowa, Kontrola etapowa i kolejne) ma trzymać się tego standardu (znaczniki `.rs*`, bez powielania statusu), a zmianę trzeba dopisać do sekcji "Historia zmian" w tym pliku.
- **Testy:** `.\venv\Scripts\python.exe -m pytest tests/ -v`, wszystkie muszą przejść (trwa kilka minut). Testy w przeglądarce (Playwright) są pomijane bez Chromium. Współdzielone fixture'y są w `tests/conftest.py`.
- **Uruchomienie lokalne:** `.\venv\Scripts\python.exe app.py` → http://127.0.0.1:5000
- **Pre-commit hook:** automatycznie uruchamia testy przed każdym commitem
- **Migracje schematu:** wszystkie realizowane przez `_migrate_schema()` w `app.py` - bez Alembic. Nowe kolumny dodawane jako `ALTER TABLE ... ADD COLUMN ...`.
- **Dokumentacja techniczna w repo:** `API_STREAMSOFT.md`, `DOKUMENTACJA_SYSTEMU.md`, `HISTORIA_ZMIAN.md`, `KOSZTORYSY_DOKUMENTACJA.md`, `DESIGN.md`, `DOKUMENTACJA_KONTROLA_JAKOSCI.md`, `PROCEDURA_NIEZGODNOSCI_NG.md`, `tools/README_bulk_checklist_entry.md`.

---

## Moduł KOSZTORYSY - zrealizowane funkcje

### Materiały i ceny
- `DC01` - blacha z malowaniem
- `DX51` - blacha ocynkowana, bez malowania
- `INOX304` - stal nierdzewna 304, mnożnik robocizny ×1.4 (`inox_labor_factor`)
- `INOX316` - stal nierdzewna 316, mnożnik robocizny ×1.6 (`inox316_labor_factor`), cena 25 PLN/kg (`inox316`)
- Ceny materiałów i stawki robocizny: tabela `kosztorys_prices` (seeded przez `_seed_kosztorys()`)

### Wybór gatunku INOX
- Pole `inox_grade` w modelu `QuoteConfig` (`'304'` lub `'316'`, domyślnie `'304'`)
- Selektor 304/316 widoczny **tylko** gdy wybrany typ szafy zawiera "INOX" w nazwie
- Obsługa w: `new.html`, `edit.html`, `kreator.html` (JS show/hide po zmianie selecta)
- Migracja schematu: `ALTER TABLE quote_configs ADD COLUMN inox_grade VARCHAR(4) DEFAULT '304'`

### Osprzęt - ilości ręczne
Wcześniej hardkodowane ilości zastąpiono polami formularza. Pozycja pojawia się w wycenie tylko gdy qty > 0.

| Pole modelu     | Opis                        |
|-----------------|-----------------------------|
| `stud_m6_qty`   | Trzpień wstrzeliwany M6     |
| `nut_m8_qty`    | Nakrętka z podkładką M8     |
| `hinge_qty`     | Zawiasy                     |
| `screw_cap_qty` | Komplet śrub do kap         |
| `plug_qty`      | Zaślepki otworów            |

### Formuła zyskowności
```
zyskowność = (price_bonus - cost_total) / price_bonus * 100
```
gdzie `price_bonus` = cena po rabacie powiększona o bonus procentowy.

---

## Ustawienia produkcji (`/ustawienia-produkcji`)

Pakiet `ustawienia/` (blueprint `ustawienia_bp`, szablony `templates/ustawienia/`, dostęp przez moduł `ustawienia`).

- **Działy i pracownicy** (`ProductionDepartment`, `DepartmentEmployee`): używane też w QAR (osoba odpowiedzialna), Liście produkcyjnej (działy pracowników) i Porannym Briefingu. Pracownika z raportami QAR nie da się usunąć, tylko dezaktywować. Plakietki pracowników działów to QR `PSH-DEP:<token>` (inny przedrostek niż `PSH-EMP:` z Listy produkcyjnej), "Nowy kod" unieważnia plakietkę (`ustawienia/people.py`, tam też przenoszenie do innego działu).
- Tabele po wyłączonych zakładkach (`production_stages`, `machines`, `buffers`, `routing_templates`, `product_templates` i pokrewne) zostają w bazie.
- Testy: `tests/test_ustawienia.py`.

## Menu

Jeden wspólny sidebar, pozycje wg `can('moduł')`. Nazwa w menu "Kontrola etapowa" to moduł `/kontrola`. Administrator i Kontroler mogą przestawiać menu przeciąganiem (`static/js/nav-sort.js`), kolejność zapisuje się na koncie (`User.menu_order`, klucze `NAV_DEFAULT` w `app.py`, `POST /menu/kolejnosc`). Kosztorysy są ukryte w menu, strony działają po adresie. Testy: `tests/test_menu.py`.

## Usunięte moduły

Zamówienia (wraz z `/api/v1/orders`), role Monter i Zamawiający, Zadania QA, dawna Kontrola międzyetapowa (`/spawalnia`), Marszruty i śledzenie produkcji (`/kontrolaprodukcji`) zostały usunięte. Nie przywracaj ich bez prośby użytkownika. Szczegóły, kasowane tabele i migracje opisuje `HISTORIA_ZMIAN.md`. `tools/bulk_checklist_entry.py` korzysta z usuniętego `/api/v1/orders` i wymaga przeróbki (odłożone). Testy: `tests/test_removed_modules.py`.

---

## Role i uprawnienia (od 2026-10-23)

- **Role:** Superuser (flaga `User.is_superadmin`, jedno konto Marek, rola w bazie `administrator`), Administrator, Operator, Konstruktor, Kontroler, Technolog (`models.ROLES`). Stare nazwy (`admin`, `planowanie`, `produkcja`, `order`) migrują przy starcie (`_migrate_roles`) i są rozpoznawane przez `LEGACY_ROLES`.
- **Macierz rola x moduł:** tabela `role_permissions`, edytuje ją tylko superuser w `/admin/users/uprawnienia`. Moduły w `models.MODULES`, domyślne uprawnienia w `DEFAULT_PERMISSIONS` (odpowiadają dawnemu dostępowi, Technolog ma tylko Dashboard, Operator Kontrolę etapową i Stanowisko). Superuser ma zawsze wszystko.
- **Egzekwowanie:** `before_request` `_enforce_module_access` mapuje endpointy na moduły (`_module_for_endpoint`), brak dostępu to 403. Menu (jeden wspólny sidebar dla wszystkich ról) pokazuje pozycje wg `can('moduł')`. Dashboard bez dostępu przekierowuje na pierwszy dozwolony moduł (`_first_allowed_url`).
- **Akcje wewnątrz modułów** (usuwanie, edycja cudzych rekordów) nadal wynikają z `is_admin`, `is_kontroler`, `is_konstruktor` (modele `User`). `is_admin` to Administrator i Superuser.
- **Uprawnienia szczegółowe i per użytkownik (od 2026-11-03):** akcje wewnątrz modułu to klucze `moduł.akcja` w `models.ACTIONS` (Kontrola Końcowa: `view_all`, `edit`, `reopen`, `unlock`, `delete`; Kontrola etapowa: `control`, `done`, `reopen`, `delete`, `points`; QAR: `view_all`, `edit_all`, `edit_closed`, `reopen`, `delete`, `stats`, `categories`; Lista produkcyjna: `import`, `all_sheets`; Dokumentacja: `manage_all`; KJ Prestiż: `control`, `admin`; Statystyki: `briefing`), zapisywane w tej samej macierzy `role_permissions` (wiersze pod modułem w `/admin/users/uprawnienia`). Wyjątki dla jednej osoby w tabeli `user_permissions` (`UserPermission`), edytowane przez superusera w `/admin/users/<id>/uprawnienia` (Z roli / Zezwól / Zabroń, dotyczy modułów i akcji). Kolejność: superuser, wyjątek na koncie, rola. Sprawdzanie: `user.can('moduł.akcja')`, `can(...)` w szablonach, dekorator `permission_required(klucz)`. Szablony, Dziennik, Statystyki i Ustawienia produkcji mają tylko dostęp modułowy (dawne dodatkowe sprawdzanie roli usunięte). Nowy moduł z akcjami: dopisać do `ACTIONS` i `DEFAULT_PERMISSIONS`. Flagi `is_admin`/`is_kontroler` zostają tylko tam, gdzie chodzi o tożsamość roli (np. operator widzi tylko zakończone kontrole).
- Nowy moduł trzeba dopisać do `MODULES`, `DEFAULT_PERMISSIONS`, mapowania endpointów i menu w `base.html`.
- Testy: `tests/test_roles.py`.

---

## Moduł "Kontrola zamówień" (`/kontrola`)

Dodany 2026-10-14. Kontrola zamówienia po stałych, edytowalnych punktach (zamiast szablonów jak w "Raportach QA"). Kontroler skanuje ten sam kod QR co kontrola końcowa (pola `p`,`c`,`o`,`q`, wymagane `o`), ocenia punkty OK/NG i kończy kontrolę. Zakończone zamówienia widzi rola **Operator** (linia produkcyjna).

- **Kod:** pakiet `kontrola/` (blueprint `kontrola_bp`), szablony w `templates/kontrola/`. Modele (models.py): `ControlPoint`, `ControlRecord`, `ControlResult`. Tabele tworzy `db.create_all()`, bez `ALTER`.
- **Punkty:** jedna wspólna lista, edytuje ją tylko admin w `/kontrola/points` (dodaj, edytuj, kolejność, aktywny, usuń). Wynik ma kopię tytułu punktu, więc edycja listy nie zmienia historii. Bez punktów nie da się rozpocząć kontroli (lista startuje pusta, admin musi ją uzupełnić).
- **Cykl:** kontrola wstępna (`round=1`) -> koniec kontroli (wymaga oceny wszystkich punktów) -> operator klika "Wykonane" -> powstaje kontrola sprawdzająca (`round=2`, `previous_id`) przypisana do tego samego kontrolera. Stany (`ControlRecord.state`): `in_control`, `to_do`, `recheck`, `closed`. Kontrola jest identyfikowana parą ZO + produkt (`p`, porównanie bez wielkości liter i nadmiarowych spacji), bo pod jednym ZO bywa kilka produktów. Powtórny skan tej samej pary otwiera najnowszy etap zamiast tworzyć nowy, a inny produkt z tym samym ZO tworzy osobną kontrolę. Lista: tabela na komputerze (od 900 px), karty na telefonie.
- **NG:** każdy punkt NG tworzy raport QAR (raz, `qar_report_id`), bez blokowania zamówienia. Zakończenie kontroli wstępnej wysyła alert do operatorów, "Wykonane" wysyła alert do adminów i kontrolerów.
- **Role:** nowa rola `operator` (widok listy i "Wykonane", po zalogowaniu przekierowanie do `/kontrola/`). Skan i wypełnianie: admin + kontroler. Admin może wznowić zakończoną kontrolę (`/kontrola/<id>/reopen`), o ile operator nie oznaczył jeszcze wykonania.
- **Wykonawca pracy** (dodane 2026-10-21, plan w `PLAN_KONTROLA_WYKONAWCA.md`): `ControlRecord.employee_id` (opcjonalny pracownik z działów, dział wynika z pracownika). Kontroler i admin wskazują go na ekranie kontroli jedną listą pogrupowaną po działach (wspólny szablon `templates/qar/_employee_select.html`), zapis razem z ocenami. Nowo można wybrać tylko aktywnego pracownika aktywnego działu, zapisany wcześniej zostaje dozwolony. Kontrola sprawdzająca dziedziczy wykonawcę (`ControlRecord.performer` bierze najnowszego z cyklu). Raport QAR z NG dostaje `employee_id` i dopisek "Wykonawca: imię (dział)", a późniejsze wskazanie uzupełnia tylko puste pola w raportach tej kontroli. Lista kontroli ma kolumnę Wykonawca, filtr działu (`?dzial=`) i szukanie także po imieniu pracownika. Migracja: `ALTER TABLE control_records ADD COLUMN employee_id` w `_migrate_schema`.
- **Kontrole po działach** (dodane 2026-10-21, plan w `PLAN_KONTROLA_DZIALY.md`, wersja 2): `ControlPoint.department_id` (punkt działu albo ogólny, przypisuje admin w `/kontrola/points`, filtr `?dzial=`, `-1` to tylko ogólne), `ControlRecord.department_id` (kontrola działu) oraz tabela `control_orders` (`ControlOrder`: zlecenie z listy, para ZO + produkt) z `ControlRecord.control_order_id`. Dopóki żaden aktywny dział nie ma punktów (`_control_departments`), skan QR działa jak wcześniej (kontrola ogólna z cyklem). Gdy są działy z punktami, pierwszy skan dodaje zlecenie do listy ze statusem "Do skontrolowania" i wraca na listę (komunikat), a ponowny skan otwiera stronę zlecenia `/kontrola/zlecenie/<id>`. Napis przycisku na ekranie skanu ustala `POST /kontrola/qr-lookup`: "Wpis zlecenia na listę" przy pierwszym skanie, "Rozpocznij kontrolę" przy ponownym. Stamtąd "Nowa kontrola": wybór działu, potem punkty działu i ogólne (`_active_points`), ocena OK/NG, na końcu osoba odpowiedzialna (pracownicy tego działu, opcjonalnie, walidacja po stronie serwera) i "Zakończ kontrolę", która dopisuje wpis do historii zlecenia i wraca na jego stronę. "Ponowna kontrola" tego samego działu tworzy nową kontrolę, poprzednie zostają w historii (aktualna to najnowsza zakończona). Rozpoczęta, niezakończona kontrola działu jest otwierana zamiast tworzenia drugiej. Kontrola działu nie ma cyklu: po zakończeniu stan `closed`, brak "Wykonane" i sprawdzającej, brak alertu do operatora. Raport QAR z NG dostaje dopisek "Dział kontroli" i pracownika. Lista `/kontrola/` ma układ jak lista Kontroli Końcowej (`reports_list.html`): nagłówek, `filter-bar--rows` (szukanie `zo` po ZO, produkcie, kliencie i pracowniku, status `s`: w trakcie, zakończone, bez kontroli, do wykonania, do kontroli sprawdzającej, dział `dzial`, daty `date_from` i `date_to`, `per_page`), pasek zaznaczania admina (`bulk-bar`), tabela `data-table tbl-cards` (na telefonie karty) i paginacja. Zlecenia z listy i stare kontrole ogólne (bez zlecenia) są w jednej tabeli, kolumna Kontrole pokazuje badge działów z osobą i wynikiem. Akcje wiersza (Usuń, Wykonane) idą przez `data-post-url` poza formularzem zbiorczym. Operator widzi tylko zakończone kontrole (odczyt). Tworzenie: skan QR albo ręcznie (`/kontrola/zlecenie/nowe`, formularz na liście, kontroler i admin). Usuwanie (admin): zlecenie z kontrolami (`/kontrola/zlecenie/<id>/usun`), zbiorczo zaznaczone zlecenia (`/kontrola/zlecenie/usun-zaznaczone`) i pojedyncza kontrola z historii zlecenia (`/kontrola/<id>/delete`), raporty QAR zostają. Migracja: `ALTER` dwóch kolumn `department_id` i `control_order_id`, tabela `control_orders` przez `create_all`.
- **Elementy kontroli** (dodane 2026-10-21, plan w `PLAN_KONTROLA_ELEMENTY.md`): wspólna lista elementów (`ControlElement`, np. Drzwi, Korpus) zarządzana przez admina w `/kontrola/elementy` (dodaj, zmień nazwę, kolejność, aktywny, usuń; element z przypisanymi punktami nie da się usunąć). Punkt (`ControlPoint`) ma opcjonalny dział i opcjonalny element: bez działu i elementu trafia do każdej kontroli, z działem bez elementu do sekcji **Wspólne** tego działu, z elementem do sekcji tego elementu (w każdym dziale albo tylko we wskazanym). Na stronie zlecenia kontroler wybiera dział, zaznacza **opcjonalnie kilka elementów** i rozpoczyna kontrolę (`_add_department_results`): sekcja Wspólne, potem sekcja każdego elementu z osobno ocenianymi punktami (`ControlResult.element_id` i kopia `element_name`, `ControlRecordElement` z kopią nazwy). Ta sama kontrola w toku (dział i ten sam zestaw elementów) jest otwierana zamiast tworzenia drugiej, inny zestaw to nowa kontrola, "Ponowna kontrola" kopiuje zestaw. Elementy widać w historii zlecenia, na liście (badge "Dział (Elementy)", filtr `?element=`, szukanie po nazwie elementu) i w raporcie QAR przy NG ("Element: …"). Kontrola ogólna (bez działu) ignoruje punkty elementów. **Pomiary z miernika** (dodane 2026-11-03, plan w `PLAN_KONTROLA_POMIARY.md`): punkt ma typ `ok_ng` (domyślny) albo `pomiar` z jednostką i opcjonalnymi `value_min`, `value_max` (ustawiane w `/kontrola/points` w jednym zapisie, walidacja min <= max, przecinek lub kropka). `ControlResult` dostaje kopię typu i limitów z chwili utworzenia kontroli oraz `value_text`. Kontroler wpisuje jedną liczbę (`value_<id>`), a **wynik OK/NG liczy serwer** z zakresu (`_measure_result`, granice włącznie), bez możliwości podstawienia go z formularza. Wartość nieliczbowa nie zapisuje się (komunikat), puste pole czyści punkt, zakończenie kontroli wymaga wpisania wszystkich wartości. NG tworzy raport QAR z dopiskiem "Wartość: 12,5 mm (zakres 10 – 12 mm)". Widok (także zakończonej kontroli i operatora) pokazuje wartość, jednostkę i zakres, ekran edycji ma podgląd wyniku w trakcie pisania. Migracja: `ALTER` pięciu kolumn w punktach i wynikach. Testy: `tests/test_kontrola_pomiary.py`. **Jeden zapis:** strony `/kontrola/points` i `/kontrola/elementy` mają jeden formularz i jeden przycisk "Zapisz wszystko" (`POST /kontrola/points/zapisz-wszystko`, `/kontrola/elementy/zapisz-wszystko`): pola `title_<id>`, `description_<id>`, `department_<id>`, `element_<id>`, `active_<id>` (punkty) i `name_<id>`, `active_<id>` (elementy) plus nowy wpis z pól `new_*` zapisują się razem. Przesuwanie i usuwanie to przyciski z `formaction` w tym samym formularzu, które najpierw zapisują pozostałe zmiany (`save_first`). Pusta nazwa pomija tylko ten wiersz, duplikat nazwy elementu jest odrzucany. Skrypt ostrzega o niezapisanych zmianach przy wyjściu ze strony. Stare trasy zapisu pojedynczego wiersza zostają. Testy: `tests/test_kontrola_zapis.py`. Migracja: `ALTER` trzech kolumn i tabele `control_elements`, `control_record_elements`.
- **Kontrola etapowa w raporcie Kontroli Końcowej** (dodane 2026-11-03, `kontrola/report_link.py`): ekran raportu (`/reports/<id>`, `templates/_report_stage_controls.html`) i PDF (`pdf_generator._append_stage_controls`) pokazują stan na żywo kontroli etapowej tego samego zlecenia: ZO z klucza QR raportu musi się zgadzać, produkt dopasowuje `product_score` (po wymiarach), klient jest tylko dodatkowym sprawdzeniem (rozbieżność ostrzega, nie wyklucza). Dla każdego działu i zestawu elementów pokazana jest najnowsza kontrola z pełnymi punktami, pomiarami i osobą odpowiedzialną (`ControlRecord.employee`). Ostrzeżenia: brak kontroli, kontrola w toku, NG, brak etapu wynikającego z powiązań kolumn Listy produkcyjnej (`controllink.sheet_links`), kontrole innych produktów pod tym ZO. Bez zapisu w bazie i bez migracji. Testy: `tests/test_kontrola_w_raporcie.py`.
- **Widok tylko do odczytu zależy od uprawnienia, nie od samej roli** (2026-11-04, `_read_only_view` w `kontrola/routes.py`): operator ma ukryte zlecenia bez zakończonej kontroli i kontrole w toku tylko wtedy, gdy nie ma `kontrola_etapowa.control` (z roli albo wyjątku na koncie). Operator z tym wyjątkiem widzi na liście także zlecenia "Do skontrolowania" i "W trakcie", a domyślny filtr "Do wykonania" go nie dotyczy.
- Testy: `tests/test_kontrola.py`, `tests/test_kontrola_dzialy.py`, `tests/test_kontrola_elementy.py`.

---

## Moduł "Dokumentacja" (`/dokumentacja`)

Moduł ma dwie zakładki (od 2026-11-04): **Projekty** (`/dokumentacja/`) i **Dokumenty** (`/dokumentacja/dokumenty`). Oba to wpisy `DocEntry` z plikami, zdjęciami i notatkami (`DocFile`, `DocNote`), rozróżnione polem `kind` (`project` albo `document`). Kod: pakiet `dokumentacja/`, szablony `templates/dokumentacja/` (`_tabs.html` zakładki, `list.html` Projekty, `documents.html` Dokumenty, `new.html`, `detail.html`).

- **Projekt:** Nr ZO (`zo_number`), Nr rysunku (`drawing_number`), Klient (`client`), Produkt (`product`), opcjonalna nazwa (`title`) i opis, **wszystkie pola opcjonalne**. Pod jednym ZO może być wiele projektów, powtórzenie ZO i produktu daje tylko ostrzeżenie (`_duplicate_project`). Lista po kolumnach Nr ZO, Nr rys., Klient, Produkt (szukanie po wszystkich, filtr klienta, sortowanie, paginacja, zbiorcze usuwanie). `DocEntry.display_title` składa nazwę z pól, gdy brak `title`.
- **Dokument:** tytuł (wymagany), kategoria (wolny tekst z podpowiedziami istniejących), opis i opcjonalne powiązanie z projektem (`project_id`, tylko wpis rodzaju projekt). Projekt pokazuje powiązane dokumenty (`linked_documents`), lista dokumentów filtruje po projekcie (`?projekt=<id>`). Usunięcie projektu zostawia dokumenty bez projektu.
- **Podpowiedzi po ZO** (`GET /dokumentacja/zo-info?zo=`): klient i produkt z Kontroli etapowej (`ControlOrder`), Listy produkcyjnej (`ProdRow` przez mapowanie arkusza, bez sprawdzania dostępu do arkuszy, tylko dla dokładnie wpisanego ZO) i wcześniejszych projektów; formularz (`_zo_suggest.html`) przy jednym dopasowaniu uzupełnia puste pola, przy kilku daje przyciski wyboru.
- **Zmiana rodzaju** (`POST /<id>/rodzaj`): przenoszenie wpisu między Projektami i Dokumentami. **Migracja** (`_migrate_schema`, jednorazowa przy dodaniu kolumny `kind`): dotychczasowe teczki z numerem ZO albo plikiem STEP stały się projektami (dawna nazwa została nazwą projektu), pozostałe dokumentami.

- **Pliki leżą poza `static`:** `instance/dokumentacja_uploads/` (`Config.DOKUMENTACJA_UPLOAD_FOLDER`), serwowane tylko przez `GET /dokumentacja/plik/<nazwa>` z logowaniem. Dawny folder `static/dokumentacja_uploads/` jest przenoszony przy starcie (`init_db` wywołuje `dokumentacja/storage.py: migrate_legacy_uploads`, bezpieczne do powtórzeń, nie nadpisuje).
- **Numer ZO:** `DocEntry.zo_number` (opcjonalny, do 64 znaków), szukany na liście. Migracja: `ALTER TABLE doc_entries ADD COLUMN zo_number` w `_migrate_schema`.
- **Podgląd 3D plików STEP** (od 2026-10-29): `.step` i `.stp` (wielkość liter bez znaczenia, zapis małymi) są dozwolone w dokumentach, przy uploadzie sprawdzany jest nagłówek `ISO-10303-21`. Przycisk "Podgląd 3D" otwiera w tym samym oknie co aplikacja (od 2026-11-04, wcześniej nowa karta; powrót przyciskiem "← Projekt" w nagłówku) `GET /dokumentacja/podglad3d/<id pliku>` (szablon `viewer3d.html`, three.js + occt-import-js w Web Workerze). Model wskazuje id rekordu, nie ścieżka z adresu, więc nie ma path traversal. Biblioteki lokalnie w `static/podglad3d/lib/` (w repo, bez CDN, ok. 9 MB, `.wasm` jako `application/wasm` dzięki `mimetypes.add_type` w `app.py`). Service worker pomija `/static/podglad3d/` (tylko online, `CACHE_VERSION` v11). Dostęp mają wszyscy z modułem Dokumentacja.
- **Narzędzia podglądu 3D** (od 2026-11-03, `viewer3d.html`): panel **Elementy** (drzewo podzespołów z `result.root` biblioteki: oko widoczności, suwak krycia, nazwy bez przedrostka rodzica, powtórzenia numerowane `#1`, `#2`, komponent z wieloma bryłami rozwija się na "Bryła n"), **klik w model** zaznacza komponent (gdy ma do 12 brył, inaczej pojedynczą bryłę) z paskiem Ukryj / Izoluj / Odznacz, **przekrój** płaszczyzną X/Y/Z (`renderer.clippingPlanes`, suwak, Odwróć, bez zamknięcia przekroju), **Rentgen** (cały model półprzezroczysty, zaznaczony element pełny) i **Kolory** (automatyczne kolory komponentów, włączone samo gdy plik nie ma kolorów, np. STEP AP203; kolory przenosi AP214). Nazwy z pliku wstawiane przez `textContent` (plik pochodzi od użytkownika). Pętla renderowania nic nie rysuje do czasu pojawienia się modelu (inaczej programowy WebGL blokował analizę STEP). Panel na telefonie to wysuwany arkusz od dołu. Uchwyt testowy: `window.viewer3d`. Szczegóły wydajności: czas to analiza STEP w WASM (np. 56 MB = ok. 64 s), a nie siatka ani jakość.
- **Pomiary, rozstrzelenie, rozwinięcie blachy** (od 2026-11-03, moduły w `static/podglad3d/`: `geom.js` geometria bez THREE, `measure.js`, `explode.js`, `flat.js`; `viewer3d.html` tylko je łączy): ściany B-rep to zakresy trójkątów (`brep_faces`), wierzchołki sąsiednich ścian są zduplikowane, więc sąsiedztwo liczone po pozycjach (kwantyzacja 0.001 mm). `analyzeFace` rozpoznaje płaszczyznę i walec (osie, promień, wypukły/wklęsły), `faceFeatures` daje okręgi (otwory: środek i średnica z dopasowania okręgu do wierzchołków, dokładne), linie, łuki i narożniki. **Pomiar** (przycisk Pomiar): klik przyciąga do otworu (przy obrzeżu), krawędzi, narożnika, płaszczyzny lub walca; dwie cechy dają odległość lub kąt (`measurePair`: punkt-punkt, otwór-krawędź, punkt-płaszczyzna, równoległe płaszczyzny, linie skośne i kąty), wyniki z etykietą na modelu, wyłączony przy włączonym rozstrzeleniu. **Rozstrzelenie**: suwak, komponenty pierwszego poziomu odsuwają się od środka modelu albo wzdłuż osi (przesunięcie `mesh.position`). **Rozwinięcie blachy** (`unfoldSheet`, przycisk Rozwiń blachę, okno z podglądem SVG i eksportem DXF): grubość z par równoległych ścian, powierzchnie blachy to płaszczyzny z partnerem w odległości t i walce R oraz R-t, rozwijanie przez BFS po sąsiedztwie (płaszczyzna to izometria, gięcie to pasek o długości kąt*(r wewn + K*t)), pomijane są małe ściany niestandardowe (naroża, w wykroju szczeliny), wykrój układany wzdłuż najdłuższej prostej krawędzi. **K domyślnie 0.5** i jest edytowalne, bo STEP nie niesie współczynnika K ani tabeli gięć: wymiary wykroju trzeba zweryfikować na rozwinięciu z SolidWorks (DXF) i dobrać K. Nie rozwija elementów z wytłoczeniami, stożkami i gięciami bez promienia. Testy: `tests/test_dokumentacja_browser.py` z `tests/_geom_checks.js` (siatki syntetyczne o znanych wymiarach, bez plików projektowych).
- **Panel na telefonie** (szerokość do 800 px, `viewer3d.html`): panel to dolna szuflada z uchwytem (trzy poziomy: pasek 52 px, połowa 48vh, pełny 88vh), sterowana przesunięciem palcem w górę i w dół (zdarzenia wskaźnika z rozmachem), stuknięcie uchwytu przełącza, przycisk Elementy też; model skraca się nad szufladą. Sekcje panelu (Przekrój, Rozstrzelenie, Pomiar, Elementy) zwijają się dotknięciem nagłówka, stan jest pamiętany w `localStorage` (`v3d.sections`), na telefonie przekrój i rozstrzelenie są domyślnie zwinięte. Podpis uchwytu pokazuje liczbę pomiarów (zdarzenie `v3d-measures` z `measure.js`). Na komputerze zostaje panel boczny.
- **Własne nazwy elementów** (od 2026-11-04): ołówek przy elemencie w drzewie, dwuklik nazwy albo przycisk Zmień nazwę przy zaznaczonym elemencie otwiera pole nazwy w wierszu (Enter zatwierdza, Esc anuluje, pusta nazwa albo taka jak oryginalna przywraca oryginał). Model `DocElementName` (tabela `doc_element_names`, powstaje przez `create_all`, kasowana z `DocFile`): klucz elementu to ścieżka indeksów w drzewie podzespołów (`r/2/0`, stała dla danego pliku, `^r(/\d+)*$`), nazwy widzą wszyscy oglądający plik (wczytywane razem ze stroną podglądu, `element_names`), a **zmieniać je może tylko ten, kto ma uprawnienie `dokumentacja.rename_elements`** (akcja w `models.ACTIONS`, domyślnie administrator i konstruktor; superuser ustawia je dla ról w `/admin/users/uprawnienia` i osobno dla każdego użytkownika jako wyjątek w `/admin/users/<id>/uprawnienia`; bez uprawnienia serwer zwraca 403, a widok nie pokazuje ołówka ani przycisku Zmień nazwę, flaga `CAN_RENAME_ELEMENTS`), zapis `POST /dokumentacja/podglad3d/<id>/nazwy` (`key`, `name`, opcjonalnie `old_label` i `new_label`, wtedy zapisane pomiary pliku dostają nową nazwę w polu elementu). Własna nazwa zastępuje też numerację powtórzeń (#1, #2) i jest używana w grupach pomiarów, tytule rozwinięcia i nazwie pliku DXF.
- **Zapisane pomiary** (od 2026-11-03): model `DocMeasurement` (tabela `doc_measurements`, powstaje przez `create_all`, kaskadowo kasowana z `DocFile`) trzyma cechy pomiaru w układzie modelu (A, B, wiersze wyniku, odcinki), nazwę i element (z drzewa podzespołów). Pomiary są wspólne dla wszystkich z dostępem do Dokumentacji. API (JSON, nagłówek `X-CSRF-Token`): `GET/POST /dokumentacja/podglad3d/<id pliku>/pomiary`, `POST /dokumentacja/pomiar/<id>/edytuj` (nazwa) i `/usun`. Zmieniać i usuwać może autor, autor teczki lub pliku oraz mający `dokumentacja.manage_all`. Dane przechodzą białą listę pól (`_clean_measurement`: rodzaje cech, skończone liczby, do 12 wierszy, 20 KB). W panelu Pomiar nowe pomiary są niezapisane (ramka przerywana) do kliknięcia Zapisz lub Zapisz wszystkie, lista jest pogrupowana po elementach, a widoczność przełącza się osobno dla pomiaru, grupy elementu i wszystkich (stan widoczności nie jest zapisywany). **Lista pomiarów (3D i wykrój):** wiersz jest domyślnie zwinięty (oko, nazwa albo 'Pomiar #n (rodzaj)', wartość), po kliknięciu rozwija dane pomiaru, pole nazwy z przyciskiem Zmień nazwę (zapis na serwerze, także Enter) i Usuń, a niezapisany ma skrót Zapisz w nagłówku wiersza; pomiar z modelu 3D na wykroju nie ma tam zmiany nazwy. Pomiary chowają się przy rozstrzeleniu. **Położenie czerwonej etykiety wymiaru** (`.mlabel` w 3D, `.dim-label` na wykroju) ustawia się przeciągnięciem (mysz i palec, dwuklik przywraca domyślne), przesunięta etykieta ma przerywaną linię do miejsca pomiaru. Przesunięcie to `data.offsets` pomiaru: `{'3d': [dx, dy]}` w pikselach ekranu i `{'flat': [dx, dy]}` w mm na wykroju, osobno dla każdego widoku (pomiar przeniesiony do drugiego widoku też da się przesunąć); zapisuje się przy zapisie pomiaru, a przy zapisanym od razu przez `POST /dokumentacja/pomiar/<id>/edytuj` z samym `offsets` (wartość `null` kasuje, nazwa nietknięta; walidacja `_clean_offsets`, limit ±5000).
- **Wymiary na wykroju** (od 2026-11-03, `flatdim.js`, panel "Pomiary na wykroju" w oknie rozwinięcia): (1) **mierzenie wprost na rysunku 2D**: przycisk "Mierz na wykroju", przyciąganie do otworów, krawędzi konturu, linii gięć i narożników (cechy wykroju to cechy 3D w z=0, więc działa ten sam `measurePair`); (2) **przenoszenie pomiarów 3D na wykrój**: źródłem są pomiary z bieżącej sesji (`measure.results()`, także niezapisane) dla tej samej bryły; `unfoldSheet` zwraca `map3to2` (punkt 3D z dowolnej strony blachy przez płaską ścianę powierzchni A) i `axisHit` (oś ściany otworu daje środek otworu), wartość jest liczona od nowa na wykroju, a obok widać wartość z modelu 3D (np. 54.20 w 3D, 76.28 po wyprostowaniu gięcia); płaszczyzny, walce gięć, inne bryły i cechy poza rozwiniętą powierzchnią nie mają wymiaru na wykroju, a panel wypisuje je z powodem ('Nie przeniesiono N pomiarów'); (3) **wykrój → 3D**: zapisane pomiary z wykroju pokazują się też na modelu (`map2to3` odwraca rozwinięcie przez płaską ścianę, `measure.js: fromFlat`), z wartością z wykroju i notatką o odległości w linii prostej w 3D; pomiary do linii gięcia nie mają miejsca w 3D i są pomijane z komunikatem. Pomiary z wykroju zapisują się tym samym API co pomiary 3D (`data.space = 'flat'`, `data.K`), pokazują się tylko w oknie rozwinięcia (widok 3D je pomija) i tylko dla tego samego K (przy innym K lista podaje, dla jakiego K zapisano). Widoczność: oko przy wymiarze, grupa i przyciski Pokaż/Ukryj wszystkie (nie jest zapisywana). **Wymiary nie trafiają do DXF**: eksport zostaje bez zmian (kontur, otwory, linie gięć).
- **Limity:** `MAX_CONTENT_LENGTH` = 200 MB (Flask nie pozwala zmienić go per trasa), a `before_request` `limit_upload_size` utrzymuje dawne 32 MB wszędzie poza `dokumentacja.add_documents`. Na plik: 32 MB (`DOC_MAX_FILE_BYTES`), STEP 200 MB (`DOC_STEP_MAX_BYTES`). Pliki od 50 MB (`DOC_CONFIRM_MB`) wymagają potwierdzenia w przeglądarce z podanym rozmiarem. Limit nginx na IQHost (`client_max_body_size`) nie jest widoczny z konta SSH, trzeba go sprawdzić próbą wgrania dużego pliku po wdrożeniu.
- Testy: `tests/test_dokumentacja.py`, test w prawdziwej przeglądarce `tests/test_dokumentacja_browser.py` (`_browser_step.py`, przykład `tests/data/zlozenie-testowe.stp`, pomijany bez Chromium).

---

## Moduł "KJ Prestiż (pogląd)" (`/kj-prestiz`)

Dodany 2026-10-28 (plan: `PLAN_MODUL_KJ_PRESTIZ.md` i `PLAN_MODUL_KJ_PRESTIZ_REALIZACJA.md`, realizacja w 8 etapach). **Moduł poglądowy** do prezentacji Zarządowi i firmie Streamsoft docelowego procesu kontroli jakości (Prestiż plus aplikacja Android). Działa na danych demo, **nie łączy się z Prestiżem** i **nie zmienia istniejących modułów ani ich tabel**. Po prezentacji wystarczy odebrać moduł rolom w macierzy (menu znika, adres daje 403) albo usunąć pakiet i tabele `pkj_*`.

- **Kod:** pakiet `prestiz_kj/` (blueprint `prestiz_kj_bp`, prefiks `/kj-prestiz`), szablony `templates/prestiz_kj/` (aplikacja KJ w `m/`), `static/css/pkj.css`, `static/js/pkj-mobile.js` i `pkj-reports.js`. Modele w `prestiz_kj/models.py` (tabele `pkj_*`, tworzy je `db.create_all()`, bez `ALTER`). Poza pakietem zmienione tylko wpisy rejestrujące: `models.MODULES` (`kj_prestiz`), `app.py` (blueprint, `NAV_DEFAULT`, `MODULE_HOME`, `_BLUEPRINT_MODULES`, `makedirs` folderu zdjęć), `config.py` (`PKJ_UPLOAD_FOLDER`), `templates/base.html`, `.gitignore` (`static/pkj_uploads/`).
- **Dostęp:** moduł `kj_prestiz` domyślnie tylko Administrator i Superuser (Kontroler nie ma). Dekoratory w `prestiz_kj/access.py`: `view_required`, `controller_required` (aplikacja KJ, meldunki), `admin_required` (konfiguracja, tworzenie i usuwanie zleceń, resety, zatwierdzanie zawrotów).
- **Moduły kodu:** `orders.py` (trasa zlecenia, meldunek, statusy, usuwanie), `inspections.py` (start kontroli z kopią punktów, ocena, zakończenie, przerwanie, kontrola sprawdzająca, "Pozostałe punkty: OK"), `repairs.py` (zawrót, ZN, zatwierdzanie, zamknięcie), `reports_data.py` (jedno źródło danych ekranu, Excela i karty), `xlsx.py`, `card_pdf.py`, `pdf.py` (etykieta QR), `scenario.py`, `demo_data.py` i `demo_history.py` (dane demo), `clock.py` (zegar do generowania danych wstecz), `service.py` (ustawienia, resety).
- **Konfiguracja (admin, `/kj-prestiz/konfiguracja/...`):** operacje z flagą KJ (K1), materiały z flagą KJ i grupą (K2, K4), punkty o zakresie `all`, `operation`, `material`, `group` (K3, A4) z typem OK/NOK albo wartość (min, max, jednostka), grafiką i wymogiem zdjęcia przy NOK, przyczyny, pracownicy demo (fikcyjni, bez odczytu `DepartmentEmployee`), ustawienia. Każda strona ma jeden przycisk "Zapisz wszystko" (jak w Kontroli etapowej).
- **Reguły procesu:** każda operacja KJ dostaje wszystkie aktywne materiały z flagą KJ. Meldunek operacji KJ ustawia RW materiałów na `wstrzymane` (operacja bez KJ wydaje RW od razu). Następną operację można zameldować dopiero po zakończeniu poprzedniej. Wynik kontroli jest **per materiał**: OK wydaje RW, NOK zawraca materiał (`zawrocony`, RW wstrzymane), NOK w punkcie wspólnym zawraca wszystkie kontrolowane materiały, przerwanie kontroli (błąd wyklucza element) zawraca je wszystkie. Wynik punktu ma kopię treści z chwili kontroli (A5). Wartość poza zakresem nie może być OK.
- **Zawroty i ZN:** NOK wymaga zgłoszenia zawrotu (operacja docelowa z trasy, dodatkowe operacje ręcznie, przyczyna, opis, decyzja poprawka albo złom). Poprawka tworzy `ZN-<ZP>/<n>` z wybranych operacji (bez własnego KJ, bez RW), złom tworzy ZN na nowy element od pierwszej operacji do kontrolowanej włącznie i symuluje rozchód materiału. Po zameldowaniu ostatniej operacji ZN materiał dostaje `do_ponownej_kontroli`, a kontrola sprawdzająca (`round` 2 i więcej, `previous_id`) pokazuje tylko punkty, które były NOK. OK zamyka zawrót, zamyka ZN (`zamkniete`) i wydaje RW, NOK zamyka ten zawrót i wymaga następnego. Ustawienie `approval_mode=manager` wstrzymuje ZN do zatwierdzenia w rejestrze zawrotów.
- **Aplikacja KJ (`/kj-prestiz/m/`):** samodzielne strony mobilne (bez menu profit), skan QR przez wspólny skaner list (`list-search.js`), autozapis każdej oceny przez JSON, zdjęcia z aparatu, duże przyciski. Na komputerze w ramce telefonu (`/kj-prestiz/aplikacja`, iframe 390 px, żeby zapytania `@media` widziały szerokość telefonu). Etykieta QR zlecenia (`.../zlecenia/<id>/etykieta.pdf`) ma te same pola `p`,`c`,`o`,`q` co obecne etykiety.
- **Raporty (`/kj-prestiz/raporty`):** rejestr niezgodności, FPY (wg operacji, działu, tygodnia, materiału), Pareto (punkt, przyczyna, materiał, operacja, jedna oś 0 do 100%), koszt zawrotów, wyniki wg pracownika, czas kontroli. Filtry: okres (wg startu kontroli), klient, produkt, dział wykonawcy. Excel (`.../xlsx`) i karta kontroli zlecenia w PDF. Założenia kosztów w ustawieniach: `repair_hour_cost`, `repair_op_hours`, `scrap_material_cost`. Wykresy Chart.js 4.4.4 (jak statystyki), pod każdym tabela z danymi.
- **Dane demo:** "Wczytaj dane demo" zakłada konfigurację, zlecenia `ZP-DEMO-001` do `004` i 11 zleceń historycznych `ZP-DEMO-101` do `111` z 4 tygodni (`demo_history.py`: deterministyczny generator, `random.Random(2026)`, te same funkcje co ekrany przy czasie ustawionym wstecz przez `clock`, godziny pracy w dni robocze, zdjęcia przykładowe jako osobne pliki w `static/pkj_uploads/`). `ZP-DEMO-001` służy do pokazu na żywo, "Przywróć scenariusz pokazu" odtwarza tylko je. "Resetuj zlecenia" i "Resetuj wszystko" kasują wyłącznie tabele `pkj_*` i pliki zdjęć.
- **Tryb prezentacji:** strona Scenariusz (7 kroków z sekcji 10 planu, stan liczony z danych), strona Pytania do Streamsoft, pasek nawigacji modułu w `_demo_bar.html`. Lista zleceń domyślnie pokazuje tylko ZP (filtr rodzaju: produkcyjne, naprawcze, wszystkie).
- **Wdrożenie:** nowych zależności brak (Pillow, ReportLab, openpyxl już są), tabele powstają przy restarcie (`init_db`). Po wdrożeniu superuser nadaje moduł rolom w `/admin/users/uprawnienia` (domyślnie tylko Administrator i Superuser), a admin klika "Wczytaj dane demo".
- **Poza zakresem:** prawdziwa integracja z Prestiżem, natywna aplikacja Android, automatyczny dobór punktów z plików konstrukcyjnych (D2), praca offline.
- Testy: `tests/test_prestiz_kj.py` (rejestracja, uprawnienia, izolacja, konfiguracja), `test_prestiz_kj_orders.py`, `test_prestiz_kj_mobile.py`, `test_prestiz_kj_returns.py`, `test_prestiz_kj_history.py`, `test_prestiz_kj_reports.py`, `test_prestiz_kj_scenario.py` oraz test w przeglądarce `test_prestiz_kj_browser.py` (`_browser_kj.py`, pełny scenariusz pokazu na telefonie, pomijany bez Chromium).

---

## Zdjęcia i dysk (`/admin/zdjecia`, od 2026-11-21)

Powstało po zapełnieniu dysku hostingu (limit 50 GB, zajęte 49 GB, z czego 47 GB to zdjęcia Kontroli Końcowej: oryginały z telefonu po ok. 5 MB, przyrost ok. 10 GB miesięcznie). Strona **tylko dla superusera** (pozycja "Zdjęcia i dysk" w sekcji Zarządzanie, `zdjecia.py`, blueprint `zdjecia_bp`, szablon `templates/admin/zdjecia.html`, logika w `photo_tools.py`).

- **Ustawienia** (tabela `app_settings`, model `AppSetting`, domyślne i zakresy w `photo_tools.SETTINGS`): Kontrola Końcowa dłuższy bok 1600 px i jakość JPEG 80, QAR dłuższy bok 0 (bez zmniejszania) i jakość 88, zmniejszanie starych zdjęć po 30 dniach, usuwanie zdjęć po 90 dniach, limit planu 50 GB (pasek zajętości). Wartość 0 przy dniach i pikselach wyłącza operację.
- **Przy zapisie** (`photo_tools.save_upload`): zdjęcie z Kontroli Końcowej (`upload_photo` w `app.py`) i z QAR (`qar/routes.py`) jest obracane wg EXIF, zmniejszane i zapisywane jako JPEG, a przy błędzie zapisuje się oryginał. Zdjęcie kopiowane z punktu kontroli do QAR ma rozdzielczość Kontroli Końcowej (kopia pliku). Na zdjęciu z telefonu 4,7 MB wynik to ok. 100 do 140 KB.
- **Jednorazowe zmniejszenie** istniejących zdjęć Kontroli Końcowej starszych niż N dni (`run_compress`): nieodwracalne, plik zastępowany pod tą samą nazwą przez plik tymczasowy, tylko gdy jest mniejszy. Znacznik `Photo.optimized_at` (kolumna dodana w `_migrate_schema`) sprawia, że zdjęcie jest przetwarzane raz, a brakujący plik albo błąd nie zapętlają partii. Zdjęć QAR nie dotyka.
- **Retencja** (`run_purge`): usuwa plik i wiersz zdjęć Kontroli Końcowej starszych niż N dni (wg `uploaded_at`), tylko z raportów zakończonych. Zdjęcia QAR nie są usuwane. Zapis w Dzienniku zdarzeń (`photos_purge`). Wymaga potwierdzenia (`confirm` w żądaniu).
- **Uruchamianie:** hosting przerywa długie żądania, więc `POST /admin/zdjecia/uruchom/kompresja` i `.../usuwanie` robią partię do 15 s, a skrypt na stronie powtarza wywołania, aż nic nie zostanie (strona musi zostać otwarta, przerwanie można wznowić). Nie ma schedulera, więc retencja i zmniejszanie nie uruchamiają się same, tylko przyciskiem.
- Testy: `tests/test_zdjecia.py`. Znany błąd niezwiązany ze zdjęciami: `tests/test_prestiz_kj_reports.py::TestEmployeesAndTime::test_inspection_time` pada też na czystym `main` (2026-11-21).

---

## Poczta (`/admin/poczta`, od 2026-11-21, etap 1 planu)

Wysyłka wiadomości z systemu przez konto założone w panelu IQHost. Plan etapów: 1 moduł wysyłki z wiadomością o ukończeniu kontroli (ten), 2 powiadomienia o alertach, 3 reset hasła, 4 wysyłka raportów i PDF, 5 odbieranie (POP3, konto ma tylko POP3, bez IMAP). Strona **tylko dla superusera** (`poczta.py`, `templates/admin/poczta.html`), logika w `mailer.py`.

- **Dane konta w `.env`** (lokalnie i na serwerze): `POST_NAME` (pełny adres skrzynki, login), `POST_PASS`, `SERV_SMTP`, `SERV_POP`, `SERV_PORT` (587, SMTP ze STARTTLS, port 465 obsługuje SSL). Czytane w `config.py` jako `MAIL_USER`, `MAIL_PASSWORD`, `MAIL_SMTP_HOST`, `MAIL_POP_HOST`, `MAIL_PORT`. Hasła nie widać nigdzie w aplikacji.
- **Włączenie i adresaci nie są w `.env`**, tylko w tabeli `app_settings` (ustawia superuser na stronie Poczta): `mail_enabled` (domyślnie 0), `mail_report_done` (0), `mail_recipients` (do 10 adresów, 250 znaków), `mail_hourly_limit` (30). Bez włączenia i adresatów nic nie wychodzi, a wiadomość próbna działa niezależnie od przełącznika.
- **Wysyłka** (`mailer.send`): w tle (wątek), zawsze z zapisem w Dzienniku zdarzeń (`mail_sent`, `mail_failed`, bez treści i haseł), limit na godzinę liczony z `mail_sent`, nigdy nie zgłasza wyjątku do wywołującego (błąd poczty nie psuje zamykania raportu). W testach (`app.testing`) idzie synchronicznie, a `mailer._smtp_send` trzeba podmienić (testy nigdy nie łączą się z prawdziwym serwerem, a lokalny `.env` ma prawdziwe dane).
- **Ukończenie kontroli** (`mailer.notify_report_done`, wywoływane po zamknięciu listy w `complete_checklist`, `api_v1_complete_checklist` i `api_desktop_complete_report`): **jedna wiadomość na całą serię** (`batch_id`), wysyłana dopiero gdy ostatnia lista serii jest zakończona, albo na pojedynczą listę bez serii. Treść: klient, ZO, produkt (z `qr_key`), ilość, kontroler, czas ukończenia, link do raportu. Powtórne zamknięcie nie wysyła drugi raz (`SentNotice`, klucz `report_done:<seria>`). Na razie bez wyniku NG w treści (świadoma decyzja: sama informacja o ukończeniu).
- Pierwszy test na prawdziwej skrzynce zrobiony 2026-11-21 (SMTP 587 i odbiór POP3 działają).
- Testy: `tests/test_poczta.py`.

---

## Czas pracy nad listą kontrolną (`worktime.py`, `/admin/czas-pracy`, od 2026-11-24)

Naprawa zawyżonych czasów kontroli (np. 17 do 40 godzin w statystykach): odcinek pracy (`ChecklistSession`) bywał otwarty w nieskończoność, a przy zamknięciu listy dostawał koniec "teraz". Przyczyny: odcinek zamykał tylko sygnał `pagehide` (zawodny na telefonach i odrzucany po wygaśnięciu sesji logowania) albo zamknięcie listy, nic nie zapisywało ostatniej aktywności, wejście na listę otwierało kolejny odcinek bez zamykania poprzednich, a heartbeat i odpytywanie alertów odświeżały sesję logowania (otwarta karta nigdy nie wylogowywała).

- **Zasady:** wejście na listę otwiera odcinek, wyjście (inna strona, zamknięcie lub ukrycie karty, zablokowanie ekranu, wylogowanie) go zamyka, powrót otwiera nowy. Czas listy to suma odcinków po scaleniu nakładających się (`total_seconds`). Brak aktywności dłużej niż próg (`work_idle_minutes`, domyślnie 60, zakres 5 do 480, ustawia superuser w `/admin/czas-pracy`) zamyka odcinek w chwili **ostatniej aktywności plus 120 s** (`GRACE`), czyli czas bezczynności się nie liczy. Przerwa krótsza niż próg na otwartej liście się liczy.
- **Aktywność:** nowa kolumna `ChecklistSession.last_activity_at` (migracja w `_migrate_schema`), odświeżana przy zapisie punktu (wynik, wartość, notatka, zdjęcie, montażyści: `worktime.touch`) oraz przez aktywny heartbeat. Zapis punktu po zamknięciu odcinka otwiera nowy.
- **Przeglądarka** (`templates/checklist.html`): heartbeat co 60 s wysyła `active` tylko, gdy w ostatnich 90 s był dotyk, klawisz, ruch lub przewijanie, a karta jest widoczna. `visibilitychange` ukryta wysyła `/api/report/<id>/pause`, powrót `/resume`, `pagehide` zwalnia blokadę (`/unlock`). Po wygaśnięciu sesji logowania strona odsyła do logowania z powrotem do tej samej listy.
- **Zamykanie odcinków:** `worktime.finish` przy zamknięciu listy (web, `/api/v1`, aplikacja desktopowa; desktop bez odcinków zostaje przy dawnym wzorze), `close_user_sessions` przy wylogowaniu i wygaśnięciu sesji logowania, `sweep` przy kolejnych żądaniach (nie częściej niż raz na minutę na proces, bez harmonogramu). Zamknięcie "wyraźne" (wyjście użytkownika) kończy się w `teraz`, o ile ostatnia aktywność nie jest starsza niż próg, inaczej w ostatniej aktywności plus zapas.
- **Sesja logowania:** `check_session_timeout` nie odświeża `_last_activity` dla endpointów z `_PASSIVE_ENDPOINTS` (`report_heartbeat`, `alerts_poll`); aktywny heartbeat odświeża ją sam. Wylogowanie po godzinie bezczynności działa więc także przy otwartej karcie.
- **Historia:** celowo nienaruszana (zawyżone raporty usunięto ręcznie). Stare odcinki bez `last_activity_at` zamykają się wg ostatniego zapisu punktu (`last_activity`).
- Testy: `tests/test_worktime.py`.

---

## Kontrola Końcowa: zamykanie listy i kreator na telefonie (od 2026-11-28)

- **Reguły zamykania z przeglądarki** (`_closing_gaps` w `app.py`, ekran `templates/checklist_gaps.html`): **blokują** nieoceniony punkt i NG bez adnotacji (także przy próbie z potwierdzeniem). **Ostrzegają** NG bez zdjęcia i brak wymaganego zdjęcia (nie dotyczy N/A), listę można świadomie zamknąć przyciskiem "Zamknij bez zdjęć" (`confirm_warnings=1`). To decyzja użytkownika: czasem zamknięcie bez zdjęcia jest pożądane, nie zamieniaj ostrzeżeń w blokadę bez jego zgody.
- **DW** jest rzadko używane, ale zostaje. Nie wymaga komentarza i nie daje ostrzeżeń.
- Reguły nie obejmują zamykania przez `/api/v1` ani aplikację desktopową.
- **Zapisy pól** idą przez `saveQueue` w `static/js/app.js` (osobny licznik na pole). Formularze zamykające mają `data-close-report` i przed wysłaniem czekają na `saveQueue.flush()`. Nowe pole z opóźnionym zapisem dodawaj przez `saveQueue`.
- **Kreator na telefonie** (`templates/checklist.html`, style na końcu `erp-design.css`): pasek punktów (jeden segment to jeden punkt), okno "Przegląd" do skoku, odpowiedzi przy dole ekranu, cele dotyku min. 48 px. Odnośnik `#item-<id>` otwiera wskazany punkt.
- Testy: `tests/test_zamykanie_listy.py`.

---

## Moduł "Lista produkcyjna" (`/produkcja`)

Wdrożony 2026-10-13. Wczytuje ręcznie plik Excel z listą produkcyjną (wszystkie niepuste arkusze, także ukryte), pozwala go przeglądać i edytować w aplikacji, dodawać i usuwać zlecenia, tworzyć z nich listy kontrolne i wpisywać pracowników w kolumny etapów skanem QR.

- **Kod:** pakiet `produkcja/` (blueprint `produkcja_bp`): `routes.py` (arkusze, edycja, import/eksport, listy kontrolne, dostęp), `excel_io.py` (odczyt/zapis xlsx), `entries.py` (wpis inicjałów), `staff.py` (pracownicy, plakietki PDF, kolumny etapów, historia), `scan.py` (stanowisko). Szablony w `templates/produkcja/`.
- **Modele (models.py):** `ProdFile`, `ProdSheet`, `ProdRow`, `ProdSheetAccess`, `ProdEmployee`, `ProdEmployeeDept`, `ProdStageColumn`, `ProdEntry`, `ProdSetting`. Tabele tworzy `db.create_all()`, bez `ALTER`.
- **Dane w bazie, nie w pliku:** wiersz to JSON z komórkami (`ProdRow.data`), formuły oryginału osobno (`formulas`), zmiany z aplikacji w `changed`. Pliki (import, kopie, backupy) w `instance/produkcja/` (poza `static`).
- **Eksport:** ładuje wczytany oryginał i nadpisuje tylko zmienione komórki, więc formuły (np. `WORKDAY` w kolumnie terminu), formatowanie i ukryte arkusze zostają. Usunięte zlecenia są czyszczone w tym samym wierszu (przesunięcie wierszy zepsułoby formuły), nowe dopisywane na końcu z przesuniętą formułą. Kolumny liczone formułą są w aplikacji tylko do odczytu. Ponowne wczytanie pliku robi automatyczny backup i zachowuje dostęp do arkuszy, powiązania z listami kontrolnymi i konfigurację etapów (po nazwie kolumny).
- **Dostęp (wg uprawnień, nie nazw ról):** `planning_required` wymaga modułu `lista_produkcyjna` (edycja planu, pracownicy, etapy, listy kontrolne), `admin_only` akcji `lista_produkcyjna.import`, `station_required` modułu `stanowisko` albo `lista_produkcyjna`. Bez akcji `lista_produkcyjna.all_sheets` widać tylko przydzielone arkusze (przydział w `/produkcja/access`).
- **Listy kontrolne:** przycisk tworzy serię list przez `_create_checklist_series` (ilość z kolumny `qty`), ustawia `Report.qr_key` (produkt|klient|ZO), więc skan QR kontroli jakości znajduje te listy, a wiersz dostaje `checklists_at`. Bez pasującego szablonu QA listy nie powstają i nie powstaje żadne zamówienie (modułu zamówień już nie ma). Funkcje z `app.py` trafiają do modułu przez `register_helpers()` (nie `from app import`, bo przy `python app.py` załadowałoby to moduł drugi raz).
- **Pracownicy i skan:** pracownik nie ma loginu, tylko plakietkę QR (`PSH-EMP:<token>`, token losowy, "Nowy kod" unieważnia). Skan plakietki zapisuje pracownika w sesji urządzenia na 12 h, potem skan kodu QR zlecenia (te same pola `p`,`c`,`o`) i wybór etapu wpisuje inicjały. W komórce do 2 osób (`JK/AN`), trzecia i nietypowe wartości (`-`, data, liczba) wymagają potwierdzenia. Historia w `ProdEntry`. Przełącznik `enforce_assignments` (domyślnie wyłączony) ogranicza wpisy do działów pracownika.
- **Kolumny etapów:** wykrywane po nagłówkach (`STAGE_KEYWORDS` w `excel_io.py`), edytowalne w `/produkcja/sheet/<id>/etapy`. Arkusz `PROFIT` nie ma nagłówków, więc etapy trzeba tam zaznaczyć ręcznie.
- **Znane ograniczenia:** termin realizacji przeliczany w aplikacji bez świąt (święta liczy Excel po otwarciu kopii), import ok. 15 s i eksport ok. 25 s dla pliku 4 MB (ok. 40 tys. wierszy).
- **Zakres dat i widok (2026-10-26):** import wczytuje cały plik, a widok arkusza pokazuje wiersze z terminem realizacji (a bez niego datą zamówienia, `ProdRow.row_date`, kolumna dodana w `_migrate_schema` z jednorazowym uzupełnieniem znacznikiem `row_date_backfilled`) od 14 dni wstecz do 14 dni naprzód. Zakres zmienia się w widoku (pola Termin od/do, parametry `od` i `do`, puste = bez granicy, "Wszystkie daty"), wiersze bez daty widać tylko bez zakresu, arkusze bez kolumn dat (REKLAMACJE, BRAKI) nie są filtrowane. Nowe wiersze w eksporcie trafiają za koniec arkusza w pliku. Każdy użytkownik ma własny widok kolumn (`ProdUserView`, ukrywanie kliknięciem w nagłówek, także Wiersz i Listy QA), puste kolumny są ukrywane automatycznie (poza etapami, polami zlecenia i kolumnami powiązanymi z kontrolami, przełącznik `?puste=1`).
- **Powiązanie z kontrolami (`produkcja/controllink.py`):** kolumny etapów mają powiązanie z działami i elementami kontroli (strona "Kolumny i etapy", zapis w `sheetcfg` pod `controls`, bez zapisu działają podpowiedzi z nazw kolumn: GIĘCIE OB. = Gięcie + Korpus, G/D, Boki; DRZWI i SPAW DRZW. = Spawanie + Zgrzewanie + Drzwi itd.). W komórce etapu kwadrat pokazuje stan kontroli etapowej (żółty utworzona, zielony zakończona, czerwony NG, licznik zakończone/wszystkie), w kolumnie KJ stan list Kontroli Końcowej. Zlecenie łączone po ZO, produkt porównywany po wymiarach (`same_product`, bo ERP zapisuje `PSH-600-800-300 IP65`, a lista `PSH 600X800X300 (P)`). Filtry listy: `typ` (etapowa/koncowa) i `kontrola` (brak/otwarta/zakonczona/ng).
- **Układ wzorcowy (`produkcja/layout.py`, 2026-10-27):** widok każdego arkusza pokazuje domyślnie tylko kolumny z `CANON` oznaczone jako widoczne: DATA, NAZWA TOW., NAZWA ODBIORCY, NUMER ZO, GIĘCIE OB., GIĘCIE DR, SPAW. OB., SPAW DRZW., MASKI, ELEMENTY, CZYSZ. OB., CZYSZ. DRZW., MYJNIA, MAL, Drzwi.ZAW., Drzwi. PRZYW., SKŁADANIE, KONTROLA KOŃCOWA, PAKOWANIE (w tej kolejności i z tymi nazwami). Kolumny arkusza dopasowują się po nazwie (np. SPAW./GRZ/SP = SPAW. OB., DRZWI/DRZW. = SPAW DRZW., ZŁOŻONE/SKŁAD. = SKŁADANIE, KJ = KONTROLA KOŃCOWA, ROZP. = DATA), pozostałe (ZAM, CZAS, TERMIN, ILOŚĆ, Z, KOLOR, StreamSoft, WYPALANIE, LASER, SZYKOWANIE i kolumny bez wzorca) są domyślnie ukryte, a użytkownik włącza je w menu "Kolumny". ELEMENTY to kolumna wirtualna (klucz `el`, tylko do odczytu) z elementami kontroli etapowej zlecenia (`control_info()['elements']`). Nazwy wzorca nadaje import i `layout.sync_names()` przy otwarciu arkusza (nie nadpisuje nazw wpisanych przez użytkownika, `LEGACY_NAMES` to nazwy dawnych wersji układu). PROFIT nie ma nagłówków, więc jego etapy wynikają z pozycji (`HEADERLESS_STAGES`, jak w RZ RW IF). Układ można wyłączyć dla arkusza ("Wyłącz układ", `/produkcja/sheet/<id>/uklad`).
- **Własny widok użytkownika (`ProdUserView`, `sheetcfg.get_prefs/save_prefs`):** ukryte kolumny, kolumny pokazane mimo domyślnego ukrycia, kolejność (klucze = oryginalne nagłówki, `@el` dla ELEMENTY), szerokości (`widths_json`). Kolejność zmienia się przeciągnięciem nagłówka albo przyciskami w okienku nagłówka (`POST /produkcja/sheet/<id>/kolumna/kolejnosc`), szerokość przeciągnięciem krawędzi (dwuklik: automatyczna), nazwę (wspólną) i ukrycie kliknięciem w nagłówek. Wiersz i Listy QA są na stałe z lewej. Lista wyboru arkusza z liczbą zleceń i strzałkami jest w nagłówku strony arkusza (zachowuje zakres dat), ostatnio otwarty arkusz zapamiętuje `ProdSetting` `last_sheet:<id użytkownika>`, a wejście z menu otwiera go od razu (lista arkuszy: `/produkcja/?lista=1`). Test w prawdziwej przeglądarce: `tests/test_produkcja_browser.py` (Playwright, pomijany bez Chromium).
- Testy: `tests/test_produkcja.py`, `tests/test_produkcja_stanowisko.py`.

---

## Moduł "Raporty produkcyjne" (`/raporty`, dawniej "QAR")

Od 2026-12-13 nazwa "QAR" **nie pojawia się nigdzie w interfejsie** (decyzja użytkownika): menu i lista to "Raporty produkcyjne", nagłówek PDF "Raport produkcyjny", numery `RP-RRRR-NNNN`. W kodzie, bazie i integracji zostają stare nazwy (pakiet `qar/`, `QARReport`, tabele `qar_*`, moduł i uprawnienia `qar`, `/api/v1/qar`). W nowych tekstach dla użytkownika nie używaj "QAR" (pilnuje `tests/test_raporty_produkcyjne.py`). Stare adresy `/qar/...` przekierowują (308) na `/raporty/...`. Migracja w `_migrate_schema` przy każdym starcie zmienia `QAR-` na `RP-` w numerach i treści alertów; Dziennik zdarzeń zamienia stare kody tylko przy wyświetlaniu.

- **PDF** (`qar/pdf_export.py`): logo `static/logo-mark.png` (Kubiak i Profit System), bez statusu raportu, plik `"<numer> <tytuł>.pdf"`.
- **Dokument z poprawkami** (przycisk "Przygotuj dokument", `/raporty/<id>/dokument`, logika `qar/document.py`, widok `templates/qar/document.html`, `static/js/raport-dokument.js`, `static/css/raport-dokument.css`): pola, sekcje z pogrubieniem, kursywą, podkreśleniem i listą, dodatkowa sekcja, wybór, kolejność, rozmiar i podpisy zdjęć oraz rysowanie po nich (strzałka, kółko, prostokąt, pisak, tekst). `QARDocument` (tabela `qar_documents`) trzyma tylko różnice względem raportu, więc **raport i pliki zdjęć się nie zmieniają**, a nietknięte fragmenty idą za raportem. Zaznaczenia są zapisane jako liczby 0 do 1 i nanoszone przez Pillow przy generowaniu PDF; proporcje grubości i tekstu muszą być takie same w `document.py` i w JS. Tekst z edytora przechodzi przez białą listę znaczników (`sanitize_rich`). Poprawiać może autor albo mający `qar.edit_all` lub `qar.edit_closed`, także dla zamkniętego raportu.
- **Układ zdjęć** (od 2026-12-13): przełącznik w edytorze, `QARDocument.data.layout`. `rows` (domyślny): siatka 12 kolumn (szerokości 4, 6, 8, 12 = 1/3, 1/2, 2/3, całość), przeciąganie (SortableJS), zmiana rozmiaru za róg, "Od nowej strony"; PDF pakuje rzędy tak samo jak siatka CSS (`_photo_rows`). `free`: zdjęcia w dowolnym miejscu stron A4, położenie `place` (strona, x, y, szerokość jako ułamki kartki), kolejność na liście to kolejność nakładania, PDF dorysowuje je na wierzchu strony (`_overlay_canvas`) i w razie potrzeby dokłada puste strony. Tło w edytorze to prawdziwy PDF z samym tekstem (`POST .../dokument/tlo`) wyświetlany przez pdf.js (`static/vendor/pdfjs/`, 4.10.38 legacy, pliki `.mjs` zapisane jako `.js`, żeby serwer dawał właściwy typ). Miejsca automatyczne liczą `document.auto_place` i `autoPlace` w JS, muszą być takie same. Obrót i przycięcie (`rotate`, `crop`) dotyczą tylko dokumentu; zaznaczenia są we współrzędnych po obrocie i przycięciu, edytor je przelicza. W jednym pliku JS nie dawaj dwóch funkcji o tej samej nazwie (druga po cichu nadpisuje pierwszą).
- Testy: `tests/test_raporty_produkcyjne.py`.

---

## Integracja ERP (Streamsoft) - `/api/v1`

Stan na 2026-07-01: `/api/v1/*` jest zabezpieczone i rozszerzone.

- Każdy request do `/api/v1/*` wymaga nagłówka `X-API-Key` zgodnego z `Config.API_KEY` (dekorator `api_key_required` w `app.py`). `/api/v1/*` jest wyłączone z sesyjnej ochrony CSRF (`csrf_protect()`), bo klucz API ją zastępuje.
- Endpointy: szablony (GET), listy kontrolne (GET lista/szczegóły, POST tworzenie, POST `/start`, POST `/complete` - odpowiedź zawiera `score`/`compliant`/`duration_seconds`), kosztorysy - ceny/stawki/wyceny (GET, tylko odczyt), QAR - raporty niezgodności (GET lista/szczegóły, POST tworzenie).
- Endpointy `/api/v1/orders` zostały usunięte razem z modułem Zamówienia (2026-10-21), integracja Streamsoft nie jest obecnie używana. Pola `order_number`/`order` w listach kontrolnych API zniknęły (`order_number` w POST jest ignorowane).
- Rozszerzenie o zbiorczy wpis list kontrolnych (patrz sekcja "Narzędzie: Zbiorczy wpis list kontrolnych"): `POST /api/v1/checklists` przyjmuje dodatkowo `quantity` (seria, `batch_id`/`batch_index`/`batch_total`), `operator`/`operator_id`, `completed`, `performed_at`, `template_name`, `installers` (przypisanie monterów do punktów typu `installer`). Nowe endpointy pomocnicze: `GET /api/v1/users`, `GET /api/v1/installers`.
- Testy: `tests/test_api_v1.py`.
- Znane, celowo odłożone braki: brak outbound webhooka do Streamsoft przy zmianie statusu, jeden wspólny klucz API (nie per-klient), brak rate limitingu na `/api/v1/*`.
- Pełna dokumentacja: `API_STREAMSOFT.md` oraz `DOKUMENTACJA_SYSTEMU.md` sekcja 4.3.

---

## Moduł "Poranny Briefing" (AI, admin-only)

Wdrożony 2026-08-03. Panel wewnątrz `/admin/stats`, gdzie admin wybiera zakres dat i generuje na żądanie analizę AI (Claude Sonnet 5, model id `claude-sonnet-5`) danych QAR (niezgodności) + list kontrolnych QC dla tego zakresu.

Kluczowe decyzje projektowe:
- V1 korzysta tylko z QAR + list kontrolnych QC (bez zamówień/spawalni/kosztorysów/alertów).
- Do Claude wysyłane są wyłącznie zagregowane dane (liczby, wskaźniki, czasy trwania) - pola tekstowe (opisy QAR, notatki checklist) nigdy nie są wysyłane, żeby uniknąć ryzyka PII w tekście dowolnym.
- Dane osobowe (User/DepartmentEmployee) są zastępowane pseudonimami per-run typu "Monter #3", budowanymi od nowa przy każdej generacji (nie stały globalny mapping).
- Generacja tylko na żądanie (przycisk), bez schedulera/crona.
- Model `DailyBriefing` przechowuje pełną historię (treść, zużycie tokenów, zanonimizowany payload do audytu) - kolumna `raw_aggregated_data` zawiera tylko wersję zanonimizowaną.

**Wykresy i wskaźniki (od 2026-12-15):** briefing ma kafelki KPI ze zmianą względem poprzedniego okresu o tej samej długości i do 12 wykresów (listy w czasie, NG% w czasie, Pareto punktów NG, NG% wg szablonu, klienta, produktu i montera, średni czas wg szablonu, raporty produkcyjne w czasie, wg kategorii, działu i statusu), każdy z tabelą danych pod spodem. Tekst AI ma 5 sekcji (Podsumowanie, Co się poprawiło, Co się pogorszyło, Anomalie i trendy, Priorytety) i odwołuje się do numerów wykresów z listy `wykresy` w payloadzie. Dane do wykresów to ten sam zanonimizowany payload, który idzie do AI (`DailyBriefing.raw_aggregated_data`), więc wykresy starego briefingu da się odtworzyć, a briefing sprzed zmiany pokazuje się bez wykresów. Specyfikację wykresów robi `briefing_charts.build_charts` (jedna dla ekranu i PDF), ekran rysuje Chart.js (`drawBriefingCharts` w `templates/admin/stats.html`), PDF ReportLab (`briefing_pdf_charts.py`, `_briefing_chart_block` w `pdf_generator.py`), kolory z logo (granat `#1a5276`, morski, stalowy) i kolory znaczeń (NG czerwony). Szeregi w czasie: dzień do 45 dni, tydzień do 180, dalej miesiąc. Rankingi klienta i produktu pomijają pozycje z mniej niż 10 ocenionymi punktami. **Podpięcie nowego źródła (np. Kontroli etapowej):** funkcja `(od, do) -> dict` w `briefing_service.SOURCES` i funkcja budująca wykres w `briefing_charts.CHART_BUILDERS`, reszta działa bez zmian (kontrola etapowa celowo nie jest jeszcze podpięta). Do AI idą tylko pseudonimy monterów, ale nazwy klientów i produktów z kodu QR listy są wysyłane (decyzja do potwierdzenia). **Generowanie w tle (2026-12-15):** hosting przerywa żądania po ok. 30 s (przeglądarka dostaje "Błąd połączenia", choć serwer kończy pracę), więc `POST /admin/briefing/generate` zakłada wiersz `DailyBriefing` ze `status='running'`, odpowiada od razu (202, `pending`, `id`) i liczy w wątku (`_run_briefing_job`), a ekran odpytuje `GET /admin/briefing/<id>` co 3 s (`running`, `done`, `error` z komunikatem, wpis `running` starszy niż 10 min staje się błędem). Kolumny `status` i `error_text` dodaje `_migrate_schema`, historia pokazuje tylko `done`. W testach (`app.testing`) zadanie idzie synchronicznie. Nigdy nie wołaj `Report.score` w pętli po raportach (zapytanie na każdą listę, kilkadziesiąt sekund dla kilku miesięcy), oceny liczy `Report.grade_for_pct` z jednego zapytania zbiorczego.
Testy: `tests/test_briefing_wykresy.py`.

Implementacja: `briefing_service.py` (agregacja + anonimizacja + wywołanie Claude), route'y `POST /admin/briefing/generate` i `GET /admin/briefing/<id>` w `app.py`, panel w `templates/admin/stats.html`. Testy: `tests/test_briefing.py` (mockują Claude, brak realnych wywołań sieciowych w testach).

Wymaga `ANTHROPIC_API_KEY` w `.env` (lokalnie i na serwerze produkcyjnym) - bez niego moduł zwraca czytelny błąd "nieskonfigurowane" zamiast się wysypać.

---

## Narzędzie: Zbiorczy wpis list kontrolnych (`tools/bulk_checklist_entry.py`)

Desktopowy program (Python + tkinter, bez dodatkowych zależności) do masowego wpisywania serii list kontrolnych (np. 30 sztuk tego samego produktu dla klienta) do bazy profit, tak jakby kontrola faktycznie się odbyła (status `completed`, punkty OK, wybrana data/godzina). Łączy się przez REST `/api/v1` (klucz API), nigdy bezpośrednio z bazą - dzięki temu przechodzi tę samą walidację i trafia do `AuditLog`, i może działać z dowolnego komputera z dostępem do adresu serwera.

Stan na 2026-09-11 (wdrożone na produkcję):
- `POST /api/v1/checklists` rozszerzone o `quantity`, `operator`/`operator_id`, `completed`, `performed_at`, `template_name`.
- Pole `installers` (nazwa lub `{name/installer_id, role, is_at_fault}`) jest przypisywane do **każdego** punktu checklisty typu `installer` w **każdym** raporcie serii - samo zaznaczenie OK nie wystarcza dla punktów "kto montował".
- Nowe endpointy: `GET /api/v1/users`, `GET /api/v1/installers`.
- Konfiguracja (adres serwera + API_KEY) zapisywana lokalnie na komputerze użytkownika w `C:\Users\Marek Palczowski\.profit_bulk_checklist_config.json` (poza repo, nie w git, zawiera klucz API w czystym tekście - nie kopiować między komputerami bez potrzeby).
- Pełna dokumentacja: `tools/README_bulk_checklist_entry.md`.

Ten program jest w trakcie dalszej rozbudowy - przed kolejnymi zmianami sprawdź README i historię commitów gałęzi `feature/bulk-checklist-entry-api` i `feature/checklist-installer-assignment` (już zmergowane do `main`) dla kontekstu decyzji projektowych (np. dlaczego `installers` stosowane do WSZYSTKICH punktów typu `installer` w raporcie, nie per-punkt).

---

## Deploy na serwer

### Skrypt jednym kliknięciem
`D:\Dane\Desktop\deploy-profit.ps1` - wykonuje kolejno:
1. `git push` na GitHub (token PAT w zmiennej `$GH_TOKEN` - aktualizować gdy wygaśnie)
2. SSH `git pull origin main` na serwerze `host82388@host82388.iqhs.pl`
3. `touch ~/profit/tmp/restart.txt` - restart aplikacji Passenger

**Ważne:** ten skrypt NIE uruchamia `pip install`. Jeśli zmiana dodaje nową zależność do `requirements.txt`, trzeba ją doinstalować ręcznie w venv serwera PRZED restartem (patrz niżej) - inaczej restart wysypuje CAŁĄ aplikację (nie tylko nową funkcję), bo import w `app.py` się wywala.

### Dane serwera
- **Host:** `host82388.iqhs.pl`, użytkownik `host82388`
- **Panel:** własny panel hostingu "EVO" (`host82388.iqhs.pl:2222/evo/`), NIE standardowy cPanel - mimo że komponenty (CloudLinux, konwencje `.htaccess`) wyglądają jak cPanel. Brak przycisku do czyszczenia cache w "Funkcjach zaawansowanych".
- **Klucz SSH:** `C:\Users\Marek Palczowski\.ssh\profitsys_rsa`
- **Serwer aplikacji:** nginx + Phusion Passenger, Python 3.11
- **Venv aplikacji:** `~/virtualenv/profit/3.11` (Python 3.11.15), aktywacja: `source ~/virtualenv/profit/3.11/bin/activate`. Tu trzeba `pip install` każdą nową zależność przed restartem.
- **Restart:** `touch ~/profit/tmp/restart.txt`
- **Ścieżka projektu:** `~/profit`
- `wsgi.py` na serwerze wywołuje `init_db()`/`db.create_all()` przy każdym imporcie - nowe tabele (nowe `db.Model`) tworzą się same przy restarcie, nie trzeba ręcznej migracji przez SSH. Da się to samo zweryfikować z wyprzedzeniem: `cd ~/profit && source ~/virtualenv/profit/3.11/bin/activate && python -c "from app import app, init_db; init_db()"` - bezpieczne, `create_all()` nie rusza istniejących tabel, i łapie błędy importu nowej zależności zanim dotknie się `restart.txt`.

### Ręczny deploy (bez skryptu)
```powershell
git push https://<TOKEN>@github.com/m3rsky/profit.git main
ssh -i "C:\Users\Marek Palczowski\.ssh\profitsys_rsa" host82388@host82388.iqhs.pl "cd ~/profit && git pull origin main && touch tmp/restart.txt"
```

### Zmienne środowiskowe (`.env`, niecommitowany)

Plik `.env` w katalogu projektu (lokalnie i na serwerze) musi zawierać:
```
SECRET_KEY=...         # klucz sesji Flask
API_KEY=...            # klucz do autoryzacji /api/v1/* (integracje zewnętrzne, np. Streamsoft, narzędzie bulk_checklist_entry.py)
ANTHROPIC_API_KEY=...  # klucz do Claude API (moduł "Poranny Briefing", /admin/briefing/*)
POST_NAME=...          # konto pocztowe (pełny adres), patrz sekcja "Poczta"
POST_PASS=...
SERV_SMTP=...          # serwer SMTP
SERV_POP=...           # serwer POP3
SERV_PORT=587          # port SMTP (STARTTLS)
```

- Bez `API_KEY` w `.env` na serwerze `Config.API_KEY` spada na wartość domyślną `change-this-api-key` - upewnij się, że serwer produkcyjny ma ustawiony własny, wygenerowany klucz.
- Bez `ANTHROPIC_API_KEY` moduł "Poranny Briefing" zwraca czytelny błąd zamiast 500, ale nie wygeneruje briefingu.
- **Preferuj prawdziwy plik `.env`** na serwerze nad panelem EVO/cPanel do ustawiania zmiennych środowiskowych - patrz pułapka niżej. Weryfikacja bez ujawniania wartości: `awk -F= '{print $1": len="length($2)}' ~/profit/.env`.

---

## Znane pułapki (deploy i infrastruktura serwera)

- **Panel EVO/cPanel "Setup Python App" do zmiennych środowiskowych jest niewiarygodny na tym serwerze.** Zapisuje `SetEnv` do `.htaccess`, ale realny stos to nginx + Passenger, a nginx nie czyta `.htaccess` w ogóle - zmienne wyglądają na "dodane" i nawet resolvują się poprawnie przy weryfikacji przez SSH (bo wrapper CloudLinuksa wstrzykuje je do interaktywnej sesji), ale nigdy nie docierają do działającej aplikacji. Zawsze zakładaj `.env` ręcznie zamiast polegać na tym panelu.
- **Duplikacja query stringa przez serwer WWW (rozwiązane, ale mechanizm zostaje na stałe jako zabezpieczenie).** Serwer potrafił duplikować cały query string w requeście (np. `?foo=bar` docierało do WSGI jako `foo=bar?foo=bar`), przez co pierwszy parametr parsował się poprawnie, a każdy kolejny dostawał doklejony ogon i psuł strict parsing (np. `datetime.strptime`), co przy wspólnym `try/except` dla wielu parametrów potrafiło zresetować cały filtr do wartości domyślnych. Naprawione dwuwarstwowo: (1) middleware w `wsgi.py` obcina `QUERY_STRING` na pierwszym `?` (naprawa główna, na poziomie całej aplikacji - zostaw ją na stałe), (2) `admin_stats()` w `app.py` dodatkowo waliduje `inst_date_from`/`inst_date_to` niezależnie od siebie. Jeśli pojawi się zgłoszenie w stylu "filtr/parametr w URL nic nie zmienia, zawsze pokazuje to samo" - to nie cache, tylko ewentualny nawrót tego mechanizmu; sprawdź najpierw czy middleware nadal jest na miejscu.
- **Nowa zależność w `requirements.txt` = wymagany ręczny `pip install` w `~/virtualenv/profit/3.11` przed restartem Passengera.** Inaczej pada cała aplikacja, nie tylko nowa funkcja.

---

## Bezpieczeństwo i pliki niecommitowane

- `.env` (sekrety), `instance/` (baza SQLite), `venv/`, `static/*_uploads/`, `.claude/` - w `.gitignore`, nigdy nie commitować.
- `C:\Users\Marek Palczowski\.profit_bulk_checklist_config.json` (klucz API narzędzia bulk_checklist_entry.py) - lokalny, poza repo.
- Ten plik (`CLAUDE.md`) **jest** commitowany i publikowany na GitHub celowo, żeby umożliwić pracę z innego komputera - nie wklejaj tu nigdy realnych wartości sekretów (kluczy API, tokenów, haseł), tylko nazwy zmiennych i ścieżki do miejsc, gdzie są przechowywane.
