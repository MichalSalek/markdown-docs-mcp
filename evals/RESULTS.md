# Results

Written by `evals/report.py` from the JSON files beside it.

## Agents with and without the search

Measured by `sessions.py`: version 0.2.0, date 2026-12-24, python 3.14.10, system Linux, processors 16, grader opus.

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

## The search on its own

Measured by `measure.py`: version 0.2.0, date 2026-12-24, python 3.14.10, system Linux, processors 16.

The columns with a documentation count the questions with the right document among the five passages.

### Held-out questions

| Search | Keywords | Kubernetes | Backstage | Kubernetes in Polish | At least named | Right section | Mean reciprocal rank | Answerable, called weak | No answer, called weak |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| words and their beginnings | all | 15 of 15 | 15 of 15 | 8 of 8 | 38 of 38 | 29 of 33 | 0.91 | 0 of 38 | 0 of 7 |
| words and their beginnings | first two | 15 of 15 | 13 of 15 | 5 of 8 | 38 of 38 | 24 of 33 | 0.72 | 2 of 38 | 0 of 7 |
| words and their beginnings | none | 15 of 15 | 11 of 15 | 8 of 8 | 35 of 38 | 20 of 33 | 0.62 | 6 of 38 | 2 of 7 |
| projects of 10 documents | all | 15 of 15 | 15 of 15 | 8 of 8 | 38 of 38 | 29 of 33 | 1.00 | 0 of 38 | 4 of 7 |
| projects of 10 documents | first two | 15 of 15 | 15 of 15 | 8 of 8 | 38 of 38 | 25 of 33 | 1.00 | 2 of 38 | 4 of 7 |
| projects of 10 documents | none | 15 of 15 | 15 of 15 | 8 of 8 | 38 of 38 | 25 of 33 | 0.96 | 7 of 38 | 5 of 7 |
| whole words only | all | 15 of 15 | 15 of 15 | 8 of 8 | 38 of 38 | 28 of 33 | 0.92 | 3 of 38 | 0 of 7 |
| whole words only | first two | 15 of 15 | 13 of 15 | 6 of 8 | 36 of 38 | 24 of 33 | 0.74 | 6 of 38 | 0 of 7 |
| whole words only | none | 13 of 15 | 11 of 15 | 4 of 8 | 31 of 38 | 17 of 33 | 0.64 | 11 of 38 | 3 of 7 |

### Development questions

| Search | Keywords | Kubernetes | Backstage | Kubernetes in Polish | At least named | Right section | Mean reciprocal rank | Answerable, called weak | No answer, called weak |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| words and their beginnings | all | 15 of 15 | 15 of 15 | 8 of 8 | 38 of 38 | 30 of 33 | 0.93 | 0 of 38 | 2 of 8 |
| words and their beginnings | first two | 13 of 15 | 13 of 15 | 8 of 8 | 36 of 38 | 24 of 33 | 0.74 | 1 of 38 | 2 of 8 |
| words and their beginnings | none | 14 of 15 | 11 of 15 | 6 of 8 | 34 of 38 | 22 of 33 | 0.63 | 2 of 38 | 2 of 8 |
| projects of 10 documents | all | 15 of 15 | 15 of 15 | 8 of 8 | 38 of 38 | 30 of 33 | 1.00 | 0 of 38 | 4 of 8 |
| projects of 10 documents | first two | 15 of 15 | 15 of 15 | 8 of 8 | 38 of 38 | 26 of 33 | 1.00 | 0 of 38 | 5 of 8 |
| projects of 10 documents | none | 15 of 15 | 15 of 15 | 8 of 8 | 38 of 38 | 26 of 33 | 1.00 | 2 of 38 | 5 of 8 |
| whole words only | all | 15 of 15 | 15 of 15 | 8 of 8 | 38 of 38 | 28 of 33 | 0.92 | 2 of 38 | 1 of 8 |
| whole words only | first two | 13 of 15 | 13 of 15 | 7 of 8 | 33 of 38 | 21 of 33 | 0.76 | 2 of 38 | 2 of 8 |
| whole words only | none | 13 of 15 | 11 of 15 | 6 of 8 | 30 of 38 | 19 of 33 | 0.63 | 10 of 38 | 3 of 8 |

