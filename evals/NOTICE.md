# Where the questions come from

The files `questions.json` in the folders below were written for this repository from the documentation of two projects.
Each question, its expected answer and the name of its section are adapted from the pages named beside it. The pages
themselves are not part of this repository; `fetch.py` downloads them at the commits given there.

| Folder | Adapted from | Licence of the source |
|---|---|---|
| `kubernetes`, `kubernetes-pl` | [Kubernetes documentation](https://github.com/kubernetes/website), The Kubernetes Authors, commit `d30121430c30` | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| `backstage` | [Backstage documentation](https://github.com/backstage/backstage), The Backstage Authors, commit `c0844327254f` | [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0) |

## How they were written

On 2026-12-24, in four steps that were kept apart:

1. A script drew sections at random: one section of at least 500 characters from each of 45 English Kubernetes pages, 45
   Backstage pages and 24 Polish Kubernetes pages. Generated reference pages and release notes were left out.
2. Claude Sonnet read the drawn sections in their order and wrote questions the way a person asks who has not read the page. It
   listed every page that answers a question, and it wrote questions that the documentation does not answer. It saw no result of
   any search. Five questions about Backstage come from decision records it chose itself.
3. Another session of Claude Sonnet got the questions alone and wrote the keywords, without opening the documentation.
4. Half of the questions of each kind was marked as held out at random, before the first measurement.

## Licences

The questions about Kubernetes are available under CC BY 4.0 as well, those about Backstage under Apache-2.0. The MIT licence
of this repository covers everything else. Neither project has endorsed this measurement.
