# Othello experiment results

Win rate counts a draw as half a win. All numbers are from agent A's point of view. Time per move is measured while games run in parallel, so compare times within one experiment only.

## E1: Baseline comparison

| A | B | Games | W-L-D | Win rate | Avg disc diff | A nodes/move | A time/move (s) | A max move time (s) | A max depth |
|---|---|---|---|---|---|---|---|---|---|
| AlphaBeta-d4 | Random | 100 | 100-0-0 | 100% | +52.2 | 780 | 0.3043 | 4.25 | 17 |
| AlphaBeta-d4 | ShallowMinimax-d2 | 100 | 100-0-0 | 100% | +52.3 | 726 | 0.2676 | 5.27 | 16 |
| ShallowMinimax-d2 | Random | 100 | 72-28-0 | 72% | +11.8 | 72 | 0.0076 | 0.04 | 2 |

_Run 2026-12-16T12:01:48, Python 3.13.14, 8 worker processes._


## E2: Pruning effect

| Depth | Positions | Identical moves | Identical values | Minimax nodes/move | AB (no ordering) nodes/move | AB (ordered) nodes/move | Saved, no ordering | Saved, ordered | Minimax time/move (s) | AB time/move (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| 2 | 267 | 267 | 267 | 55 | 28 | 27 | 49.1% | 50.4% | 0.0331 | 0.0146 |
| 3 | 271 | 271 | 271 | 583 | 197 | 176 | 66.2% | 69.8% | 0.3306 | 0.0950 |
| 4 | 297 | 297 | 297 | 3185 | 493 | 365 | 84.5% | 88.5% | 1.8106 | 0.1695 |

_Run 2026-12-16T12:04:04, Python 3.13.14, 8 worker processes._


## E3: Effect of depth

| A | B | Games | W-L-D | Win rate | Avg disc diff | A nodes/move | A time/move (s) | A max move time (s) | A max depth |
|---|---|---|---|---|---|---|---|---|---|
| AlphaBeta-d2 | ShallowMinimax-d2 | 100 | 91-9-0 | 91% | +41.1 | 318 | 0.0329 | 2.98 | 16 |
| AlphaBeta-d4 | ShallowMinimax-d2 | 100 | 100-0-0 | 100% | +52.3 | 726 | 0.2290 | 4.99 | 16 |
| AlphaBeta-d6 | ShallowMinimax-d2 | 100 | 100-0-0 | 100% | +55.9 | 5363 | 2.9977 | 69.71 | 15 |
| AlphaBeta-d4 | AlphaBeta-d2 | 100 | 85-14-1 | 86% | +29.1 | 933 | 0.3403 | 3.92 | 15 |
| AlphaBeta-d6 | AlphaBeta-d4 | 100 | 84-16-0 | 84% | +23.4 | 11203 | 25.5516 | 5904.12 | 15 |

_Run 2026-12-16T15:01:42, Python 3.13.14, 8 worker processes._

**Timing note (added after the run):** the computer paused twice while the AlphaBeta-d6 vs AlphaBeta-d4 games ran (about 5,800 s and about 1,340 s), and the timer kept counting during the pauses. 18 of those 100 games include a pause (seeds 11, 21-26 and 29-33), so the time/move (25.55 s) and max move time (5,904 s) in that row are wrong. For example, seeds 26 (white) and 33 (white) searched exactly the same 938,197 nodes, but took 1,814 s and 220 s. Without the 18 games, AlphaBeta-d6 averaged 4.70 s per move (max 91 s, 8 processes in parallel). Results, disc counts and node counts are not affected. Use `benchmark.md` for clean timings.


## E4: Evaluation features

| A | B | Games | W-L-D | Win rate | Avg disc diff | A nodes/move | A time/move (s) | A max move time (s) | A max depth |
|---|---|---|---|---|---|---|---|---|---|
| AlphaBeta-d4 | ShallowMinimax-d2 | 100 | 100-0-0 | 100% | +52.3 | 726 | 0.0887 | 1.77 | 16 |
| AlphaBeta-d4-no-mobility | ShallowMinimax-d2 | 100 | 100-0-0 | 100% | +47.1 | 832 | 0.0404 | 2.50 | 17 |
| AlphaBeta-d4-no-corners | ShallowMinimax-d2 | 100 | 99-1-0 | 99% | +43.0 | 793 | 0.0901 | 2.02 | 17 |
| AlphaBeta-d4-no-positional | ShallowMinimax-d2 | 100 | 100-0-0 | 100% | +51.2 | 698 | 0.0879 | 0.92 | 17 |
| AlphaBeta-d4-no-disc | ShallowMinimax-d2 | 100 | 97-3-0 | 97% | +48.7 | 720 | 0.0794 | 1.15 | 17 |
| AlphaBeta-d4-no-mobility | AlphaBeta-d4 | 100 | 16-83-1 | 16% | -26.5 | 486 | 0.0270 | 0.44 | 16 |
| AlphaBeta-d4-no-corners | AlphaBeta-d4 | 100 | 24-72-4 | 26% | -18.5 | 1145 | 0.1783 | 1.29 | 14 |
| AlphaBeta-d4-no-positional | AlphaBeta-d4 | 100 | 29-70-1 | 30% | -7.6 | 1121 | 0.1852 | 2.04 | 15 |
| AlphaBeta-d4-no-disc | AlphaBeta-d4 | 100 | 61-39-0 | 61% | +6.4 | 966 | 0.1518 | 1.47 | 15 |

_Run 2026-12-16T15:10:56, Python 3.13.14, 8 worker processes._