## Mixed with a ranking by meaning

Measured by `measure.py --vectors`: version 0.2.0, date 2026-12-24, python 3.14.10, system Linux, processors 16, model intfloat/multilingual-e5-small.

Share 1 uses the meaning alone.

### Held-out questions

| Search | Keywords | Kubernetes | Kubernetes in Polish | At least named | Right section | Mean reciprocal rank | Answerable, called weak | No answer, called weak |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| vectors, share 0.3 | all | 15 of 15 | 8 of 8 | 23 of 23 | 14 of 18 | 0.86 | 0 of 23 | 0 of 4 |
| vectors, share 0.3 | first two | 15 of 15 | 7 of 8 | 23 of 23 | 14 of 18 | 0.73 | 2 of 23 | 0 of 4 |
| vectors, share 0.3 | none | 13 of 15 | 8 of 8 | 23 of 23 | 11 of 18 | 0.68 | 5 of 23 | 1 of 4 |
| vectors, share 0.5 | all | 15 of 15 | 7 of 8 | 23 of 23 | 14 of 18 | 0.85 | 0 of 23 | 1 of 4 |
| vectors, share 0.5 | first two | 15 of 15 | 6 of 8 | 23 of 23 | 14 of 18 | 0.77 | 2 of 23 | 0 of 4 |
| vectors, share 0.5 | none | 13 of 15 | 6 of 8 | 22 of 23 | 11 of 18 | 0.71 | 5 of 23 | 1 of 4 |
| vectors, share 1 | all | 13 of 15 | 6 of 8 | 20 of 23 | 13 of 18 | 0.73 | 2 of 23 | 0 of 4 |
| vectors, share 1 | first two | 13 of 15 | 6 of 8 | 20 of 23 | 13 of 18 | 0.73 | 4 of 23 | 0 of 4 |
| vectors, share 1 | none | 13 of 15 | 6 of 8 | 20 of 23 | 13 of 18 | 0.73 | 7 of 23 | 0 of 4 |

### Development questions

| Search | Keywords | Kubernetes | Kubernetes in Polish | At least named | Right section | Mean reciprocal rank | Answerable, called weak | No answer, called weak |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| vectors, share 0.3 | all | 14 of 15 | 8 of 8 | 23 of 23 | 16 of 19 | 0.93 | 0 of 23 | 1 of 4 |
| vectors, share 0.3 | first two | 14 of 15 | 8 of 8 | 22 of 23 | 13 of 19 | 0.82 | 1 of 23 | 1 of 4 |
| vectors, share 0.3 | none | 13 of 15 | 7 of 8 | 22 of 23 | 11 of 19 | 0.76 | 2 of 23 | 1 of 4 |
| vectors, share 0.5 | all | 14 of 15 | 8 of 8 | 23 of 23 | 16 of 19 | 0.88 | 0 of 23 | 1 of 4 |
| vectors, share 0.5 | first two | 13 of 15 | 8 of 8 | 23 of 23 | 12 of 19 | 0.81 | 1 of 23 | 1 of 4 |
| vectors, share 0.5 | none | 12 of 15 | 7 of 8 | 23 of 23 | 12 of 19 | 0.73 | 2 of 23 | 1 of 4 |
| vectors, share 1 | all | 11 of 15 | 7 of 8 | 19 of 23 | 12 of 19 | 0.64 | 3 of 23 | 2 of 4 |
| vectors, share 1 | first two | 11 of 15 | 7 of 8 | 19 of 23 | 12 of 19 | 0.64 | 4 of 23 | 2 of 4 |
| vectors, share 1 | none | 11 of 15 | 7 of 8 | 19 of 23 | 12 of 19 | 0.64 | 4 of 23 | 2 of 4 |

## Time and memory

| Documentation | Documents | Passages | First reading | Looking for changes | One question | Memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kubernetes | 2,588 | 31,333 | 4.2 s | 76 ms | 4 ms | 403 MB |
| Backstage | 799 | 52,973 | 4.0 s | 33 ms | 6 ms | 417 MB |
| Kubernetes in Polish | 86 | 588 | 0.1 s | 64 ms | 1 ms | 106 MB |
