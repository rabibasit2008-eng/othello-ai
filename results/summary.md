# Othello AI: results

Win rate counts a draw as half a win. Numbers are from agent A's point of view. Times inside a matchup table are measured while games run in parallel; the benchmark gives clean times.

## Weight tuning

Alpha-Beta depth 4 vs the same agent with the starting weights, 100 games per candidate, opening seeds 1000+. A change is kept at a 55% win rate or more.

| Step | Feature | Factor | Weights | W-L-D | Win rate | Avg disc diff |
|---|---|---|---|---|---|---|
| single | mobility | x0.5 | mobility=2.5, corners=30, positional=2, disc=10 | 13-87-0 | 13% | -25.2 |
| single | mobility | x2 | mobility=10, corners=30, positional=2, disc=10 | 78-22-0 | 78% | +19.6 |
| single | corners | x0.5 | mobility=5, corners=15, positional=2, disc=10 | 45-49-6 | 48% | -0.4 |
| single | corners | x2 | mobility=5, corners=60, positional=2, disc=10 | 47-47-6 | 50% | -0.1 |
| single | positional | x0.5 | mobility=5, corners=30, positional=1, disc=10 | 42-56-2 | 43% | -8.9 |
| single | positional | x2 | mobility=5, corners=30, positional=4, disc=10 | 49-51-0 | 49% | +2.4 |
| single | disc | x0.5 | mobility=5, corners=30, positional=2, disc=5 | 71-27-2 | 72% | +13.1 |
| single | disc | x2 | mobility=5, corners=30, positional=2, disc=20 | 16-83-1 | 16% | -25.7 |
| combined | mobility+disc |  | mobility=10, corners=30, positional=2, disc=5 | 83-17-0 | 83% | +22.6 |

Suggested weights: mobility=10, corners=30, positional=2, disc=5. Weights used by the agent: mobility=10, corners=30, positional=2, disc=5 (the suggested weights).

_Finished 2026-12-20T17:10:37, 1148.0s, 8 worker processes._

## E1: Baseline comparison

| A | B | Games | W-L-D | Win rate | Avg disc diff (sd) | A nodes/move | B nodes/move | A time/move (s) | B time/move (s) | A max depth |
|---|---|---|---|---|---|---|---|---|---|---|
| AlphaBeta-d4 | Random | 100 | 100-0-0 | 100% | +52.3 (9.3) | 803 | 0 | 0.1476 | 0.0000 | 15 |
| AlphaBeta-d4 | ShallowMinimax-d2 | 100 | 100-0-0 | 100% | +52.3 (9.7) | 675 | 42 | 0.1001 | 0.0023 | 17 |
| ShallowMinimax-d2 | Random | 100 | 72-28-0 | 72% | +11.8 (20.9) | 72 | 0 | 0.0032 | 0.0000 | 2 |

_Finished 2026-12-20T17:13:05, 96.7s, 8 worker processes._

## E2: Pruning effect (same positions, same depth)

