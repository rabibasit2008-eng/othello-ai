## Benchmark: cost per move (one search at a time)

92 fixed positions, searched by every agent in one process.

| Agent | Mean nodes | Median nodes | Max nodes | Mean time (s) | Median time (s) | Max time (s) | Max recursion depth |
|---|---|---|---|---|---|---|---|
| Shallow Minimax (d2, disc diff) | 50 | 46 | 163 | 0.0007 | 0.0007 | 0.002 | 2 |
| Minimax d2 | 50 | 46 | 163 | 0.0038 | 0.0030 | 0.014 | 2 |
| Minimax d3 | 488 | 416 | 1962 | 0.0328 | 0.0290 | 0.157 | 3 |
| Minimax d4 | 3404 | 2503 | 21246 | 0.2285 | 0.1672 | 1.687 | 4 |
| Alpha-Beta d2 | 26 | 25 | 71 | 0.0021 | 0.0016 | 0.009 | 2 |
| Alpha-Beta d4 | 406 | 322 | 2373 | 0.0238 | 0.0154 | 0.165 | 4 |
| Alpha-Beta d6 | 5880 | 4079 | 38701 | 0.3313 | 0.1775 | 2.621 | 6 |
| Alpha-Beta d4, no ordering | 514 | 348 | 3421 | 0.0318 | 0.0153 | 0.226 | 4 |
| Final agent: Alpha-Beta d4 + endgame search | 823 | 340 | 30720 | 0.0356 | 0.0211 | 0.460 | 14 |
