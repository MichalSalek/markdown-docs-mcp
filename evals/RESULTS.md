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

## Compared with vectors

The same search mixed with a ranking by meaning (intfloat/multilingual-e5-small). Share 1 uses the meaning alone.

Held-out questions:

| Search | Keywords | kubernetes | kubernetes-pl | Together | At least named | Right section | Mean reciprocal rank | Answerable, called weak | No answer, called weak |
|---|---|---|---|---|---|---|---|---|---|
| words and their beginnings | all | 15 of 15 | 8 of 8 | 23 of 23 | 23 | 15 of 18 | 0.90 | 0 | 0 of 4 |
| words and their beginnings | first two | 15 of 15 | 5 of 8 | 20 of 23 | 23 | 13 of 18 | 0.71 | 2 | 0 of 4 |
| words and their beginnings | none | 15 of 15 | 8 of 8 | 23 of 23 | 23 | 11 of 18 | 0.61 | 5 | 1 of 4 |
| vectors, share 0.3 | all | 15 of 15 | 8 of 8 | 23 of 23 | 23 | 14 of 18 | 0.86 | 0 | 0 of 4 |
| vectors, share 0.3 | first two | 15 of 15 | 7 of 8 | 22 of 23 | 23 | 14 of 18 | 0.73 | 2 | 0 of 4 |
| vectors, share 0.3 | none | 13 of 15 | 8 of 8 | 21 of 23 | 23 | 11 of 18 | 0.68 | 5 | 1 of 4 |
| vectors, share 0.5 | all | 15 of 15 | 7 of 8 | 22 of 23 | 23 | 14 of 18 | 0.85 | 0 | 1 of 4 |
| vectors, share 0.5 | first two | 15 of 15 | 6 of 8 | 21 of 23 | 23 | 14 of 18 | 0.77 | 2 | 0 of 4 |
| vectors, share 0.5 | none | 13 of 15 | 6 of 8 | 19 of 23 | 22 | 11 of 18 | 0.71 | 5 | 1 of 4 |
| vectors, share 1 | all | 13 of 15 | 6 of 8 | 19 of 23 | 20 | 13 of 18 | 0.73 | 2 | 0 of 4 |
| vectors, share 1 | first two | 13 of 15 | 6 of 8 | 19 of 23 | 20 | 13 of 18 | 0.73 | 4 | 0 of 4 |
| vectors, share 1 | none | 13 of 15 | 6 of 8 | 19 of 23 | 20 | 13 of 18 | 0.73 | 7 | 0 of 4 |

Development questions:

| Search | Keywords | kubernetes | kubernetes-pl | Together | At least named | Right section | Mean reciprocal rank | Answerable, called weak | No answer, called weak |
|---|---|---|---|---|---|---|---|---|---|
| words and their beginnings | all | 15 of 15 | 8 of 8 | 23 of 23 | 23 | 17 of 19 | 0.96 | 0 | 1 of 4 |
| words and their beginnings | first two | 13 of 15 | 8 of 8 | 21 of 23 | 22 | 13 of 19 | 0.76 | 1 | 1 of 4 |
| words and their beginnings | none | 14 of 15 | 6 of 8 | 20 of 23 | 21 | 12 of 19 | 0.67 | 2 | 1 of 4 |
| vectors, share 0.3 | all | 14 of 15 | 8 of 8 | 22 of 23 | 23 | 16 of 19 | 0.93 | 0 | 1 of 4 |
| vectors, share 0.3 | first two | 14 of 15 | 8 of 8 | 22 of 23 | 22 | 13 of 19 | 0.82 | 1 | 1 of 4 |
| vectors, share 0.3 | none | 13 of 15 | 7 of 8 | 20 of 23 | 22 | 11 of 19 | 0.76 | 2 | 1 of 4 |
| vectors, share 0.5 | all | 14 of 15 | 8 of 8 | 22 of 23 | 23 | 16 of 19 | 0.88 | 0 | 1 of 4 |
| vectors, share 0.5 | first two | 13 of 15 | 8 of 8 | 21 of 23 | 23 | 12 of 19 | 0.81 | 1 | 1 of 4 |
| vectors, share 0.5 | none | 12 of 15 | 7 of 8 | 19 of 23 | 23 | 12 of 19 | 0.73 | 2 | 1 of 4 |
| vectors, share 1 | all | 11 of 15 | 7 of 8 | 18 of 23 | 19 | 12 of 19 | 0.64 | 3 | 2 of 4 |
| vectors, share 1 | first two | 11 of 15 | 7 of 8 | 18 of 23 | 19 | 12 of 19 | 0.64 | 4 | 2 of 4 |
| vectors, share 1 | none | 11 of 15 | 7 of 8 | 18 of 23 | 19 | 12 of 19 | 0.64 | 4 | 2 of 4 |

## Time

| Documentation | Documents | Passages | First read | Check for changes | One question |
|---|---|---|---|---|---|
| kubernetes | 2588 | 31333 | 3.6 s | 69 ms | 3.5 ms |
| backstage | 799 | 52973 | 3.7 s | 29 ms | 4.7 ms |
| kubernetes-pl | 86 | 588 | 0.1 s | 53 ms | 1.0 ms |
