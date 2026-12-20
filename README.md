# P08: Othello / Reversi AI

CS272 Artificial Intelligence, BSAI-2k25, Fall 2026, SEECS NUST.
Muhammad Rabi Basit (572945), Fatima Tuz Zahra (548819).

A complete Othello environment, baseline agents (Random, shallow Minimax), and an
Alpha-Beta agent with a tuned heuristic evaluation, plus the experiments E1–E4 and
failure analysis from the proposal. Pure Python 3 (tested on 3.13), standard library only.

## Files

| File | What it does |
|---|---|
| `othello.py` | Game environment: board, legal moves, flipping, terminal test, two-player console game |
| `agents.py` | Random, Minimax, Alpha-Beta agents; evaluation function; move ordering |
| `runner.py` | Plays agent-vs-agent games (seeded openings, colours swapped, stats) |
| `experiments.py` | Runs E1–E4 and writes CSV and Markdown results |
| `tune.py` | Experimental tuning of the evaluation weights |
| `failures.py` | Finds and documents failure cases (horizon effect, endgame misjudgement) |
| `benchmark.py` | Clean cost per move: every agent searches the same 92 positions, one at a time |
| `gui.py` | Graphical game (tkinter): click to play against any agent, or watch two agents |
| `play.py` | Console interface: human vs AI, or AI vs AI demo |
| `test_rules.py` | Rule tests: published perft counts to depth 8, flips, edges, passes, game end |
| `test_agents.py` | Correctness tests (flips, Minimax = Alpha-Beta, features, exact endgame search) |
| `results/` | Final results (CSV, `summary.md`, `tuning.md`, `failures.md`, `benchmark.md`, logs, metadata) |
| `report/` | Technical report (`P08_Othello_Technical_Report.docx` / `.pdf`) and the script that builds it from `results/` |
| `results_before_endgame/` | Earlier full run, before the exact endgame search was added |
| `results_firstguess/` | Earlier partial run with the hand-set weights from before tuning |

## How to run

```
python gui.py                                   # graphical game: pick players, click to move
python play.py                                  # console game, choose players interactively
python play.py --black human --white ab4        # you vs Alpha-Beta depth 4
python play.py --black ab6 --white shallow --delay 0.5   # watch a demo game
python othello.py                               # two humans

python test_rules.py                            # rule tests, a few seconds
python test_agents.py                           # agent tests, about 1-2 minutes
python tune.py                                  # weight tuning, about 15 minutes
python experiments.py all                       # E1-E4, 1-3 hours on 8 cores
python experiments.py e1 e2                     # only some experiments
python experiments.py all --quick               # 1-minute smoke test
python failures.py                              # failure analysis, about 10 minutes
python benchmark.py                             # clean time/nodes per move, about 5 minutes

python report/build_report.py                   # rebuild the report from results/
powershell -ExecutionPolicy Bypass -File report/export_pdf.ps1   # export it to PDF (needs Word)
```

In `gui.py`, choose Human or an AI for each colour and press New game; dots mark your
legal moves and the last move is outlined in red. AI moves run in the background, so
the window stays responsive even at depth 6.

Player codes for `play.py`: `human`, `random`, `shallow` (Minimax depth 2, disc
difference), `abN` (Alpha-Beta depth N), `mmN` (plain Minimax depth N).
In the game, type moves as `row col` (1–8), e.g. `3 4`; `*` marks legal moves.

## Agents

- **Random**: uniformly random legal move.
- **Shallow Minimax (main baseline)**: Minimax, depth 2, evaluation = own discs minus opponent discs.
- **Alpha-Beta (improved agent)**: Minimax with Alpha-Beta pruning, configurable depth,
  move ordering by a static square table (corners first, X-squares last), the
  heuristic evaluation below, and an exact endgame search: with 10 or fewer empty
  squares it searches to the end of the game (about 0.15 s per move).

Evaluation (from the mover's point of view, weighted sum):

| Feature | Definition | Weight |
|---|---|---|
| Mobility | 100 × (my moves − opp moves) / (my moves + opp moves) | 10 |
| Corners | 25 × (my corners − opp corners) | 30 |
| Positional | −25 per X-square, −10 per C-square next to an *empty* corner; +5 per other edge square (mine minus opponent's) | 4 |
| Disc | phase × 100 × (my discs − opp discs) / all discs, phase = (discs − 4) / 60 | 5 |

Weights were first set by hand (5, 30, 2, 10) and then tuned with `tune.py`.
Finished games are scored 10,000 per disc of final difference, so a sure win always
beats any heuristic value.

## Reproducibility

- Each matchup: 100 games = 50 opening seeds (0–49) × both colours. Each seed gives the
  same 4 random opening moves every time. Tuning uses seeds 1000+.
- Agents are deterministic (ties go to the lowest row, then column); Random agents get
  seeds derived from the game.
- Depths, weights, Python version and platform are saved in `results/eN_metadata.json`.
- Times per move in E1–E4 are measured while games run in parallel (8 processes), so
  compare them within one experiment; `benchmark.py` gives load-free times.
- In E3, AlphaBeta-d6 vs AlphaBeta-d4, the computer paused twice during the run, so 18 games
  have wrong move times (up to 5,904 s). Results and node counts are fine; see the note in `results/e3.md`.

## Results

Full tables: `results/summary.md`, `results/benchmark.md`, `results/failures.md`,
`results/tuning.md`. The report (`report/`) explains them. All results below use the
final agent (tuned weights + exact endgame search at 10 or fewer empty squares).

- **E1:** Alpha-Beta depth 4 won 100/100 against Random (+52.2 discs on average) and
  100/100 against shallow Minimax (+52.3). Shallow Minimax beat Random 72/100.
- **E2:** Minimax and Alpha-Beta chose the same move with the same value in all 835
  positions. Alpha-Beta with ordering expanded 50% fewer nodes at depth 2, 70% at
  depth 3 and 89% at depth 4.
- **E3:** against shallow Minimax, depth 2 / 4 / 6 won 91% / 100% / 100% (disc
  difference +41.1 / +52.3 / +55.9). Head to head, depth 4 beat depth 2 85–14–1 and
  depth 6 beat depth 4 84–16. Cost per move (benchmark): 26 / 406 / 5,880 nodes,
  0.002 / 0.024 / 0.33 s.
- **E4:** against the full agent, versions without mobility won 16%, without corners
  26%, without positional 30%: each of these features helps, mobility most. The
  version without the disc feature won 61% (+6.4 discs), so at weight 5 the disc
  feature still slightly hurts head to head, although the full agent does better
  against the shallow baseline (100% vs 97%).
- **Failures:** horizon effect (depth 2 differs from depth 6 in 52% of positions; in
  4% it walked into a reply it could not see), and endgame misjudgement (with 10
  empty squares the depth-4 heuristic move was not optimal in 35% of positions,
  61 discs lost in total). With the exact endgame search the agent loses 0 discs in
  those positions.
