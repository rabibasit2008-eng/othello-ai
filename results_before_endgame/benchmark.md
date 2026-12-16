## Benchmark: cost per move (one search at a time)

90 fixed positions, searched by every agent in one process.

| Agent | Mean nodes | Median nodes | Max nodes | Mean time (s) | Median time (s) | Max time (s) | Max recursion depth |
|---|---|---|---|---|---|---|---|
| Shallow Minimax (d2, disc diff) | 51 | 47 | 163 | 0.0007 | 0.0007 | 0.002 | 2 |
| Minimax d2 | 51 | 47 | 163 | 0.0033 | 0.0028 | 0.017 | 2 |
| Minimax d3 | 500 | 425 | 1962 | 0.0333 | 0.0289 | 0.155 | 3 |
| Minimax d4 | 3484 | 2632 | 21246 | 0.2593 | 0.1823 | 1.846 | 4 |
| Alpha-Beta d2 | 27 | 25 | 71 | 0.0017 | 0.0014 | 0.007 | 2 |
| Alpha-Beta d4 | 414 | 324 | 2373 | 0.0263 | 0.0175 | 0.197 | 4 |
| Alpha-Beta d6 | 6011 | 4349 | 38701 | 0.4013 | 0.2272 | 3.038 | 6 |
| Alpha-Beta d4, no ordering | 524 | 362 | 3421 | 0.0340 | 0.0166 | 0.231 | 4 |
