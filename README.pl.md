# markdown-docs-mcp

[English](README.md) | **Polski**

> Dzięki temu serwerowi MCP agent kodujący może zapytać o coś, co jest opisane w dokumentacji Markdown Twojego projektu, i dostać kilka pasujących fragmentów. Przy każdym widzi ścieżkę pliku i oznaczenie: treść obowiązująca, historia albo treść dla czytelników z zewnątrz. Serwer działa na Twoim komputerze i nie potrzebuje modelu, bazy danych ani indeksu, o który trzeba dbać.

![Ile agent czyta, żeby odpowiedzieć na jedno pytanie](evals/charts/one-question.pl.svg)

## Do czego to służy

Agent kodujący stale czegoś szuka w dokumentacji: dlaczego podjęto jakąś decyzję, jak długo trzymane są kopie zapasowe, która zasada obowiązuje. Szuka słów, otwiera pliki i czyta tekst wokół trafień. Każdy otwarty plik kosztuje tokeny i czas, a większość tekstu nie ma związku z pytaniem.

Ten serwer daje agentowi krótszą drogę do dokumentacji. Agent zadaje jedno pytanie i dostaje kilka pasujących fragmentów, więc zużywa mniej tokenów i szybciej odpowiada. Wie też, który dokument obowiązuje, a bez takiej informacji zeszłoroczny plan wygląda dokładnie tak samo jak aktualna zasada.

| Agent chce wiedzieć | Gdy ma same pliki | Gdy ma ten serwer |
|---|---|---|
| jaka jest zasada | szuka słowa i otwiera pliki, w których ono występuje | zadaje jedno pytanie i dostaje fragmenty z odpowiedzią |
| czy ta zasada nadal obowiązuje | musi się tego domyślić z tekstu | widzi oznaczenie `current`, `history` albo `content` |
| gdzie dokładnie to zapisano | musi pamiętać, który plik otworzył | dostaje ścieżkę i numery linii przy każdym fragmencie |
| czy dokumentacja w ogóle o tym mówi | czyta dalej, aż zrezygnuje | dostaje ostrzeżenie `WEAK MATCH`, gdy nawet najlepszy fragment słabo pasuje |

![Dwa dokumenty podają co innego, a oznaczenie mówi, który obowiązuje](evals/charts/kinds.pl.svg)

## Instalacja

