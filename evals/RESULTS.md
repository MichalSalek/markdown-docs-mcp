# Results

Written by `evals/measure.py`: version 0.1.0, date 2026-12-24, python 3.14.10, system Linux, processors 16.

Together and the columns before it count the questions with the right document among the five passages.

## Held-out questions

| Search | Keywords | kubernetes | backstage | kubernetes-pl | Together | At least named | Right section | Mean reciprocal rank | Answerable, called weak | No answer, called weak |
|---|---|---|---|---|---|---|---|---|---|---|
| words and their beginnings | all | 15 of 15 | 15 of 15 | 8 of 8 | 38 of 38 | 38 | 29 of 33 | 0.91 | 0 | 0 of 7 |
| words and their beginnings | first two | 15 of 15 | 13 of 15 | 5 of 8 | 33 of 38 | 38 | 24 of 33 | 0.72 | 2 | 0 of 7 |
| words and their beginnings | none | 15 of 15 | 11 of 15 | 8 of 8 | 34 of 38 | 35 | 20 of 33 | 0.62 | 6 | 2 of 7 |
| projects of 10 documents | all | 15 of 15 | 15 of 15 | 8 of 8 | 38 of 38 | 38 | 29 of 33 | 1.00 | 0 | 4 of 7 |
| projects of 10 documents | first two | 15 of 15 | 15 of 15 | 8 of 8 | 38 of 38 | 38 | 25 of 33 | 1.00 | 2 | 4 of 7 |
| projects of 10 documents | none | 15 of 15 | 15 of 15 | 8 of 8 | 38 of 38 | 38 | 25 of 33 | 0.96 | 7 | 5 of 7 |
| whole words only | all | 15 of 15 | 15 of 15 | 8 of 8 | 38 of 38 | 38 | 28 of 33 | 0.92 | 3 | 0 of 7 |
| whole words only | first two | 15 of 15 | 13 of 15 | 6 of 8 | 34 of 38 | 36 | 24 of 33 | 0.74 | 6 | 0 of 7 |
| whole words only | none | 13 of 15 | 11 of 15 | 4 of 8 | 28 of 38 | 31 | 17 of 33 | 0.64 | 11 | 3 of 7 |

## Development questions

| Search | Keywords | kubernetes | backstage | kubernetes-pl | Together | At least named | Right section | Mean reciprocal rank | Answerable, called weak | No answer, called weak |
|---|---|---|---|---|---|---|---|---|---|---|
| words and their beginnings | all | 15 of 15 | 15 of 15 | 8 of 8 | 38 of 38 | 38 | 30 of 33 | 0.93 | 0 | 2 of 8 |
| words and their beginnings | first two | 13 of 15 | 13 of 15 | 8 of 8 | 34 of 38 | 36 | 24 of 33 | 0.74 | 1 | 2 of 8 |
| words and their beginnings | none | 14 of 15 | 11 of 15 | 6 of 8 | 31 of 38 | 34 | 22 of 33 | 0.63 | 2 | 2 of 8 |
| projects of 10 documents | all | 15 of 15 | 15 of 15 | 8 of 8 | 38 of 38 | 38 | 30 of 33 | 1.00 | 0 | 4 of 8 |
| projects of 10 documents | first two | 15 of 15 | 15 of 15 | 8 of 8 | 38 of 38 | 38 | 26 of 33 | 1.00 | 0 | 5 of 8 |
| projects of 10 documents | none | 15 of 15 | 15 of 15 | 8 of 8 | 38 of 38 | 38 | 26 of 33 | 1.00 | 2 | 5 of 8 |
| whole words only | all | 15 of 15 | 15 of 15 | 8 of 8 | 38 of 38 | 38 | 28 of 33 | 0.92 | 2 | 1 of 8 |
| whole words only | first two | 13 of 15 | 13 of 15 | 7 of 8 | 33 of 38 | 33 | 21 of 33 | 0.76 | 2 | 2 of 8 |
| whole words only | none | 13 of 15 | 11 of 15 | 6 of 8 | 30 of 38 | 30 | 19 of 33 | 0.63 | 10 | 3 of 8 |

## Time

| Documentation | Documents | Passages | First read | Check for changes | One question |
|---|---|---|---|---|---|
| kubernetes | 2588 | 31333 | 5.8 s | 118 ms | 4.9 ms |
| backstage | 799 | 52973 | 5.4 s | 43 ms | 6.5 ms |
| kubernetes-pl | 86 | 588 | 0.1 s | 69 ms | 1.3 ms |
