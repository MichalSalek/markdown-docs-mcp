# markdown-docs-mcp

[English](README.md) | **Polski**

> Wyszukiwarka dokumentacji Markdown dla agentów kodujących, dostępna przez MCP. Konfiguruje się ją jednym poleceniem, a do działania nie potrzebuje modelu, bazy danych ani procesów w tle. Przy każdym fragmencie podaje, skąd pochodzi i czy dokument nadal obowiązuje.

Agent, który chce wiedzieć "dlaczego tak zdecydowaliśmy" albo "jak długo trzymamy kopie zapasowe", zwykle szuka słów w plikach, otwiera kilkanaście z nich i czyta większość. Łatwo mu wtedy wziąć zeszłoroczny plan za zasadę, która nadal obowiązuje. Ten serwer odpowiada na takie pytanie kilkoma fragmentami. Przy każdym podaje ścieżkę, numery linii i rodzaj dokumentu: obowiązujący, historyczny albo napisany dla czytelników z zewnątrz. Gdy najlepsze fragmenty prawdopodobnie nie odpowiadają na pytanie, wynik zaczyna się od ostrzeżenia, a agent dostaje wskazówkę, żeby poszukać w plikach.

## Instalacja

Potrzebne są Git i [uv](https://docs.astral.sh/uv/getting-started/installation/). W katalogu projektu wpisz:

```sh
uvx --from git+https://github.com/MichalSalek/markdown-docs-mcp markdown-docs-mcp init
```

Polecenie znajduje pliki Markdown, zapisuje plik `markdown-docs.toml` z komentarzami i wypisuje gotowe wpisy do konfiguracji Claude Code, Codex i OpenCode. W Claude Code wystarczy jeszcze jedno polecenie:

```sh
claude mcp add --scope project docs -- uvx --from git+https://github.com/MichalSalek/markdown-docs-mcp markdown-docs-mcp serve
```

Agent sam uruchamia serwer na początku sesji, komunikuje się z nim przez standardowe wejście i wyjście, a na końcu go zatrzymuje. Nie trzeba pilnować portu, usługi ani pliku z indeksem. Wpisy dla pozostałych agentów są w katalogu [examples/clients](examples/clients).

Dwa kolejne polecenia pokazują to, co widzi agent. W dalszej części `markdown-docs-mcp` oznacza całe `uvx --from ... markdown-docs-mcp`.

```sh
markdown-docs-mcp search when is the deposit released --keywords "deposit return days"
markdown-docs-mcp doctor      # co jest przeszukiwane i jako jaki rodzaj, co pominięte i dlaczego, które wzorce do niczego nie pasują
```

## Co dostaje agent

Serwer ma jedno narzędzie, `search_docs`. Przyjmuje pytanie, słowa kluczowe, opcjonalnie rodzaj dokumentu i liczbę fragmentów. Tak wygląda prawdziwa odpowiedź z [wymyślonej dokumentacji](tests/corpus), której używają testy:

```text
[1] docs/deposits.md:10-13 | current
Deposits > When it is released
## When it is released

The deposit is released two days after the return. The two days give a volunteer time to inspect the tool. If the
tool is damaged, the workshop keeps the cost of the repair and releases the rest.

[2] docs/archive/deposits-2023.md:3-5 | history
Deposits in 2023 > When a deposit is released
## When a deposit is released

The deposit is released seven days after the return. Members complained that this is too long.

...

Next in the ranking (text not shown):
- CHANGELOG.md:3-6 | history | 2.4.0
- docs/reservations.md:8-11 | current | Overdue tools
```

Każdy z tych dokumentów podaje inny termin zwrotu kaucji. Z oznaczenia w pierwszej linii każdego fragmentu agent wie, którego ma się trzymać.

## Jak to działa

**Które pliki.** Serwer przeszukuje wszystkie pliki Markdown, które Git śledzi albo dodałby po `git add`, więc obowiązują dotychczasowe reguły ignorowania. Repozytoria zagnieżdżone i submoduły też są przeszukiwane, a dowiązania symboliczne są pomijane. Gdy Git odmówi podania listy plików, zamiast wyników pojawia się komunikat o tym, bo nie da się wtedy ustalić, które pliki są ignorowane. Jeśli katalog nie jest repozytorium, serwer przeszukuje go w całości z wyjątkiem podkatalogów ukrytych i generowanych.

**Kiedy są czytane.** Serwer czyta pliki dopiero wtedy, gdy dostanie pytanie. Porównuje ich rozmiary i daty, wczytuje te, które się zmieniły, i odpowiada na podstawie migawki, czyli stanu dokumentacji z tej chwili. Dzięki temu znajdzie nawet zdanie dopisane sekundę wcześniej, a gdy dwa pytania przyjdą jednocześnie, żadna odpowiedź nie powstanie z plików wczytanych tylko częściowo. Gdy nie ma pytań, serwer nic nie robi.

**Rodzaj dokumentu.** Decydują o nim wzorce z konfiguracji, chyba że w samym dokumencie jest informacja, że jest nieaktualny: `status: superseded` we front matter, `> **Status:** deprecated` albo sekcja "Status" w dokumencie opisującym decyzję. Taka informacja jest ważniejsza niż wzorce. Dokumenty historyczne i te dla czytelników z zewnątrz są niżej w wynikach, ale nadal można je znaleźć. Jeśli wyszukiwarka przez taki zapis źle rozpozna rodzaj jakiegoś pliku, wystarczy wpisać ten jeden plik na listę `current`.

**Dopasowanie.** Fragmenty są oceniane metodą BM25, na podstawie całych słów i ich pierwszych czterech liter. Formy tego samego słowa zwykle zaczynają się tak samo, więc "płatność" znajduje też "płatności" i "płatnością", bez słownika i bez stemmera. Agent podaje także słowa kluczowe, czyli słowa, których spodziewa się w odpowiedzi, również w innym języku niż pytanie. Zna synonimy, a to właśnie dla nich najczęściej dodaje się embeddingi.

**Słabe dopasowanie.** Punktacja najlepszego fragmentu jest oceniana w stosunku do tego, ile słów ma pytanie i jak rzadko występują one w dokumentacji. Gdy wypada słabo, odpowiedź zaczyna się od `WEAK MATCH` i rady, żeby poszukać w plikach. Ten sam próg działa w projekcie z dziesięcioma dokumentami i z kilkoma tysiącami, a także przy dwóch i przy dwunastu słowach kluczowych.

```mermaid
flowchart LR
    Q[pytanie + słowa kluczowe] --> R[odczyt zmienionych plików]
    R --> S[(migawka)]
    S --> B[BM25 na słowach<br/>i ich początkach]
    B --> K[wagi rodzajów,<br/>bez kopii]
    K --> W{dość<br/>mocne?}
    W -- tak --> A[fragmenty + dalsze dokumenty]
    W -- nie --> N[WEAK MATCH + fragmenty]
```

## Ustawienia

Plik zapisany przez `init` działa bez żadnych zmian:

```toml
root = "."
# exclude = ["drafts/**"]

[kinds]                       # wszystko jest "current", czyli obowiązuje, dopóki nie zdecydujesz inaczej
history = ["**/CHANGELOG.md", "**/archive/**"]
content = ["**/blog/**"]

[search]
language = "any"              # "en" albo "pl" podpowiada agentowi, w jakim języku pytać
```

W katalogu [examples](examples) są przykładowe konfiguracje dla jednego repozytorium, dla monorepo i dla kilku repozytoriów obok siebie. Gdy w konfiguracji jest błąd, program podaje numer linii i, jeśli to możliwe, ustawienie, o które prawdopodobnie chodziło. Zmiany w konfiguracji działają od następnej sesji agenta. Pytania agentów nie są zapisywane, dopóki nie podasz pliku w sekcji `[log]`. Wtedy zostają na Twoim komputerze przez tyle dni, ile ustawisz, i są najlepszym źródłem nowych pytań testowych.

Dla klientów MCP, które łączą się przez HTTP, jest polecenie `markdown-docs-mcp serve --http 8000`. Serwer nasłuchuje wtedy na `127.0.0.1`.

## Czy znajduje właściwy dokument?

Pomiar obejmuje 76 pytań ze znaną odpowiedzią i 15 pytań bez odpowiedzi. Dotyczą dokumentacji [Kubernetesa](https://github.com/kubernetes/website) po angielsku i po polsku oraz [Backstage](https://github.com/backstage/backstage). Pytania napisał model językowy na podstawie wylosowanych sekcji i nie widział przy tym wyników wyszukiwania. Słowa kluczowe dopisał drugi model, tak jak robi to agent, bez zaglądania do dokumentacji. Pytania podzielono na połowę rozwojową i odłożoną. Ustawienia dobrano na połowie rozwojowej i na pytaniach o dwa prywatne projekty.

| | Pytania odłożone | Pytania rozwojowe |
|---|---|---|
| Właściwy dokument w pierwszej piątce, pytanie ze słowami kluczowymi | 38 z 38 | 38 z 38 |
| Właściwy dokument w pierwszej piątce, samo pytanie | 34 z 38 | 31 z 38 |
| Samo pytanie, bez dopasowania początków słów | 28 z 38 | 30 z 38 |
| Właściwa sekcja w pierwszej piątce, pytanie ze słowami kluczowymi | 29 z 33 | 30 z 33 |
| Odpowiedź istnieje, a pojawia się `WEAK MATCH` (ze słowami kluczowymi / samo pytanie) | 0 / 6 z 38 | 0 / 2 z 38 |
| Odpowiedzi nie ma i pojawia się `WEAK MATCH`, pytanie ze słowami kluczowymi | 0 z 7 | 2 z 8 |

Co wynika z tych liczb:

- **Najwięcej dają słowa kluczowe.** Gdy są podane, właściwy dokument znajduje się dla wszystkich 76 pytań, nawet bez dopasowywania początków słów. Oba projekty są znane, więc model, który dopisywał słowa kluczowe, znał ich słownictwo. W prywatnej dokumentacji wynik będzie niższy: na 238 pytań o dwa prywatne projekty, w większości po polsku i zadanych tak, jak robi to agent, wyszukiwarka znajduje właściwy dokument w 227 przypadkach.
- **Dopasowywanie początków słów** pomaga, gdy pytanie nie ma słów kluczowych. Najwięcej daje w polskiej dokumentacji, gdzie wyszukiwarka znajduje dzięki niemu właściwy dokument dla 14 z 16 pytań zamiast dla 10.
- **Ostrzeżenie o słabym dopasowaniu** ani razu nie pojawiło się niepotrzebnie, gdy pytanie miało słowa kluczowe, ale większości pytań bez odpowiedzi nie wykrywa. W projektach z dziesięcioma dokumentami wychwytuje 8 z 15 takich pytań, w trzech dużych dokumentacjach 2 z 15. W trakcie prac sprawdzono też inne sygnały, na przykład jaka część słów z pytania jest we fragmencie i o ile niższą punktację mają następne wyniki. Żaden nie odróżniał lepiej pytań z odpowiedzią od pytań bez odpowiedzi.
- **Wektory nie pomogły.** W obu dokumentacjach Kubernetesa, na 46 pytaniach, wyszukiwanie po słowach znajduje właściwy dokument dla 46 pytań ze słowami kluczowymi i dla 43 bez nich. Po dodaniu rankingu według znaczenia (E5-small, udział 0,3) jest to 45 i 41, choć bez słów kluczowych właściwy dokument stoi wtedy trochę wyżej. Sam ranking według znaczenia daje 37 trafień. Pierwszy odczyt trwa z nim na procesorze około pół godziny, a bez niego cztery sekundy.

Pełne tabele, także z czasem odczytu plików i wyszukiwania, są w pliku [evals/RESULTS.md](evals/RESULTS.md). Pomiar można powtórzyć tak:

```sh
uv run python evals/fetch.py
uv run python evals/measure.py                              # poniżej minuty
uv run --extra vectors python evals/measure.py --vectors    # także porównanie z wektorami, pół godziny
```

Tak samo można zmierzyć własną dokumentację. Wystarczy zapisać pytania w takiej postaci jak [te](evals/backstage/questions.json) i uruchomić `markdown-docs-mcp eval questions.json`.

## Ograniczenia

- Pełna odpowiedź może wymagać drugiego dokumentu, którego agent nie otworzy, bo pierwsze fragmenty wyglądają na wystarczające. W prywatnym teście wcześniejszej wersji agenci odpowiadali na 24 pytania o jedną dokumentację. Z wyszukiwarką zużywali o 38% mniej tokenów (mediana sesji), ale dali 20 pełnych odpowiedzi, a bez niej, pracując na samych plikach, 22. Dlatego w tamtym projekcie wyszukiwarka pozostała wyłączona.
- Brak ostrzeżenia `WEAK MATCH` niczego nie gwarantuje. Gdy dokumentacja opisuje temat, ale pomija szczegół, o który pyta agent, wynik zwykle wygląda tak samo wiarygodnie jak każdy inny.
- W językach zapisywanych bez odstępów, takich jak chiński, japoński i tajski, cała fraza liczy się jako jedno słowo, więc wyszukiwanie działa słabo.
- Serwer trzyma całą wczytaną dokumentację w pamięci. Zajmuje około 100 MB przy projekcie przeciętnej wielkości i 300 MB przy angielskiej dokumentacji Kubernetesa z blogiem, czyli przy 2588 dokumentach.

## Podobne narzędzia

Sam pomysł nie jest nowy. [qmd](https://github.com/tobi/qmd) ma też wektory i reranker, [gnosis-mcp](https://github.com/nicholasglazer/gnosis-mcp) korzysta z SQLite albo PostgreSQL, [doctree-mcp](https://github.com/joesaby/doctree-mcp) porusza się po drzewie nagłówków, a [grepnotes](https://github.com/LuthfiMirza/grepnotes) nie ma żadnych zależności. Ten projekt łączy cztery rzeczy: rodzaj dokumentu przy każdym fragmencie, wyraźne ostrzeżenie o słabym dopasowaniu, dopasowywanie odmienionych słów bez stemmera i pomiar na odłożonych pytaniach, który pokazuje także słabe wyniki tego narzędzia.

## Praca nad kodem

```sh
uv sync
uv run pytest                 # poniżej dziesięciu sekund
uv run mypy && uv run ruff check .
```

Moduły są wymienione w kolejności zależności i każdy korzysta tylko z wcześniejszych: [config](src/markdown_docs/config.py), [chunking](src/markdown_docs/chunking.py), [documents](src/markdown_docs/documents.py), [lexical](src/markdown_docs/lexical.py), [index](src/markdown_docs/index.py), [search](src/markdown_docs/search.py), [passages](src/markdown_docs/passages.py), [server](src/markdown_docs/server.py). Dokładna kolejność wyników dla piętnastu pytań i dokładna treść, którą dostaje agent, są zapisane w [tests/golden](tests/golden), więc każdą ich zmianę widać w diffie.

Kod napisali agenci kodujący według moich wymagań, a jego działanie sprawdzają testy i pomiary opisane wyżej.

Licencja MIT.