| Depth | Positions | Same move | Same value | Minimax nodes/move | AB no ordering | AB ordered | Saved (no ordering) | Saved (ordered) | Minimax time/move (s) | AB time/move (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| 2 | 275 | 275 | 275 | 56 | 28 | 28 | 49.3% | 50.8% | 0.0120 | 0.0055 |
| 3 | 298 | 298 | 298 | 484 | 178 | 157 | 63.3% | 67.6% | 0.1190 | 0.0357 |
| 4 | 296 | 296 | 296 | 2979 | 440 | 357 | 85.2% | 88.0% | 0.7520 | 0.0739 |

_Finished 2026-12-20T17:14:00, 54.2s, 8 worker processes._

## E3: Effect of search depth

| A | B | Games | W-L-D | Win rate | Avg disc diff (sd) | A nodes/move | B nodes/move | A time/move (s) | B time/move (s) | A max depth |
|---|---|---|---|---|---|---|---|---|---|---|
| AlphaBeta-d2 | ShallowMinimax-d2 | 100 | 94-6-0 | 94% | +41.7 (21.6) | 290 | 41 | 0.0130 | 0.0020 | 16 |
| AlphaBeta-d4 | ShallowMinimax-d2 | 100 | 100-0-0 | 100% | +52.3 (9.7) | 675 | 42 | 0.1154 | 0.0025 | 17 |
| AlphaBeta-d6 | ShallowMinimax-d2 | 100 | 100-0-0 | 100% | +55.0 (8.4) | 5741 | 39 | 1.1824 | 0.0021 | 17 |
| AlphaBeta-d4 | AlphaBeta-d2 | 100 | 94-6-0 | 94% | +34.8 (24.3) | 966 | 203 | 0.1679 | 0.0137 | 17 |
| AlphaBeta-d6 | AlphaBeta-d4 | 100 | 76-22-2 | 77% | +16.5 (24.6) | 13329 | 980 | 3.0032 | 0.1959 | 16 |

_Finished 2026-12-20T17:42:57, 1737.6s, 8 worker processes._

## E4: Evaluation features (one removed at a time)

| A | B | Games | W-L-D | Win rate | Avg disc diff (sd) | A nodes/move | B nodes/move | A time/move (s) | B time/move (s) | A max depth |
|---|---|---|---|---|---|---|---|---|---|---|
| AlphaBeta-d4 | ShallowMinimax-d2 | 100 | 100-0-0 | 100% | +52.3 (9.7) | 675 | 42 | 0.0988 | 0.0021 | 17 |
| AlphaBeta-d4-no-mobility | ShallowMinimax-d2 | 100 | 98-2-0 | 98% | +47.9 (14.1) | 784 | 65 | 0.0380 | 0.0026 | 17 |
| AlphaBeta-d4-no-corners | ShallowMinimax-d2 | 100 | 97-2-1 | 98% | +41.2 (17.8) | 762 | 40 | 0.0965 | 0.0019 | 17 |
| AlphaBeta-d4-no-positional | ShallowMinimax-d2 | 100 | 100-0-0 | 100% | +51.2 (9.0) | 698 | 42 | 0.0865 | 0.0018 | 17 |
| AlphaBeta-d4-no-disc | ShallowMinimax-d2 | 100 | 98-2-0 | 98% | +50.6 (13.1) | 713 | 39 | 0.0788 | 0.0018 | 17 |
| AlphaBeta-d4-no-mobility | AlphaBeta-d4 | 100 | 23-72-5 | 26% | -21.1 (31.5) | 495 | 683 | 0.0289 | 0.0940 | 15 |
| AlphaBeta-d4-no-corners | AlphaBeta-d4 | 100 | 23-74-3 | 24% | -17.4 (22.8) | 1157 | 1027 | 0.1842 | 0.1624 | 14 |
| AlphaBeta-d4-no-positional | AlphaBeta-d4 | 100 | 35-65-0 | 35% | -8.8 (28.0) | 1133 | 1010 | 0.1872 | 0.1707 | 16 |
| AlphaBeta-d4-no-disc | AlphaBeta-d4 | 100 | 58-40-2 | 59% | +5.4 (23.5) | 969 | 975 | 0.1691 | 0.1787 | 17 |

_Finished 2026-12-20T17:52:39, 582.0s, 8 worker processes._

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

## Failure cases

### Case 1: Horizon effect (Alpha-Beta depth 2)

160 positions (every third move of Alpha-Beta depth 2 with more than 12 empty squares, 20 games against the baseline), each also searched at depth 6 with the same evaluation.

- Depth 2 and depth 6 chose different moves in 82 positions (51%).
- In 7 positions (4%) depth 6 valued the depth-2 move at least 500 points below what depth 2 expected.

Example: opening seed 0, ply 43, Black to move, 13 empty squares (a = depth-2 move, b = depth-6 move).

```
    1 2 3 4 5 6 7 8
1 | B B B B B B B B
2 | B B B B B B B .
3 | B B B B B B B .
4 | B B B B B B . .
5 | W W W W B W . .
6 | B B B B W W b .
7 | B B B B W W . .
8 | B B B B B . a .
```

- Depth 2 plays 8,7, valued +3195; expected line B 8,7 -> W 8,6.
- Depth 6 values that move at +1969; line B 8,7 -> W 8,6 -> B 4,7 -> W 8,8 -> B 5,7 -> W 5,8.
- Depth 6 plays 6,7 instead, valued +3258.

### Case 2: Endgame misjudgement (heuristic Alpha-Beta depth 4, 10 empty squares)

35 positions with exactly 10 empty squares (60 games against the baseline), each solved exactly.

- The heuristic move was not the best in 18 positions (51%); 0 turned a win into a loss.
- Discs given away in total: 81 by the heuristic search, 0 by the final agent (exact endgame search at 10 or fewer empty squares).

Example: opening seed 8, ply 46, White to move (a = heuristic move, b = best move).

```
    1 2 3 4 5 6 7 8
1 | . . a W W W W W
2 | W . B B B W W W
3 | W B B B B W W W
4 | W B B W B B W W
5 | W W B B B B W W
6 | W B W B B . B W
7 | W W W W B . . B
8 | W W W W W b . .
```

| Move | Depth-4 search value | Exact final disc difference |
|---|---|---|
| 8,8 | +3566 | +56 |
| 8,6 (best) | +3566 | +56 |
| 2,2 | +2446 | +50 |
| 7,7 | +3486 | +50 |
| 1,3 (heuristic) | +3593 | +48 |
| 6,6 | +3166 | +44 |
| 7,6 | +2831 | +34 |

_Finished 2026-12-20T18:09:04, 336.1s, 8 worker processes._
