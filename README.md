# markdown-docs-mcp

**English** | [Polski](README.pl.md)

> Lets a coding agent ask the Markdown documentation of your project a question and get a few passages back, each with its place and with a label: in force, history or public content. Runs on your computer, with no model, no database and no index to maintain.

![What the agent reads to answer one question](evals/charts/one-question.en.svg)

## What it is for

A coding agent looks things up all the time: why something was decided, how long backups are kept, which rule applies. It searches for words, opens files and reads around the matches. Every file it opens costs tokens and time, and most of the text has nothing to do with the question.

This server gives the agent a direct way to the documentation. It asks one question and gets the few passages that match, so it spends fewer tokens and answers sooner. It also sees which document is in force, because a plan from last year looks exactly like a rule that still applies.

| The agent wants to know | With the files alone | With this server |
|---|---|---|
| what the rule is | searches for a word, opens the files that contain it | asks one question, gets the passages that answer it |
| whether that still applies | has to notice it from the text | reads the label `current`, `history` or `content` |
| where exactly it is written | remembers which file it had open | gets the path and the lines with every passage |
| whether the documentation says anything at all | reads on until it gives up | is warned by `WEAK MATCH` when even the best passage fits badly |

![Two documents disagree; the label says which one is in force](evals/charts/kinds.en.svg)

## Set it up

