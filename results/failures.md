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
