## Weight tuning

Alpha-Beta depth 4, 100 games per candidate against the starting weights, opening seeds 1000+. A change is kept when it reaches a 55% win rate.

| Feature | Factor | Weights tried | W-L-D | Win rate | Avg disc diff |
|---|---|---|---|---|---|
| mobility | x0.5 | mobility=2.5, corners=30, positional=2, disc=10 | 18-81-1 | 18% | -19.7 |
| mobility | x2 | mobility=10, corners=30, positional=2, disc=10 | 68-28-4 | 70% | +14.2 |
| corners | x0.5 | mobility=5, corners=15, positional=2, disc=10 | 48-52-0 | 48% | -1.4 |
| corners | x2 | mobility=5, corners=60, positional=2, disc=10 | 50-50-0 | 50% | -0.0 |
| positional | x0.5 | mobility=5, corners=30, positional=1, disc=10 | 39-58-3 | 40% | -9.3 |
| positional | x2 | mobility=5, corners=30, positional=4, disc=10 | 55-45-0 | 55% | +2.1 |
| disc | x0.5 | mobility=5, corners=30, positional=2, disc=5 | 69-28-3 | 70% | +10.6 |
| disc | x2 | mobility=5, corners=30, positional=2, disc=20 | 17-81-2 | 18% | -21.3 |

Combined weights (mobility=10, corners=30, positional=4, disc=5) against the starting weights: 70-27-3, win rate 72%, avg disc diff +12.0.

Suggested weights: mobility=10, corners=30, positional=4, disc=5
