# P08: Othello / Reversi AI

CS272 Artificial Intelligence, BSAI-2k25, Fall 2026, SEECS NUST. Group 13.
Muhammad Rabi Basit (572945), Fatima Tuz Zahra (548819).

A complete Othello environment, two baseline agents (Random and a shallow Minimax), and
an improved agent: Alpha-Beta search with move ordering, a tuned heuristic evaluation and
an exact endgame search. The project uses Python 3 (tested on 3.13) and needs only the
standard library. The report builder also needs `python-docx`, `Pillow` and `matplotlib`.

## Files

| File | What it does |
|---|---|
| `othello.py` | The game: board, legal moves, flipping, passes, terminal test, plus a console game for two humans |
| `agents.py` | Random, Shallow Minimax (baseline), Minimax and Alpha-Beta agents; evaluation function; move ordering |
| `gui.py` | Graphical game (tkinter) for the demo: human or any agent on either side |
| `tests.py` | Correctness tests: rules, perft counts to depth 8, Minimax = Alpha-Beta, exact endgame search |
| `experiments.py` | Every experiment: weight tuning, E1–E4, benchmark (time, nodes, memory), failure cases |
| `results/` | Output of `experiments.py`: CSV tables, a Markdown summary of each part, `summary.md`, `environment.json`, `run_log.txt` |
| `report/` | The technical report (`.docx` and `.pdf`), the presentation slides (`P08_Othello_Presentation.pdf`), `build_report.py` (builds the report from `results/`) and `export_pdf.ps1` |

## How to run

```
python gui.py                          # play or watch: choose players, press New game
python othello.py                      # console game, two humans
python tests.py                        # all tests, about 2-3 minutes
python experiments.py all              # all experiments into results/ (1-2 hours on 8 cores)
python experiments.py e1 e3            # only some parts (tune e1 e2 e3 e4 benchmark failures)
python experiments.py all --quick      # 2-minute check that everything runs

pip install python-docx pillow matplotlib
python report/build_report.py          # rebuild the report from results/
powershell -ExecutionPolicy Bypass -File report/export_pdf.ps1   # export to PDF (needs Word)
```

## Agents

- **Random**: a uniformly random legal move (the sanity floor).
- **Shallow Minimax (main baseline)**: Minimax to depth 2. Its evaluation is own discs minus opponent discs.
- **Alpha-Beta (proposed agent)**: Minimax with Alpha-Beta pruning at depth 4.
  - Move ordering uses a static square table: corners first, X-squares last.
  - Positions are scored with the evaluation function below.
  - With 10 or fewer empty squares, the depth limit is dropped and it searches to the end of the game.

The evaluation is a weighted sum, computed from the point of view of the player to move:

| Feature | Definition | Weight |
|---|---|---|
| Mobility | 100 × (my moves − opp moves) / (my moves + opp moves) | 10 |
| Corners | 25 × (my corners − opp corners) | 30 |
| Positional | −25 per X-square and −10 per C-square next to an *empty* corner; +5 per other edge square (mine minus opponent's) | 2 |
| Disc | phase × 100 × (my discs − opp discs) / all discs, phase = (discs − 4) / 60 | 5 |

The starting weights (5, 30, 2, 10) were tuned with `python experiments.py tune`. A
finished game is scored as 10,000 per disc of final difference, so a certain win always
outranks any heuristic score.

## Reproducibility

- Each matchup is 100 games: 50 opening seeds (0–49), each played with both colours.
  A seed always gives the same 4 random opening moves. Tuning uses seeds 1000 and up.
- Agents are deterministic: ties go to the lowest row, then the lowest column. Random
  agents get seeds derived from the game, so every game can be replayed.
- `results/environment.json` records the hardware, Python version, settings, seeds,
  weights and run times.
- Times per move inside E1–E4 were measured while games ran in parallel. For clean
  times, nodes and memory, use the benchmark, which runs one search at a time.

## Results

The full tables are in `results/summary.md`, and the report in `report/` explains them. The
final agent is Alpha-Beta at depth 4 with the tuned weights and the exact endgame search.

- **Tuning:** mobility ×2 and disc ×0.5 each reached 55% against the starting weights.
  Together they won 83–17.
- **E1 (baseline comparison):** the final agent won 100/100 against Shallow Minimax, by +52.3
  discs on average, and 100/100 against Random. Shallow Minimax beat Random 72/100.
- **E2 (pruning):** Minimax and Alpha-Beta picked the same move with the same value in all
  869 positions. Alpha-Beta with ordering expanded 51% / 68% / 88% fewer nodes at depth
  2 / 3 / 4.
- **E3 (depth):** against Shallow Minimax, depth 2 / 4 / 6 won 94% / 100% / 100%. Head to head,
  depth 4 beat depth 2 by 94–6, and depth 6 beat depth 4 by 76–22–2. Benchmark cost per move:
  25 / 382 / 5,777 nodes and 2.5 / 4.4 / 7.9 KB peak memory.
- **E4 (features):** against the full agent, the version without corners won 24% and the one
  without mobility 26%, so these two matter most. Without positional it won 35%. Without the
  disc feature it won 59%, so at its current weight that feature slightly hurts head to head.
- **Failures:** horizon effect: depth 2 chose a different move from depth 6 in 51% of
  positions, and in 4% it missed a reply just beyond its depth. Endgame misjudgement: at 10
  empty squares the depth-4 heuristic move was not the best in 51% of positions, giving away
  81 discs in total. The exact endgame search gives away 0.
- **Timing note:** two benchmark timings (Alpha-Beta without ordering, and the final agent)
  were measured while other programs were running, so they are too high. Their node counts and
  memory are correct. For clean times, rerun `python experiments.py benchmark` on an idle
  machine, then rebuild the report.
