# Othello experiment results

Win rate counts a draw as half a win. All numbers are from agent A's point of view. Time per move is measured while games run in parallel, so compare times within one experiment only.

## E1: Baseline comparison

| A | B | Games | W-L-D | Win rate | Avg disc diff | A nodes/move | A time/move (s) | A max move time (s) | A max depth |
|---|---|---|---|---|---|---|---|---|---|
| AlphaBeta-d4 | Random | 100 | 100-0-0 | 100% | +46.2 | 520 | 0.2399 | 4.01 | 4 |
| AlphaBeta-d4 | ShallowMinimax-d2 | 100 | 100-0-0 | 100% | +46.2 | 414 | 0.3011 | 6.82 | 4 |
| ShallowMinimax-d2 | Random | 100 | 72-28-0 | 72% | +11.8 | 72 | 0.0076 | 0.03 | 2 |

_Run 2026-12-15T19:36:46, Python 3.13.14, 8 worker processes._


## E2: Pruning effect

| Depth | Positions | Identical moves | Identical values | Minimax nodes/move | AB (no ordering) nodes/move | AB (ordered) nodes/move | Saved, no ordering | Saved, ordered | Minimax time/move (s) | AB time/move (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| 2 | 267 | 267 | 267 | 55 | 28 | 27 | 49.1% | 50.4% | 0.0342 | 0.0154 |
| 3 | 271 | 271 | 271 | 583 | 197 | 176 | 66.2% | 69.8% | 0.3606 | 0.1035 |
| 4 | 297 | 297 | 297 | 3185 | 493 | 365 | 84.5% | 88.5% | 2.3319 | 0.2143 |

_Run 2026-12-15T19:39:40, Python 3.13.14, 8 worker processes._


## E3: Effect of depth

| A | B | Games | W-L-D | Win rate | Avg disc diff | A nodes/move | A time/move (s) | A max move time (s) | A max depth |
|---|---|---|---|---|---|---|---|---|---|
| AlphaBeta-d2 | ShallowMinimax-d2 | 100 | 89-11-0 | 89% | +31.8 | 27 | 0.0166 | 0.12 | 2 |
| AlphaBeta-d4 | ShallowMinimax-d2 | 100 | 100-0-0 | 100% | +46.2 | 414 | 0.2316 | 4.17 | 4 |
| AlphaBeta-d6 | ShallowMinimax-d2 | 100 | 100-0-0 | 100% | +53.0 | 5309 | 2.8135 | 58.05 | 6 |
| AlphaBeta-d4 | AlphaBeta-d2 | 100 | 89-11-0 | 89% | +28.0 | 683 | 0.3869 | 3.36 | 4 |
| AlphaBeta-d6 | AlphaBeta-d4 | 100 | 82-18-0 | 82% | +22.9 | 11047 | 2.7941 | 165.25 | 6 |

_Run 2026-12-15T20:19:11, Python 3.13.14, 8 worker processes._


## E4: Evaluation features

| A | B | Games | W-L-D | Win rate | Avg disc diff | A nodes/move | A time/move (s) | A max move time (s) | A max depth |
|---|---|---|---|---|---|---|---|---|---|
| AlphaBeta-d4 | ShallowMinimax-d2 | 100 | 100-0-0 | 100% | +46.2 | 414 | 0.0785 | 0.93 | 4 |
| AlphaBeta-d4-no-mobility | ShallowMinimax-d2 | 100 | 100-0-0 | 100% | +38.3 | 437 | 0.0308 | 0.50 | 4 |
| AlphaBeta-d4-no-corners | ShallowMinimax-d2 | 100 | 96-2-2 | 97% | +34.8 | 448 | 0.0824 | 0.91 | 4 |
| AlphaBeta-d4-no-positional | ShallowMinimax-d2 | 100 | 100-0-0 | 100% | +45.5 | 437 | 0.0819 | 1.14 | 4 |
| AlphaBeta-d4-no-disc | ShallowMinimax-d2 | 100 | 97-3-0 | 97% | +41.7 | 401 | 0.0721 | 0.87 | 4 |
| AlphaBeta-d4-no-mobility | AlphaBeta-d4 | 100 | 21-78-1 | 22% | -19.6 | 370 | 0.0240 | 0.31 | 4 |
| AlphaBeta-d4-no-corners | AlphaBeta-d4 | 100 | 22-78-0 | 22% | -20.1 | 837 | 0.1684 | 1.33 | 4 |
| AlphaBeta-d4-no-positional | AlphaBeta-d4 | 100 | 30-66-4 | 32% | -8.8 | 842 | 0.1812 | 1.94 | 4 |
| AlphaBeta-d4-no-disc | AlphaBeta-d4 | 100 | 61-38-1 | 62% | +2.0 | 737 | 0.1459 | 1.59 | 4 |

_Run 2026-12-15T20:27:49, Python 3.13.14, 8 worker processes._

