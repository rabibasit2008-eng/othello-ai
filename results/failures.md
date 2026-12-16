## Failure analysis

### Case 1: Horizon effect (Alpha-Beta depth 2)

Positions: 162 (every third move of Alpha-Beta depth 2, more than 12 empty squares, 20 games against the shallow baseline). Each was also searched at depth 6 with the same evaluation.

- The depth-2 move differed from the depth-6 move in 85 positions (52%).
- In 7 positions (4%) the moves differed and the depth-6 search valued the depth-2 move at least 500 points below what the depth-2 search expected: the shallow search walked into something it could not see.

Clearest example: opening seed 0, ply 43, Black to move, 13 empty squares. `a` = depth-2 move, `b` = depth-6 move.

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

- Depth 2 plays **8,7**, valued at +3255. Expected line: B 8,7 -> W 8,6.
- Depth 6 values the same move at +2039. Line it sees: B 8,7 -> W 8,6 -> B 4,7 -> W 8,8 -> B 5,7 -> W 5,8.
- Depth 6 plays **6,7** instead, valued at +3328.

The reply that punishes the depth-2 move comes after ply 2, beyond its horizon, so the evaluation is applied to a position that still looks good.

### Case 2: Endgame misjudgement (Alpha-Beta depth 4, 10 empty squares)

Positions: 37 with exactly 10 empty squares and Alpha-Beta depth 4 to move (60 games against the shallow baseline). Each was solved exactly by searching to the end of the game.

- The agent's move was not the best in 13 positions (35%), costing 4.7 discs on average when wrong. 0 of these turned a win into a loss.
- Total discs given away: 61 with the full evaluation, 52 with mobility switched off (11 wrong positions), and 0 with the exact endgame search that the final agent uses at 10 or fewer empty squares.

Clearest example: opening seed 0, ply 46, Black to move. `a` = agent's move, `b` = best move by exact search.

```
    1 2 3 4 5 6 7 8
1 | B B B . a . W B
2 | W W W W W . W B
3 | . W B W W W W B
4 | . W W W W B W B
5 | b . W W B W W B
6 | . B . W W B W B
7 | B B B B B B B B
8 | B B B B B B B B
```

| Move | Depth-4 search value | Exact final disc difference |
|---|---|---|
| 5,1 (best) | +4031 | +44 |
| 1,6 | +4062 | +42 |
| 3,1 | +3693 | +36 |
| 4,1 | +3702 | +30 |
| 5,2 | +3671 | +30 |
| 2,6 | +3947 | +28 |
| 1,4 | +3657 | +26 |
| 6,3 | +3700 | +26 |
| 1,5 (agent) | +4262 | +22 |

The depth-4 search stops before the end of the game and scores those positions with the heuristic, which rewards mobility, corners and edges. With so few squares left those features no longer predict the result; only the final disc count matters. The remaining tree is small enough to search exactly, so the final agent switches to an exact endgame search at 10 or fewer empty squares, which removes this failure.
