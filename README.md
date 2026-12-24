# markdown-docs-mcp

**English** | [Polski](README.pl.md)

> Search over the Markdown documentation of a project, served to coding agents over MCP. One command to set up, no model, no database, no background work. Every passage says where it is and whether the document is still in force.

A coding agent that needs to know "why did we decide this" or "how long do we keep backups" usually greps, opens a dozen files and reads most of them. Along the way it can easily take a plan from last year for a rule that is still in force. This server answers such a question with a few passages. Each one comes with its path, its line numbers and the kind of the document: current, historical or written for the public. When the best passages probably do not answer the question, the answer starts with that warning and sends the agent back to the files.

## Set it up

You need git and [uv](https://docs.astral.sh/uv/getting-started/installation/). In the folder of your project:

```sh
uvx --from git+https://github.com/MichalSalek/markdown-docs-mcp markdown-docs-mcp init
```

It finds the Markdown files, writes `markdown-docs.toml` with comments and prints an entry for Claude Code, Codex and OpenCode. For Claude Code it is one more command:

```sh
claude mcp add --scope project docs -- uvx --from git+https://github.com/MichalSalek/markdown-docs-mcp markdown-docs-mcp serve
```

The agent starts the server at the beginning of a session, talks to it over standard input and output, and stops it at the end. There is no port, service or index file to look after. The entries for the other agents are in [examples/clients](examples/clients).

Two more commands show what the agent sees. The rest of this page writes `markdown-docs-mcp` for the whole `uvx --from ... markdown-docs-mcp`.

```sh
markdown-docs-mcp search when is the deposit released --keywords "deposit return days"
markdown-docs-mcp doctor      # what is searched and as what kind, what is skipped and why, patterns that match nothing
```

## What the agent gets

One tool, `search_docs`, with the question, keywords, an optional document kind and a limit. This is a real answer from the [invented documentation](tests/corpus) that the tests use:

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

The two documents disagree about the number of days. The label in the first line of each passage tells the agent which one to follow.

## How it decides

**Which files.** Everything that git tracks or would add, so the ignore rules you already have apply. Repositories inside the folder and submodules are included, links are not followed. When git refuses to list a repository, the answer is that message instead of passages, because the ignored files could not be told apart. A folder that is no repository is searched whole, without its hidden and generated folders.

**When it reads them.** When a question arrives. The server compares sizes and times of the files, reads the changed ones and answers from an immutable snapshot, so a sentence added a second ago is found and two questions at once never see half of a change. Without questions it does nothing.

**What kind a document is.** Your patterns decide, and a document that calls itself outdated comes first: `status: superseded` in the front matter, `> **Status:** deprecated`, or a "Status" heading in a decision record. Historical and public documents rank lower and stay available. If a header misleads the search, naming that one file under `current` puts it right.

**What matches.** BM25 over whole words and their first four letters. Forms of one word usually begin alike, so "deposit" finds "deposits", and in an inflected language the other cases, without a dictionary or a stemmer. The agent also passes keywords: its guess at the words of the answer, including another language. The agent already knows the synonyms, and that is most of what embeddings would add.

**When to give up.** The best score is compared with how much the question asks for. When it is low, the answer starts with `WEAK MATCH` and tells the agent to search the files. One threshold serves a project of ten documents and one of thousands, and a question with two keywords as well as one with twelve.

```mermaid
flowchart LR
    Q[question + keywords] --> R[read the changed files]
    R --> S[(snapshot)]
    S --> B[BM25 over words<br/>and beginnings]
    B --> K[weigh by kind,<br/>drop copies]
    K --> W{strong<br/>enough?}
    W -- yes --> A[passages + next documents]
    W -- no --> N[WEAK MATCH + passages]
```

## Settings

`init` writes a file that works unchanged:

```toml
root = "."
# exclude = ["drafts/**"]

[kinds]                       # everything is "current", which means in force, until you say otherwise
history = ["**/CHANGELOG.md", "**/archive/**"]
content = ["**/blog/**"]

[search]
language = "any"              # "en" or "pl" tells the agent which language to ask in
```

There are [examples](examples) for one repository, a monorepo and several repositories side by side. A mistake in the file is reported with its line and, when there is one, the setting you probably meant. A change applies from the next session of the agent. The questions of the agents are not kept unless you name a file under `[log]`; then they stay on your machine for as many days as you say. They are the best source of new test questions.

`markdown-docs-mcp serve --http 8000` listens on `127.0.0.1` for clients that prefer HTTP.

## Does it find the right document?

Measured on 76 questions with a known answer and 15 without one, about the documentation of [Kubernetes](https://github.com/kubernetes/website) in English and Polish and of [Backstage](https://github.com/backstage/backstage). A language model wrote the questions from randomly drawn sections without seeing any search results. Another one wrote the keywords, the way an agent does, without opening the documentation. Half of the questions were held out. Settings were chosen on the other half and on questions about two private projects.

| | Held-out questions | Development questions |
|---|---|---|
| Right document in the top five, question with keywords | 38 of 38 | 38 of 38 |
| Right document in the top five, question alone | 34 of 38 | 31 of 38 |
| Question alone, without matching the beginnings of words | 28 of 38 | 30 of 38 |
| Right section in the top five, question with keywords | 29 of 33 | 30 of 33 |
| Has an answer, marked `WEAK MATCH` (with keywords / question alone) | 0 / 6 of 38 | 0 / 2 of 38 |
| Has no answer, marked `WEAK MATCH`, question with keywords | 0 of 7 | 2 of 8 |

What the numbers say:

- **Keywords do most of the work.** With them even a search for whole words alone finds all 76 documents. Both projects are famous, so the model that wrote the keywords knew their vocabulary. In a private documentation expect less: on 238 questions about two private projects, mostly in Polish, an agent's question finds the right document for 227.
- **Beginnings of words** help the question alone, most of all in Polish: 14 of 16 documents instead of 10.
- **The weak match** never appeared on a question with keywords that has an answer, and it misses most questions that have none. In projects of ten documents it catches 8 of 15, in the three large ones 2 of 15. Other signals were tried while it was built, such as the share of the question found in the passage or the distance to the next results, and none separated the two groups better.
- **Vectors did not help.** On the two Kubernetes documentations, 46 questions, the search by words finds 46 documents with keywords and 43 without. Mixed with a ranking by meaning (E5-small, share 0.3) it finds 45 and 41, although without keywords the right document then stands a little higher. The ranking by meaning alone finds 37. It also needs about half an hour for the first reading on a CPU, against four seconds.

The full tables, with times, are in [evals/RESULTS.md](evals/RESULTS.md). To repeat them:

```sh
uv run python evals/fetch.py
uv run python evals/measure.py                              # under a minute
uv run --extra vectors python evals/measure.py --vectors    # the comparison with vectors as well, half an hour
```

The same measurement works for your own documentation. Write questions in the shape of [these](evals/backstage/questions.json) and run `markdown-docs-mcp eval questions.json`.

## Limits

- A complete answer may need a second document that the agent does not open, because the first passages look sufficient. In a private trial with an earlier version, on 24 questions about one documentation, agents with the search used 38% fewer tokens in the median session, but gave 20 complete answers against 22 when they worked on the files alone. For that documentation the search stayed switched off.
- No `WEAK MATCH` is no promise. When a covered subject lacks one detail, the answer usually looks as confident as any other.
- Languages written without spaces, such as Chinese, Japanese or Thai, are matched poorly: there a whole phrase counts as one word.
- Everything is kept in memory: about 100 MB for a project of ordinary size and 300 MB for the English Kubernetes documentation with its blog, 2,588 documents.

## Similar tools

The core is not new. [qmd](https://github.com/tobi/qmd) adds vectors and a reranker, [gnosis-mcp](https://github.com/nicholasglazer/gnosis-mcp) has SQLite or PostgreSQL behind it, [doctree-mcp](https://github.com/joesaby/doctree-mcp) navigates the tree of headings, [grepnotes](https://github.com/LuthfiMirza/grepnotes) has no dependencies at all. What this one puts together is the document kind on every passage, an explicit weak match, matching for inflected languages without a stemmer, and an evaluation with held-out questions that includes the results that went against it.

## Working on it

```sh
uv sync
uv run pytest                 # under ten seconds
uv run mypy && uv run ruff check .
```

The modules are ordered, and each one knows only those before it: [config](src/markdown_docs/config.py), [chunking](src/markdown_docs/chunking.py), [documents](src/markdown_docs/documents.py), [lexical](src/markdown_docs/lexical.py), [index](src/markdown_docs/index.py), [search](src/markdown_docs/search.py), [passages](src/markdown_docs/passages.py), [server](src/markdown_docs/server.py). The exact ranking of fifteen questions and the exact text of the tool are kept in [tests/golden](tests/golden), so a change of behaviour shows up in the diff.

The code was written by coding agents to my requirements, and the tests and measurements above check how it works.

MIT license.