You need git and [uv](https://docs.astral.sh/uv/getting-started/installation/), which brings the right Python by itself. In the folder of your project:

```sh
uvx --from git+https://github.com/MichalSalek/markdown-docs-mcp markdown-docs-mcp init
```

This finds the Markdown files, writes `markdown-docs.toml` with comments and prints the entry for Claude Code, Codex and OpenCode. For Claude Code it is one more command:

```sh
claude mcp add --scope project docs -- uvx --from git+https://github.com/MichalSalek/markdown-docs-mcp markdown-docs-mcp serve
```

From the next session on, the agent starts the server itself and stops it at the end. The entries for the other agents are in [examples/clients](examples/clients).

To see what the agent sees, install the command for yourself as well:

```sh
uv tool install git+https://github.com/MichalSalek/markdown-docs-mcp
markdown-docs-mcp search "how do I run the tests" --keywords "test command setup"
markdown-docs-mcp doctor      # what is searched and as what kind, what is skipped and why
```

## Before and after

An agent answered 37 questions with the tools it always has for searching and reading files, and then again with this server as well. The questions are about the documentation of [Kubernetes](https://github.com/kubernetes/website) and [Backstage](https://github.com/backstage/backstage); 30 have an answer there and 7 do not. Every question was asked three times by two models, each time in a new session, which makes 444 sessions. Another model graded the answers without knowing which agent had the search.

![The same agent with the files alone and with the search](evals/charts/before-and-after.en.svg)

<!-- sessions -->
|  | Sonnet 5.6, files alone | Sonnet 5.6, with the search | Haiku 5.5, files alone | Haiku 5.5, with the search |
| --- | ---: | ---: | ---: | ---: |
| Text the agent read, characters per question | 11,288 | 7,248 | 13,570 | 8,736 |
| Tokens processed per question | 31,331 | 22,855 | 37,096 | 23,140 |
| Tool calls per question | 2.6 | 1.5 | 3.3 | 2.0 |
| Price of 100 questions, estimated by Claude Code | $2.66 | $1.86 | $0.19 | $0.12 |
| Time to the answer, median in seconds | 4.8 | 4.1 | 5.3 | 3.7 |
| Complete answers | 81 of 90 | 82 of 90 | 75 of 90 | 73 of 90 |
| Incomplete answers | 7 of 90 | 4 of 90 | 13 of 90 | 13 of 90 |
| Wrong answers | 2 of 90 | 4 of 90 | 2 of 90 | 4 of 90 |
| Says that the documentation has no answer | 21 of 21 | 21 of 21 | 21 of 21 | 21 of 21 |
<!-- /sessions -->

- **Fewer tokens and a quicker answer.** With the search the agent processed a third fewer tokens, read about a third less text and made 40% fewer tool calls. The cost fell by 30%, and the answer came sooner with both models.
- **The answers stay as good as they were.** The documentation is the same, only the way to it is shorter: 156 complete answers of 180 without the search, 155 with it. Wrong answers were rare, 4 without the search and 8 with it, and those 8 come from three questions. In one of them the agent read passages that did not contain the answer and concluded that the documentation has none.
- **The first question of a session may have to wait** until the server has read the files. For the 2,588 documents of Kubernetes that takes about four seconds, for a project of ordinary size well below one. The measured times leave this out: the server was already running.

## What the agent gets

One tool, `search_docs`, with the question, keywords, an optional document kind and a limit. This is an answer from the [invented documentation](tests/corpus) that the tests use, shortened after the second passage:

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

## How it works

![The way of a question through the server](evals/charts/pipeline.en.svg)

- **Files.** Everything ending in `.md`, `.mdx` or `.markdown` that git tracks or would add, so the ignore rules you already have apply. Repositories inside the folder and submodules are included, links are not followed. A folder that is no repository is searched whole, without its hidden and generated folders.
- **Always current.** Before every answer the server compares sizes and times of the files and reads the changed ones. A sentence added a second ago is found, and two questions at once never see half of a change.
- **Kinds.** Your patterns say what is history and what is public content. A document that calls itself outdated is history wherever it is: `status: superseded` in the front matter, `> **Status:** deprecated`, or a "Status" heading in a decision record.
- **Matching.** BM25 over whole words and their first four letters. Forms of one word usually begin alike, so "deposit" finds "deposits", and in an inflected language the other cases, without a dictionary or a stemmer. The agent adds keywords: its guess at the words of the answer, synonyms and other languages included.
- **Weak match.** The best score is compared with how much the question asks for. When it is low, the answer starts with `WEAK MATCH` and the advice to search the files. One threshold serves ten documents and several thousand.

<details>
<summary>The exact rules</summary>

- A document is split at its headings into passages of up to 1,400 characters. Code blocks and tables stay readable when they are cut: the fence and the table header are repeated. The file name, or the folder of a `README`, and the trail of headings are searched together with the text.
- Case and accents do not matter. BM25 uses k1 = 1.5 and b = 0.75; the score of the question and the score of the keywords are added.
- The score is multiplied by 0.7 for history and by 0.55 for content. A question about one kind ignores these weights.
- One document gives at most two passages, and a copied passage is shown once. Up to five more documents are named without their text.
- The kind is decided in this order: a file named in `current` without a wildcard; what the document says about itself in its first 25 lines, outside code; the patterns of `current`, `content` and `history`, first match wins; otherwise current.
- A document calls itself outdated when its status begins with outdated, superseded, deprecated, obsolete, archived, historical, rejected, withdrawn, retired or replaced, or contains "superseded by" or "replaced by". Other words, in any language, can be added with `history_text`.
- A match is weak when the best score, divided by the square root of the rarity of all words asked for, is below 0.45, and no passage contains 80% of the question.
- When git refuses to list a repository, the agent gets that error and no passages, because the ignored files could not be told apart.

</details>

## Does it find the right document?

This is about the search on its own, without an agent: 76 questions with a known answer and 15 without one, about the same two documentations and the Polish pages of Kubernetes. A language model wrote the questions from randomly drawn sections without seeing any search results, another one the keywords without opening the documentation. Half of the questions were held out; settings were chosen on the other half and on further questions that are not public. How the questions were written is described in [NOTICE.md](evals/NOTICE.md).

<!-- retrieval -->
|  | Held-out questions | Development questions |
| --- | ---: | ---: |
| Right document in the top five, question with keywords | 38 of 38 | 38 of 38 |
| The same with the first two keywords only | 33 of 38 | 34 of 38 |
| The same with the question alone | 34 of 38 | 31 of 38 |
| Question alone, whole words only | 28 of 38 | 30 of 38 |
| Right section in the top five, question with keywords | 29 of 33 | 30 of 33 |
<!-- /retrieval -->

Keywords do most of the work, which is why the tool insists on them. Both projects are famous, so the model that wrote the keywords knew their vocabulary. In a private documentation expect less.

![Right document in the top five, by the way of searching](evals/charts/methods.en.svg)

Vectors were tried as well, with a small multilingual model (E5-small), and did not help. That says nothing about larger models or about rerankers.

**The weak match** never appeared on a question with keywords that has an answer. In a large documentation it usually does not appear without an answer either, so its absence is no promise:

<!-- weak -->
| `WEAK MATCH` appeared | although there is an answer | and there is no answer |
| --- | ---: | ---: |
| Whole documentation, question with keywords | 0 of 76 | 2 of 15 |
| Whole documentation, question alone | 8 of 76 | 4 of 15 |
| Projects of ten documents, question with keywords | 0 of 76 | 8 of 15 |
| Projects of ten documents, question alone | 9 of 76 | 10 of 15 |
<!-- /weak -->

## Time and memory

<!-- cost -->
| Documentation | Documents | Passages | First reading | Looking for changes | One question | Memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kubernetes | 2,588 | 31,333 | 4.2 s | 76 ms | 4 ms | 403 MB |
| Backstage | 799 | 52,973 | 4.0 s | 33 ms | 6 ms | 417 MB |
| Kubernetes in Polish | 86 | 588 | 0.1 s | 64 ms | 1 ms | 106 MB |
<!-- /cost -->

Everything is kept in memory; only the log of questions, if you want one, is written to the disk. After the first reading only changed files are read again. All tables, with the machine and the date, are in [evals/RESULTS.md](evals/RESULTS.md).

## Settings

`init` writes a file that works unchanged, with the patterns that match something in your project:

```toml
root = "."
# exclude = ["drafts/**"]

[kinds]                       # everything is "current", which means in force, until you say otherwise
history = ["**/CHANGELOG.md", "**/archive/**"]
content = ["**/blog/**"]

[search]
language = "any"              # "en" or "pl" tells the agent which language to ask in
```

A mistake is reported with its line, where it can be found, and the setting you probably meant. A change applies from the next session of the agent. There are [examples](examples) for one repository, a monorepo and several repositories side by side.

<details>
<summary>All settings</summary>

| Setting | Default | What it does |
|---|---|---|
| `root` | `"."` | the folder to search, relative to this file |
| `name` | name of the folder | what the agent is told it searches |
| `exclude` | none | patterns of files to leave out; `**` stands for any number of folders, case matters |
| `kinds.current`, `kinds.history`, `kinds.content` | none | patterns of each kind |
| `kinds.history_text` | none | a regular expression; a document with it in its first 25 lines is history |
| `search.language` | `"any"` | `"en"`, `"pl"` or `"any"`: the language the agent is told to ask in |
| `search.passage_chars` | 1400 | length of a passage |
| `search.passages_per_file` | 2 | most passages of one document in an answer |
| `search.history_weight`, `search.content_weight` | 0.7, 0.55 | how much a kind is held back; 1 means not at all |
| `search.weak_below` | 0.45 | higher means more warnings |
| `log.file` | none | keep the questions of the agents in this SQLite file |
| `log.keep_days` | 90 | and forget them after so many days |

</details>

## Privacy and safety

- The server runs on your computer and opens no connection. The passages go to your agent, and from there to the model it uses, like every file the agent reads.
- Questions are not kept unless you name a file under `[log]`. Add its folder to `.gitignore`. Deleting the file deletes the questions.
- `markdown-docs.toml` is trusted, like a Makefile: `root` may point anywhere and `history_text` is run as it is. Read the file before you start the server in a repository you do not know. Programs that such a repository sets up for git are not started.
- `markdown-docs-mcp serve --http 8000` answers at `http://127.0.0.1:8000/mcp` for clients that need HTTP. It has no login, so use it only on a computer of your own.

## Updating and removing

The agent keeps the version it started with first. This fetches the newest one, for the agent and for the installed command:

```sh
uvx --refresh --from git+https://github.com/MichalSalek/markdown-docs-mcp markdown-docs-mcp --version
uv tool upgrade markdown-docs-mcp
```

To stay on one version, write its commit after the address in the entry of your agent, `...markdown-docs-mcp@<commit>`. Commit `markdown-docs.toml` and the entry of the agent, so that everybody in the team gets them. To remove the server, delete both, and the log of questions if you had one. `uv tool uninstall markdown-docs-mcp` removes the command.

## Measure your own documentation

Write questions with the documents that answer them, and ask them all at once:

```json
[
  {
    "id": "backups",
    "question": "How long do we keep backups?",
    "keywords": "retention days copies",
    "answers": [{ "path": "docs/backups.md", "heading": "Retention" }],
    "split": "development"
  }
]
```

```sh
markdown-docs-mcp eval questions.json
```

An empty list of `answers` means that the documentation does not say. Put a part of the questions into `"split": "held-out"` and look at them only when you have finished changing settings. The log of real questions is the best source of new ones.

## Similar tools

The core is not new. The other tools were not measured here; the table follows their own pages on 2026-12-24.

| | Finds by | Models | Index | New text is found | Says what is outdated |
|---|---|---|---|---|---|
| **markdown-docs-mcp** | words and their beginnings | none | in memory | with the next question | kind on every passage |
| [qmd](https://github.com/tobi/qmd) | words, vectors, reranker | local, about 2 GB | SQLite | after `qmd update` and `qmd embed` | not mentioned on its page |
| [gnosis-mcp](https://github.com/nicholasglazer/gnosis-mcp) | words, optional vectors and reranker | optional | SQLite or PostgreSQL | after `ingest`, or in watch mode | not mentioned on its page |
| [doctree-mcp](https://github.com/joesaby/doctree-mcp) | words, then walking the tree of headings | none | in memory | by a file watcher or a reload | weights per collection |
| [grepnotes](https://github.com/LuthfiMirza/grepnotes) | words | none | JSON file | with the next question | not mentioned on its page |

To find things by meaning, a tool with vectors is the better choice. What this one adds is the label on every document, the warning about a weak match and the measurement above.

## Limits

- The agent may trust the passages too much: miss a second document that completes the answer, or conclude that the documentation says nothing when only the search found nothing.
- A question without keywords finds less.
- Languages written without spaces, such as Chinese, Japanese or Thai, are matched poorly: there a whole phrase counts as one word.
- Files over 10 MB are skipped, and `doctor` says so.

## Working on it

```sh
uv sync
uv run pytest
uv run mypy && uv run ruff check . && uv run ruff format --check .
```

The modules are ordered, and each one knows only those before it: [config](src/markdown_docs/config.py), [chunking](src/markdown_docs/chunking.py), [documents](src/markdown_docs/documents.py), [lexical](src/markdown_docs/lexical.py), [index](src/markdown_docs/index.py), [search](src/markdown_docs/search.py), [passages](src/markdown_docs/passages.py), [question_log](src/markdown_docs/question_log.py), [server](src/markdown_docs/server.py). The exact ranking of fifteen questions and the exact text of the tool are kept in [tests/golden](tests/golden), so a change of behaviour shows up in the diff. How to repeat the measurements is written at the top of [measure.py](evals/measure.py) and [sessions.py](evals/sessions.py).

The code was written by coding agents to my requirements, and the tests and measurements above check how it works.

MIT license. The questions of the measurement have [their own](evals/NOTICE.md).
