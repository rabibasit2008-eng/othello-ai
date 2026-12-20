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