Potrzebne są Git i [uv](https://docs.astral.sh/uv/getting-started/installation/), który sam pobiera właściwą wersję Pythona. W katalogu projektu wpisz:

```sh
uvx --from git+https://github.com/MichalSalek/markdown-docs-mcp markdown-docs-mcp init
```

Polecenie znajduje pliki Markdown, zapisuje plik `markdown-docs.toml` z komentarzami i wypisuje gotowe wpisy do konfiguracji Claude Code, Codex i OpenCode. W Claude Code wystarczy jeszcze jedno polecenie:

```sh
claude mcp add --scope project docs -- uvx --from git+https://github.com/MichalSalek/markdown-docs-mcp markdown-docs-mcp serve
```

Od następnej sesji agent sam uruchamia serwer i zatrzymuje go, gdy sesja się kończy. Wpisy dla pozostałych agentów są w katalogu [examples/clients](examples/clients).

Żeby zobaczyć to, co widzi agent, zainstaluj polecenie także dla siebie:

```sh
uv tool install git+https://github.com/MichalSalek/markdown-docs-mcp
markdown-docs-mcp search "jak uruchomić testy" --keywords "test command setup"
markdown-docs-mcp doctor      # co jest przeszukiwane i jako jaki rodzaj, co pominięte i dlaczego
```

## Przed i po

Agent odpowiedział na 37 pytań z narzędziami do szukania i czytania plików, które ma zawsze, a potem jeszcze raz, dodatkowo z tym serwerem. Pytania dotyczą dokumentacji [Kubernetesa](https://github.com/kubernetes/website) i [Backstage](https://github.com/backstage/backstage). Na 30 z nich jest tam odpowiedź, na 7 jej nie ma. Każde pytanie dostały po trzy razy dwa modele, za każdym razem w nowej sesji, co daje 444 sesje. Odpowiedzi ocenił inny model, który nie wiedział, czy agent miał wyszukiwarkę.

![Ten sam agent z samymi plikami i z wyszukiwarką](evals/charts/before-and-after.pl.svg)

<!-- sessions -->
|  | Sonnet 5.6, same pliki | Sonnet 5.6, z wyszukiwarką | Haiku 5.5, same pliki | Haiku 5.5, z wyszukiwarką |
| --- | ---: | ---: | ---: | ---: |
| Tekst przeczytany przez agenta, znaków na pytanie | 11 288 | 7 248 | 13 570 | 8 736 |
| Przetworzone tokeny na pytanie | 31 331 | 22 855 | 37 096 | 23 140 |
| Wywołania narzędzi na pytanie | 2,6 | 1,5 | 3,3 | 2,0 |
| Koszt 100 pytań oszacowany przez Claude Code | 2,66 $ | 1,86 $ | 0,19 $ | 0,12 $ |
| Czas do odpowiedzi, mediana w sekundach | 4,8 | 4,1 | 5,3 | 3,7 |
| Pełne odpowiedzi | 81 z 90 | 82 z 90 | 75 z 90 | 73 z 90 |
| Niepełne odpowiedzi | 7 z 90 | 4 z 90 | 13 z 90 | 13 z 90 |
| Błędne odpowiedzi | 2 z 90 | 4 z 90 | 2 z 90 | 4 z 90 |
| Rozpoznane pytania, na które w dokumentacji nie ma odpowiedzi | 21 z 21 | 21 z 21 | 21 z 21 | 21 z 21 |
<!-- /sessions -->

- **Mniej tokenów i szybsza odpowiedź.** Z wyszukiwarką agent zużył o jedną trzecią mniej tokenów, przeczytał o około jedną trzecią mniej tekstu i o 40% rzadziej używał narzędzi. Koszt spadł o 30%, a odpowiedź przychodziła szybciej w obu modelach.
- **Odpowiedzi są tak samo dobre jak wcześniej.** Dokumentacja jest ta sama, krótsza jest tylko droga do niej: bez wyszukiwarki agent dał 156 pełnych odpowiedzi na 180, a z wyszukiwarką 155. Błędne odpowiedzi były rzadkie, 4 bez wyszukiwarki i 8 z nią, a te 8 dotyczy trzech pytań. Przy jednym z nich agent dostał fragmenty bez odpowiedzi i uznał, że dokumentacja jej nie zawiera.
- **Na pierwszą odpowiedź w sesji czasem trzeba poczekać, bo serwer dopiero czyta pliki.** Przy 2588 dokumentach Kubernetesa trwa to około czterech sekund, a w projekcie zwykłej wielkości znacznie mniej niż sekundę. Zmierzone czasy tego nie obejmują, bo serwer był już uruchomiony.

## Co dostaje agent

Serwer ma jedno narzędzie, `search_docs`. Przyjmuje pytanie, słowa kluczowe, opcjonalnie rodzaj dokumentu i liczbę fragmentów. Tak wygląda odpowiedź na podstawie [wymyślonej dokumentacji](tests/corpus) używanej w testach. Po drugim fragmencie została skrócona:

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

[...]

Next in the ranking (text not shown):
- CHANGELOG.md:3-6 | history | 2.4.0
- docs/reservations.md:8-11 | current | Overdue tools
[...]
```

## Jak to działa

![Droga pytania przez serwer](evals/charts/pipeline.pl.svg)

- **Pliki.** Przeszukiwane są wszystkie pliki `.md`, `.mdx` i `.markdown`, które Git śledzi albo które dodałoby polecenie `git add`, więc pliki ignorowane przez Git są pomijane także tutaj. Przeszukiwane są też repozytoria zagnieżdżone i submoduły, a dowiązania symboliczne są pomijane. Katalog, który nie jest repozytorium, jest przeszukiwany w całości z wyjątkiem podkatalogów ukrytych i generowanych.
- **Zawsze aktualna treść.** Przed każdą odpowiedzią serwer porównuje rozmiary i daty plików i czyta te, które się zmieniły. Znajdzie więc nawet zdanie dopisane sekundę wcześniej, a gdy dwa pytania przyjdą jednocześnie, żadna odpowiedź nie powstanie z plików wczytanych tylko częściowo.
- **Rodzaje dokumentów.** Wzorce w konfiguracji mówią, co jest historią, a co treścią dla czytelników z zewnątrz. Dokument, w którym jest napisane, że jest nieaktualny, trafia do historii niezależnie od tego, w jakim katalogu leży. Wystarczy `status: superseded` we front matter, `> **Status:** deprecated` albo taki sam status w sekcji "Status" dokumentu opisującego decyzję.
- **Dopasowanie.** Fragmenty są oceniane metodą BM25, na podstawie całych słów i ich pierwszych czterech liter. Formy tego samego słowa zwykle zaczynają się tak samo, więc pytanie ze słowem "płatność" pasuje też do tekstu, w którym jest "płatności" albo "płatnością", bez słownika i bez stemmera. Agent dodaje słowa kluczowe, czyli słowa, których spodziewa się w odpowiedzi, także synonimy i odpowiedniki w innym języku.
- **Słabe dopasowanie.** Wynik najlepszego fragmentu jest przeliczany według tego, ile słów ma pytanie i jak rzadko występują one w dokumentacji. Gdy jest niższy od ustalonego progu, odpowiedź zaczyna się od `WEAK MATCH` i rady, żeby poszukać w plikach. Próg jest ten sam dla dziesięciu dokumentów i dla kilku tysięcy.

<details>
<summary>Dokładne reguły</summary>

- Dokument jest dzielony według nagłówków na fragmenty do 1400 znaków. Bloki kodu i tabele pozostają czytelne po podziale, bo znacznik bloku kodu i nagłówek tabeli powtarzają się w każdej części. Razem z tekstem przeszukiwana jest nazwa pliku (dla `README` nazwa katalogu) i ścieżka nagłówków.
- Wielkość liter i znaki diakrytyczne nie mają znaczenia. BM25 używa k1 = 1,5 i b = 0,75, a punkty za pytanie i za słowa kluczowe są sumowane.
- Punkty są mnożone przez 0,7 dla dokumentów `history` i przez 0,55 dla dokumentów `content`. Gdy agent pyta tylko o jeden rodzaj, te wagi nie działają.
- Z jednego dokumentu pochodzą najwyżej dwa fragmenty, a powtórzony fragment jest pokazywany raz. Pod fragmentami jest jeszcze lista najwyżej pięciu dalszych dokumentów, już bez treści.
- O rodzaju dokumentu decyduje pierwsza pasująca reguła w tej kolejności: nazwa pliku wpisana w `current` bez gwiazdki, informacja w samym dokumencie (w pierwszych 25 liniach, poza kodem), wzorce `current`, `content` i `history`. Jeśli nie pasuje żadna, dokument jest uznawany za obowiązujący.
- Dokument jest uznawany za nieaktualny, gdy jego status zaczyna się od słowa outdated, superseded, deprecated, obsolete, archived, historical, rejected, withdrawn, retired lub replaced albo zawiera "superseded by" lub "replaced by". Inne słowa, także polskie, można dodać ustawieniem `history_text`.
- Dopasowanie jest słabe, gdy najlepszy wynik podzielony przez pierwiastek z łącznej rzadkości wszystkich słów z pytania jest niższy niż 0,45, a żaden fragment nie zawiera 80% pytania.
- Gdy Git odmówi podania listy plików, agent dostaje komunikat o błędzie zamiast fragmentów, bo nie da się wtedy ustalić, które pliki są ignorowane.

</details>

## Czy znajduje właściwy dokument?

Tutaj sprawdzana była sama wyszukiwarka, bez agenta. Dostała 76 pytań, na które w dokumentacji jest odpowiedź, i 15, na które jej nie ma. Pytania dotyczyły dokumentacji Backstage i Kubernetesa, w tym polskich stron Kubernetesa. Pytania napisał model językowy na podstawie wylosowanych sekcji i nie widział przy tym wyników wyszukiwania. Słowa kluczowe dopisał inny model, bez zaglądania do dokumentacji. Połowa pytań była odłożona, czyli nie służyła do dobierania ustawień. Ustawienia dobrano na drugiej połowie (to pytania rozwojowe) i na dodatkowych pytaniach, które nie są publiczne. Jak powstały pytania, opisuje [NOTICE.md](evals/NOTICE.md).

<!-- retrieval -->
|  | Pytania odłożone | Pytania rozwojowe |
| --- | ---: | ---: |
| Właściwy dokument w pierwszej piątce, pytanie ze słowami kluczowymi | 38 z 38 | 38 z 38 |
| To samo tylko z dwoma pierwszymi słowami kluczowymi | 33 z 38 | 34 z 38 |
| To samo bez słów kluczowych | 34 z 38 | 31 z 38 |
| Samo pytanie, bez dopasowania początków słów | 28 z 38 | 30 z 38 |
| Właściwa sekcja w pierwszej piątce, pytanie ze słowami kluczowymi | 29 z 33 | 30 z 33 |
<!-- /retrieval -->

Najwięcej dają słowa kluczowe i dlatego narzędzie każe agentowi zawsze je podawać. Oba projekty są znane, więc model, który dopisywał słowa kluczowe, znał ich słownictwo. W prywatnej dokumentacji trzeba się liczyć z niższym wynikiem.

![Właściwy dokument w pierwszej piątce według sposobu szukania](evals/charts/methods.pl.svg)

Sprawdzone zostały też wektory z małego modelu wielojęzycznego (E5-small) i nie pomogły. Nie mówi to nic o większych modelach ani o rerankerach.

**Ostrzeżenie o słabym dopasowaniu** ani razu nie pojawiło się niepotrzebnie, gdy pytanie miało słowa kluczowe. W dużej dokumentacji zwykle nie pojawia się jednak także wtedy, gdy odpowiedzi nie ma, więc jego brak niczego nie gwarantuje:

<!-- weak -->
| Pojawiło się `WEAK MATCH` | choć odpowiedź jest | gdy odpowiedzi nie ma |
| --- | ---: | ---: |
| Cała dokumentacja, pytanie ze słowami kluczowymi | 0 z 76 | 2 z 15 |
| Cała dokumentacja, samo pytanie | 8 z 76 | 4 z 15 |
| Projekty z dziesięcioma dokumentami, pytanie ze słowami kluczowymi | 0 z 76 | 8 z 15 |
| Projekty z dziesięcioma dokumentami, samo pytanie | 9 z 76 | 10 z 15 |
<!-- /weak -->

## Czas i pamięć

<!-- cost -->
| Dokumentacja | Dokumenty | Fragmenty | Pierwszy odczyt | Sprawdzenie zmian | Jedno pytanie | Pamięć |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kubernetes | 2 588 | 31 333 | 4,2 s | 76 ms | 4 ms | 403 MB |
| Backstage | 799 | 52 973 | 4,0 s | 33 ms | 6 ms | 417 MB |
| Kubernetes po polsku | 86 | 588 | 0,1 s | 64 ms | 1 ms | 106 MB |
<!-- /cost -->

Serwer trzyma wszystko w pamięci. Na dysku zapisuje tylko dziennik pytań, o ile ktoś go włączy. Po pierwszym odczycie czyta ponownie jedynie zmienione pliki. Wszystkie tabele, z opisem komputera i datą, są w pliku [evals/RESULTS.md](evals/RESULTS.md).

## Ustawienia

Plik zapisany przez `init` działa bez żadnych zmian. Zawiera te wzorce, które do czegoś w projekcie pasują:

```toml
root = "."
# exclude = ["drafts/**"]

[kinds]                       # wszystko jest "current", czyli obowiązuje, dopóki nie zdecydujesz inaczej
history = ["**/CHANGELOG.md", "**/archive/**"]
content = ["**/blog/**"]

[search]
language = "any"              # "en" albo "pl" podpowiada agentowi, w jakim języku pytać
```

Gdy w pliku jest błąd, program w miarę możliwości podaje numer linii i ustawienie, o które prawdopodobnie chodziło. Zmiany działają od następnej sesji agenta. W katalogu [examples](examples) są przykładowe konfiguracje dla jednego repozytorium, dla monorepo i dla kilku repozytoriów obok siebie.

<details>
<summary>Wszystkie ustawienia</summary>

| Ustawienie | Domyślnie | Do czego służy |
|---|---|---|
| `root` | `"."` | ścieżka przeszukiwanego katalogu względem tego pliku |
| `name` | nazwa katalogu | nazwa dokumentacji podawana agentowi |
| `exclude` | brak | wzorce plików do pominięcia; `**` oznacza dowolną liczbę katalogów, wielkość liter ma znaczenie |
| `kinds.current`, `kinds.history`, `kinds.content` | brak | wzorce plików każdego rodzaju |
| `kinds.history_text` | brak | wyrażenie regularne; dokument, który pasuje do niego w pierwszych 25 liniach, jest historią |
| `search.language` | `"any"` | `"en"`, `"pl"` albo `"any"`: język, w którym agent ma pytać |
| `search.passage_chars` | 1400 | długość fragmentu |
| `search.passages_per_file` | 2 | największa liczba fragmentów z jednego dokumentu w odpowiedzi |
| `search.history_weight`, `search.content_weight` | 0.7, 0.55 | jak bardzo dany rodzaj jest obniżany w wynikach; przy 1 wcale |
| `search.weak_below` | 0.45 | im wyższa wartość, tym częstsze ostrzeżenia |
| `log.file` | brak | plik SQLite, w którym mają być zapisywane pytania agentów |
| `log.keep_days` | 90 | po ilu dniach pytania są usuwane |

</details>

## Prywatność i bezpieczeństwo

- Serwer działa na Twoim komputerze i z niczym się nie łączy. Fragmenty dostaje agent, a od niego model, z którego agent korzysta, tak samo jak treść każdego pliku, który agent czyta.
- Pytania nie są zapisywane, dopóki nie podasz pliku w sekcji `[log]`. Dopisz wtedy jego katalog do `.gitignore`. Usunięcie pliku usuwa pytania.
- Plik `markdown-docs.toml` jest traktowany jako zaufany, podobnie jak Makefile: `root` może wskazywać dowolny katalog, a `history_text` jest wykonywane bez sprawdzania. Przeczytaj go, zanim uruchomisz serwer w nieznanym repozytorium. Programy ustawione w takim repozytorium do uruchamiania przez Gita nie są uruchamiane.
- Dla klientów, które potrzebują HTTP, polecenie `markdown-docs-mcp serve --http 8000` udostępnia serwer pod adresem `http://127.0.0.1:8000/mcp`. Nie ma tam logowania, więc używaj go tylko na własnym komputerze.

## Aktualizacja i usuwanie

Agent używa tej wersji, którą pobrał za pierwszym razem. Najnowszą pobierają dwa polecenia, pierwsze dla agenta, drugie dla polecenia zainstalowanego u Ciebie:

```sh
uvx --refresh --from git+https://github.com/MichalSalek/markdown-docs-mcp markdown-docs-mcp --version
uv tool upgrade markdown-docs-mcp
```

Żeby zostać przy konkretnej wersji, dopisz jej commit po adresie w konfiguracji agenta: `...markdown-docs-mcp@<commit>`. Plik `markdown-docs.toml` i wpis agenta warto dodać do repozytorium, bo wtedy dostanie je cały zespół. Żeby usunąć serwer, skasuj jedno i drugie, a jeśli był włączony dziennik pytań, także jego plik. Samo polecenie usuwa `uv tool uninstall markdown-docs-mcp`.

## Pomiar na własnej dokumentacji

Zapisz w pliku JSON pytania i ścieżki dokumentów, w których jest odpowiedź, a potem zadaj wszystkie naraz:

```json
[
  {
    "id": "backups",
    "question": "Jak długo trzymamy kopie zapasowe?",
    "keywords": "backup retencja dni",
    "answers": [{ "path": "docs/backups.md", "heading": "Retencja" }],
    "split": "development"
  }
]
```

```sh
markdown-docs-mcp eval questions.json
```

Pusta lista `answers` oznacza, że w dokumentacji nie ma odpowiedzi. Część pytań oznacz jako `"split": "held-out"` i sprawdź je dopiero po zakończeniu zmian w ustawieniach. Nowe pytania najlepiej brać z dziennika, w którym serwer zapisuje pytania agentów (ustawienie `log.file`).

## Podobne narzędzia

Sam pomysł nie jest nowy. Pozostałych narzędzi z tabeli tutaj nie testowano. Opisano je na podstawie informacji, które były na ich stronach 24 grudnia 2026 r.

| | Jak szuka | Modele | Indeks | Kiedy widzi nowy tekst | Jak oznacza nieaktualne dokumenty |
|---|---|---|---|---|---|
| **markdown-docs-mcp** | słowa i ich początki | brak | w pamięci | przy następnym pytaniu | rodzaj przy każdym fragmencie |
| [qmd](https://github.com/tobi/qmd) | słowa, wektory, reranker | lokalne, około 2 GB | SQLite | po `qmd update` i `qmd embed` | strona o tym nie wspomina |
| [gnosis-mcp](https://github.com/nicholasglazer/gnosis-mcp) | słowa, opcjonalnie wektory i reranker | opcjonalne | SQLite albo PostgreSQL | po `ingest` albo w trybie watch | strona o tym nie wspomina |
| [doctree-mcp](https://github.com/joesaby/doctree-mcp) | słowa, potem przechodzenie po drzewie nagłówków | brak | w pamięci | po wykryciu zmiany pliku albo przeładowaniu | wagi całych kolekcji |
| [grepnotes](https://github.com/LuthfiMirza/grepnotes) | słowa | brak | plik JSON | przy następnym pytaniu | strona o tym nie wspomina |

Gdy trzeba szukać według znaczenia, lepsze będzie narzędzie z wektorami. Ten serwer dodaje oznaczenie każdego dokumentu, ostrzeżenie o słabym dopasowaniu i opisany wyżej pomiar.

## Ograniczenia

- Agent może za bardzo zaufać fragmentom: pominąć drugi dokument, który uzupełnia odpowiedź, albo uznać, że w dokumentacji nic nie ma, choć tylko wyszukiwarka tego nie znalazła.
- Na pytanie bez słów kluczowych serwer znajduje mniej.
- W językach zapisywanych bez odstępów, takich jak chiński, japoński i tajski, cała fraza liczy się jako jedno słowo, więc wyszukiwanie działa słabo.
- Pliki większe niż 10 MB są pomijane, o czym informuje `doctor`.

## Praca nad kodem

```sh
uv sync
uv run pytest
uv run mypy && uv run ruff check . && uv run ruff format --check .
```

Moduły są wymienione w kolejności zależności i każdy korzysta tylko z wcześniejszych: [config](src/markdown_docs/config.py), [chunking](src/markdown_docs/chunking.py), [documents](src/markdown_docs/documents.py), [lexical](src/markdown_docs/lexical.py), [index](src/markdown_docs/index.py), [search](src/markdown_docs/search.py), [passages](src/markdown_docs/passages.py), [question_log](src/markdown_docs/question_log.py), [server](src/markdown_docs/server.py). Dokładna kolejność wyników dla piętnastu pytań i dokładna treść, którą dostaje agent, są zapisane w [tests/golden](tests/golden), więc każdą ich zmianę widać w diffie. Sposób powtórzenia pomiarów jest opisany na początku plików [measure.py](evals/measure.py) i [sessions.py](evals/sessions.py).

Kod napisali agenci kodujący według moich wymagań, a jego działanie sprawdzają testy i pomiary opisane wyżej.

Projekt jest udostępniony na licencji MIT, a pytania użyte w pomiarze mają [osobną licencję](evals/NOTICE.md).
