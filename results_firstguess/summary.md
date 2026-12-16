# Othello experiment results

Win rate counts a draw as half a win. All numbers are from agent A's point of view. Time per move is measured while games run in parallel, so compare times within one experiment only.

## E1: Baseline comparison

| A | B | Games | W-L-D | Win rate | Avg disc diff | A nodes/move | A time/move (s) | A max move time (s) | A max depth |
|---|---|---|---|---|---|---|---|---|---|
| AlphaBeta-d4 | Random | 100 | 99-1-0 | 99% | +46.4 | 579 | 0.3028 | 5.52 | 4 |
| AlphaBeta-d4 | ShallowMinimax-d2 | 100 | 98-2-0 | 98% | +44.9 | 448 | 0.2792 | 5.44 | 4 |
| ShallowMinimax-d2 | Random | 100 | 72-28-0 | 72% | +11.8 | 72 | 0.0079 | 0.05 | 2 |

_Run 2026-12-11T16:20:43, Python 3.13.14, 8 worker processes._


## E2: Pruning effect

| Depth | Positions | Identical moves | Identical values | Minimax nodes/move | AB (no ordering) nodes/move | AB (ordered) nodes/move | Saved, no ordering | Saved, ordered | Minimax time/move (s) | AB time/move (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| 2 | 277 | 277 | 277 | 62 | 33 | 30 | 47.3% | 51.0% | 0.0373 | 0.0168 |
| 3 | 294 | 294 | 294 | 597 | 200 | 178 | 66.5% | 70.1% | 0.3685 | 0.1034 |
| 4 | 279 | 279 | 279 | 4456 | 611 | 456 | 86.3% | 89.8% | 2.0248 | 0.1863 |

_Run 2026-12-11T16:23:14, Python 3.13.14, 8 worker processes._

