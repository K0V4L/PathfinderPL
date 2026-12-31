# PathfinderPL

Własne polskie tłumaczenie gry **Pathfinder: Wrath of the Righteous**, tworzone od zera z angielskiego oryginału.

**Stan (31.12.2026):** przetłumaczone są cały interfejs, zasady, przedmioty, encyklopedia, wydarzenia krucjaty i duża część dialogów (74 356 ze 110 395 tekstów). Pozostałe dialogi wyświetlają się na razie po angielsku. Terminy opisuje [slownik.md](slownik.md).

## Jak to działa

Spolszczenie zajmuje w grze miejsce języka niemieckiego, więc angielski pozostaje dostępny. Teksty jeszcze nieprzetłumaczone wyświetlają się po angielsku.

W repozytorium są tylko polskie teksty i skróty oryginałów. Plików gry nie dodajemy, bo należą do wydawcy.

## Instalacja

Potrzebny jest Python 3.8 lub nowszy. Folder gry otworzysz w Steam przez *Zarządzaj → Przeglądaj pliki lokalne*.

    python3 spolszczenie.py install "FOLDER_GRY"

Potem w grze: *Options → Language → Deutsch*. Po aktualizacji gry uruchom to samo polecenie ponownie. Oryginalny plik wraca po poleceniu:

    python3 spolszczenie.py restore "FOLDER_GRY"

## Tłumaczenie

Skopiuj `enGB.json` z gry do folderu `zrodlo/`, który git pomija.

    python3 spolszczenie.py stats zrodlo/enGB.json
    python3 spolszczenie.py todo zrodlo/enGB.json --max-words 5
    # uzupełnij pola "pl" w robocze/partia.json
    python3 spolszczenie.py import zrodlo/enGB.json robocze/partia.json --to interfejs
    python3 spolszczenie.py check zrodlo/enGB.json

Import odrzuca teksty, w których zgubiono znaczniki gry, takie jak `{g|...}`, `{name}` czy `<b>`. Znacznik `{mf|zrobiłeś|zrobiłaś}` można dodawać wszędzie tam, gdzie polski wymaga rodzaju.

Testy: `python3 -m unittest discover tests`
