## Benchmark: cost per move (one search at a time)

92 fixed positions (every 2nd move of Alpha-Beta depth 4 in 6 games against the baseline), searched by every agent in one process. Memory = peak Python memory allocated during one search.

| Agent | Mean nodes | Max nodes | Mean time (s) | Max time (s) | Max depth | Mean peak memory (KB) | Max peak memory (KB) |
|---|---|---|---|---|---|---|---|
| Shallow Minimax d2 (baseline) | 47 | 163 | 0.0007 | 0.002 | 2 | 2.0 | 2.6 |
| Minimax d2 | 47 | 163 | 0.0037 | 0.014 | 2 | 2.5 | 3.2 |
| Minimax d3 | 445 | 1962 | 0.0317 | 0.154 | 3 | 3.5 | 4.6 |
| Minimax d4 | 3064 | 21246 | 0.2045 | 1.666 | 4 | 4.6 | 6.7 |
| Alpha-Beta d2 | 25 | 71 | 0.0020 | 0.009 | 2 | 2.5 | 3.1 |
| Alpha-Beta d4 | 382 | 2291 | 0.0216 | 0.160 | 4 | 4.4 | 6.4 |
| Alpha-Beta d6 | 5777 | 41869 | 0.3376 | 2.776 | 6 | 7.9 | 11.4 |
| Alpha-Beta d4, no ordering | 439 | 2361 | 0.1364 | 1.007 | 4 | 4.5 | 6.5 |
| Final agent: Alpha-Beta d4 + endgame search | 468 | 2789 | 0.1021 | 0.725 | 15 | 4.8 | 10.8 |

_Finished 2026-12-20T18:03:28, 648.7s, 8 worker processes._
