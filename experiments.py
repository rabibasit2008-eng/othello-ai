# experiments.py
# ------------------------------------------------------------------
# Every experiment of the project, and the code that plays the games.
#
#   python experiments.py all            # everything (about 1-2 hours on 8 cores)
#   python experiments.py e1 e3          # only some parts
#   python experiments.py all --quick    # tiny settings, about 1-2 minutes
#
# Parts (in the order "all" runs them):
#   tune       weight tuning of the evaluation function (done before E1-E4)
#   e1         baseline comparison: Alpha-Beta vs Random and vs Shallow Minimax
#   e2         pruning effect: Minimax vs Alpha-Beta on the same positions
#   e3         effect of search depth (2, 4, 6)
#   e4         evaluation features, one removed at a time
#   benchmark  clean time, nodes and memory per move on fixed positions
#   failures   failure cases: horizon effect and endgame misjudgement
#
# Fair, repeatable games: every matchup is 100 games = 50 opening seeds,
# each played once with agent A as Black and once as White. Seed k always
# gives the same 4 random opening moves. Tuning uses seeds 1000+, the
# experiments use seeds 0-49, so the weights are not tested on the openings
# they were tuned on.
#
# Output (results/): <part>.csv (+ <part>_games.csv), <part>.md,
# summary.md (all parts together) and environment.json (hardware,
# software, settings and weights, for reproducibility).
# ------------------------------------------------------------------
import argparse
import csv
import json
import math
import os
import platform
import random
import statistics
import sys
import time
import tracemalloc
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime

import agents
from othello import SIZE, create_board, get_legal_moves, make_move, count_discs
from agents import (RandomAgent, MinimaxAgent, AlphaBetaAgent, HeuristicEvaluator,
                    make_shallow_minimax, make_alphabeta, apply_move, moves_with_flips,
                    order_moves, is_terminal, terminal_utility, has_legal_move,
                    count_empties, TERMINAL_WEIGHT, ENDGAME_EMPTIES, EXACT_DEPTH)

OPENING_MOVES = 4           # random moves played before the agents take over
TUNING_FIRST_SEED = 1000    # tuning openings; experiments use seeds 0..49
TUNING_THRESHOLD = 0.55     # a weight change is kept at >= 55% win rate
HORIZON_THRESHOLD = 500     # failure case 1: how far depth 2 must misjudge its move

RANDOM = {"kind": "random"}
SHALLOW = {"kind": "shallow_minimax", "depth": 2}


def AB(depth, disabled=(), weights=None, ordering=True):
    spec = {"kind": "alphabeta", "depth": depth}
    if disabled:
        spec["disabled"] = list(disabled)
    if weights:
        spec["weights"] = weights
    if not ordering:
        spec["ordering"] = False
    return spec


# ==================================================================
# 1. Playing games
# ==================================================================
# Agents are described by small dicts ("specs") so games can run in
# parallel worker processes and the settings can be written to the results.

def build_agent(spec, seed=0):
    kind = spec["kind"]
    if kind == "random":
        return RandomAgent(seed=spec.get("seed", seed))
    if kind == "shallow_minimax":
        return make_shallow_minimax(spec.get("depth", 2))
    if kind == "minimax":
        return MinimaxAgent(spec["depth"])
    if kind == "alphabeta":
        return make_alphabeta(spec["depth"], disabled=spec.get("disabled", ()),
                              weights=spec.get("weights"),
                              ordering=spec.get("ordering", True),
                              endgame=spec.get("endgame"))
    raise ValueError(f"unknown agent kind {kind!r}")


def spec_name(spec):
    kind = spec["kind"]
    if kind == "random":
        return "Random"
    if kind == "shallow_minimax":
        return f"ShallowMinimax-d{spec.get('depth', 2)}"
    if kind == "minimax":
        return f"Minimax-d{spec['depth']}"
    name = f"AlphaBeta-d{spec['depth']}"
    if spec.get("disabled"):
        name += "-no-" + "-".join(spec["disabled"])
    if not spec.get("ordering", True):
        name += "-noorder"
    return name


def random_opening(seed, n_moves=OPENING_MOVES):
    """Board and player to move after n seeded random moves."""
    rng = random.Random(seed)
    board, player = create_board(), 1
    played = 0
    while played < n_moves:
        lm = get_legal_moves(board, player)
        if not lm:
            if not get_legal_moves(board, 3 - player):
                break
            player = 3 - player
            continue
        board = make_move(board, rng.choice(lm), player)
        player = 3 - player
        played += 1
    return board, player


def play_match(agent_black, agent_white, seed=0, on_move=None):
    """Play one game from opening `seed`. Returns the score and each side's
    stats. on_move(board, player, move, ply) is called before each move."""
    board, player = random_opening(seed)
    players = {1: agent_black, 2: agent_white}
    for a in players.values():
        a.reset_stats()
    moves = {1: 0, 2: 0}
    ply = 0
    while True:
        lm = get_legal_moves(board, player)
        if not lm:
            if not get_legal_moves(board, 3 - player):
                break                      # nobody can move: game over
            player = 3 - player            # pass
            continue
        move = players[player](board, player)
        assert move in lm, f"illegal move {move} by player {player}"
        if on_move:
            on_move(board, player, move, ply)
        board = make_move(board, move, player)
        moves[player] += 1
        ply += 1
        player = 3 - player

    b, w = count_discs(board)
    result = {"seed": seed, "black_discs": b, "white_discs": w, "diff_black": b - w}
    for side, colour in ((1, "black"), (2, "white")):
        hist = getattr(players[side], "history", [])
        result[f"{colour}_moves"] = moves[side]
        result[f"{colour}_nodes"] = sum(h["nodes"] for h in hist)
        result[f"{colour}_time"] = sum(h["time"] for h in hist)
        result[f"{colour}_max_depth"] = max((h["max_depth"] for h in hist), default=0)
        result[f"{colour}_max_move_time"] = max((h["time"] for h in hist), default=0.0)
    return result


def _play_one(args):
    spec_a, spec_b, seed, a_is_black = args
    # Random agents get a seed tied to the game, so every game is repeatable
    a = build_agent(spec_a, seed=10_000 + 2 * seed + (0 if a_is_black else 1))
    b = build_agent(spec_b, seed=20_000 + 2 * seed + (0 if a_is_black else 1))
    r = play_match(a, b, seed) if a_is_black else play_match(b, a, seed)
    a_col, b_col = ("black", "white") if a_is_black else ("white", "black")
    diff_a = r["diff_black"] if a_is_black else -r["diff_black"]
    row = {"agent_a": spec_name(spec_a), "agent_b": spec_name(spec_b),
           "opening_seed": seed, "a_colour": a_col,
           "a_discs": r[f"{a_col}_discs"], "b_discs": r[f"{b_col}_discs"],
           "diff_a": diff_a,
           "result_a": "win" if diff_a > 0 else "loss" if diff_a < 0 else "draw"}
    for who, col in (("a", a_col), ("b", b_col)):
        for k in ("moves", "nodes", "time", "max_depth", "max_move_time"):
            row[f"{who}_{k}"] = r[f"{col}_{k}"]
    return row


def run_matchup(spec_a, spec_b, n_games, workers, first_seed=0):
    """n_games games: n/2 openings, each with A as Black and as White."""
    jobs = [(spec_a, spec_b, first_seed + k, black)
            for k in range(n_games // 2) for black in (True, False)]
    if workers == 1:
        return [_play_one(j) for j in jobs]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(_play_one, jobs))


def summarise(rows):
    """One summary row per matchup, from A's point of view.
    Win rate counts a draw as half a win."""
    n = len(rows)
    wins = sum(r["result_a"] == "win" for r in rows)
    losses = sum(r["result_a"] == "loss" for r in rows)
    diffs = [r["diff_a"] for r in rows]
    out = {"agent_a": rows[0]["agent_a"], "agent_b": rows[0]["agent_b"],
           "games": n, "wins": wins, "losses": losses, "draws": n - wins - losses,
           "win_rate": (wins + 0.5 * (n - wins - losses)) / n,
           "avg_diff": statistics.mean(diffs),
           "sd_diff": statistics.stdev(diffs) if n > 1 else 0.0}
    for who in ("a", "b"):
        moves = sum(r[f"{who}_moves"] for r in rows) or 1
        out[f"{who}_nodes_per_move"] = sum(r[f"{who}_nodes"] for r in rows) / moves
        out[f"{who}_time_per_move"] = sum(r[f"{who}_time"] for r in rows) / moves
        out[f"{who}_max_depth"] = max(r[f"{who}_max_depth"] for r in rows)
        out[f"{who}_max_move_time"] = max(r[f"{who}_max_move_time"] for r in rows)
    return out


# ==================================================================
# 2. Output helpers
# ==================================================================

def write_csv(path, rows):
    if not rows:
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def md_table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(lines)


def matchup_md(summaries):
    return md_table(
        ["A", "B", "Games", "W-L-D", "Win rate", "Avg disc diff (sd)",
         "A nodes/move", "B nodes/move", "A time/move (s)", "B time/move (s)", "A max depth"],
        [[s["agent_a"], s["agent_b"], s["games"], f"{s['wins']}-{s['losses']}-{s['draws']}",
          f"{s['win_rate']:.0%}", f"{s['avg_diff']:+.1f} ({s['sd_diff']:.1f})",
          f"{s['a_nodes_per_move']:.0f}", f"{s['b_nodes_per_move']:.0f}",
          f"{s['a_time_per_move']:.4f}", f"{s['b_time_per_move']:.4f}", s["a_max_depth"]]
         for s in summaries])


def run_matchups(name, pairs, cfg, out_dir, first_seed=0):
    """Play each (A, B) pair; save per-game and summary CSVs after each."""
    all_rows, summaries = [], []
    for spec_a, spec_b in pairs:
        t = time.perf_counter()
        print(f"  {spec_name(spec_a)} vs {spec_name(spec_b)} ({cfg['games']} games)...",
              end=" ", flush=True)
        rows = run_matchup(spec_a, spec_b, cfg["games"], cfg["workers"], first_seed)
        s = summarise(rows)
        s["wall_time_s"] = round(time.perf_counter() - t, 1)
        print(f"{s['wins']}-{s['losses']}-{s['draws']}, avg diff {s['avg_diff']:+.1f} "
              f"[{s['wall_time_s']}s]", flush=True)
        for r in rows:
            r["part"] = name
        all_rows += rows
        summaries.append(s)
        write_csv(os.path.join(out_dir, f"{name}_games.csv"), all_rows)
        write_csv(os.path.join(out_dir, f"{name}.csv"), summaries)
    return summaries


# ==================================================================
# 3. Weight tuning (one round of coordinate search)
# ==================================================================
# For each feature, try its weight x0.5 and x2 (others fixed); each
# candidate plays the starting weights head to head. Changes reaching
# 55% are combined and the combination is checked the same way.

def fmt_weights(w):
    return ", ".join(f"{k}={v:g}" for k, v in w.items())


def part_tune(cfg, out_dir):
    d = cfg["tune_depth"]
    base = dict(agents.FIRST_GUESS_WEIGHTS)
    rows, accepted = [], {}
    print(f"  start weights: {fmt_weights(base)}")

    def match(cand):
        return summarise(run_matchup(AB(d, weights=cand), AB(d, weights=base),
                                     cfg["games"], cfg["workers"], TUNING_FIRST_SEED))

    for feat in HeuristicEvaluator.FEATURES:
        best = None
        for factor in (0.5, 2.0):
            cand = dict(base, **{feat: base[feat] * factor})
            s = match(cand)
            rows.append({"step": "single", "feature": feat, "factor": factor,
                         "weights": fmt_weights(cand), "wins": s["wins"],
                         "losses": s["losses"], "draws": s["draws"],
                         "win_rate": round(s["win_rate"], 3), "avg_diff": round(s["avg_diff"], 2)})
            print(f"  {feat} x{factor:g}: {s['wins']}-{s['losses']}-{s['draws']} "
                  f"({s['win_rate']:.0%})", flush=True)
            if s["win_rate"] >= TUNING_THRESHOLD and (best is None or s["win_rate"] > best[1]):
                best = (factor, s["win_rate"])
        if best:
            accepted[feat] = base[feat] * best[0]
        write_csv(os.path.join(out_dir, "tune.csv"), rows)

    final = dict(base, **accepted)
    if accepted:
        s = match(final)
        rows.append({"step": "combined", "feature": "+".join(accepted), "factor": "",
                     "weights": fmt_weights(final), "wins": s["wins"], "losses": s["losses"],
                     "draws": s["draws"], "win_rate": round(s["win_rate"], 3),
                     "avg_diff": round(s["avg_diff"], 2)})
        write_csv(os.path.join(out_dir, "tune.csv"), rows)
    print(f"  suggested weights: {fmt_weights(final)} "
          f"(agents.py uses {fmt_weights(agents.DEFAULT_WEIGHTS)})")
    return "\n".join([
        "## Weight tuning\n",
        f"Alpha-Beta depth {d} vs the same agent with the starting weights, {cfg['games']} "
        f"games per candidate, opening seeds {TUNING_FIRST_SEED}+. A change is kept at a "
        f"{TUNING_THRESHOLD:.0%} win rate or more.\n",
        md_table(["Step", "Feature", "Factor", "Weights", "W-L-D", "Win rate", "Avg disc diff"],
                 [[r["step"], r["feature"], f"x{r['factor']:g}" if r["factor"] else "",
                   r["weights"], f"{r['wins']}-{r['losses']}-{r['draws']}",
                   f"{r['win_rate']:.0%}", f"{r['avg_diff']:+.1f}"] for r in rows]),
        f"\nSuggested weights: {fmt_weights(final)}. "
        f"Weights used by the agent: {fmt_weights(agents.DEFAULT_WEIGHTS)}.\n"])


# ==================================================================
# 4. Experiments E1-E4
# ==================================================================

def part_e1(cfg, out_dir):
    """Baseline comparison (mandatory)."""
    d = cfg["main_depth"]
    s = run_matchups("e1", [(AB(d), RANDOM), (AB(d), SHALLOW), (SHALLOW, RANDOM)],
                     cfg, out_dir)
    return "## E1: Baseline comparison\n\n" + matchup_md(s) + "\n"


def _e2_game(args):
    """Play Alpha-Beta vs the baseline; at every Alpha-Beta move also search
    the same position with Minimax and with Alpha-Beta without ordering.
    The exact endgame search is off here, so all three search the same tree."""
    depth, seed, ab_is_black = args
    ev = HeuristicEvaluator()
    ab = AlphaBetaAgent(depth, ev, ordering=True)
    ab_plain = AlphaBetaAgent(depth, ev, ordering=False)
    mm = MinimaxAgent(depth, ev)
    ab_colour = 1 if ab_is_black else 2
    rows = []

    def inspect(board, player, move, ply):
        if player != ab_colour:
            return
        mm_move, mm_val = mm.choose(board, player)
        pl_move, pl_val = ab_plain.choose(board, player)
        h_ab, h_mm, h_pl = ab.history[-1], mm.history[-1], ab_plain.history[-1]
        rows.append({"depth": depth, "opening_seed": seed,
                     "ab_colour": "black" if ab_is_black else "white", "ply": ply,
                     "same_move": move == mm_move == pl_move,
                     "same_value": h_ab["value"] == mm_val == pl_val,
                     "mm_nodes": h_mm["nodes"], "ab_noorder_nodes": h_pl["nodes"],
                     "ab_nodes": h_ab["nodes"], "mm_time": h_mm["time"],
                     "ab_noorder_time": h_pl["time"], "ab_time": h_ab["time"],
                     "mm_max_depth": h_mm["max_depth"], "ab_max_depth": h_ab["max_depth"]})

    opp = build_agent(SHALLOW)
    if ab_is_black:
        play_match(ab, opp, seed, on_move=inspect)
    else:
        play_match(opp, ab, seed, on_move=inspect)
    return rows


def part_e2(cfg, out_dir):
    all_rows, summary = [], []
    for depth in cfg["e2_depths"]:
        t = time.perf_counter()
        n = cfg["e2_games"]
        jobs = [(depth, k, black) for k in range(n // 2) for black in (True, False)]
        print(f"  depth {depth} ({n} games)...", end=" ", flush=True)
        with ProcessPoolExecutor(max_workers=cfg["workers"]) as pool:
            rows = [r for game in pool.map(_e2_game, jobs) for r in game]
        mm = sum(r["mm_nodes"] for r in rows)
        pl = sum(r["ab_noorder_nodes"] for r in rows)
        ab = sum(r["ab_nodes"] for r in rows)
        s = {"depth": depth, "games": n, "positions": len(rows),
             "identical_moves": sum(r["same_move"] for r in rows),
             "identical_values": sum(r["same_value"] for r in rows),
             "mm_nodes_per_move": mm / len(rows),
             "ab_noorder_nodes_per_move": pl / len(rows),
             "ab_nodes_per_move": ab / len(rows),
             "saved_noorder_pct": 100 * (1 - pl / mm),
             "saved_ordered_pct": 100 * (1 - ab / mm),
             "mm_time_per_move": sum(r["mm_time"] for r in rows) / len(rows),
             "ab_time_per_move": sum(r["ab_time"] for r in rows) / len(rows),
             "wall_time_s": round(time.perf_counter() - t, 1)}
        print(f"{s['identical_moves']}/{s['positions']} identical, "
              f"{s['saved_ordered_pct']:.1f}% nodes saved [{s['wall_time_s']}s]", flush=True)
        all_rows += rows
        summary.append(s)
        write_csv(os.path.join(out_dir, "e2_positions.csv"), all_rows)
        write_csv(os.path.join(out_dir, "e2.csv"), summary)
    return "## E2: Pruning effect (same positions, same depth)\n\n" + md_table(
        ["Depth", "Positions", "Same move", "Same value", "Minimax nodes/move",
         "AB no ordering", "AB ordered", "Saved (no ordering)", "Saved (ordered)",
         "Minimax time/move (s)", "AB time/move (s)"],
        [[s["depth"], s["positions"], s["identical_moves"], s["identical_values"],
          f"{s['mm_nodes_per_move']:.0f}", f"{s['ab_noorder_nodes_per_move']:.0f}",
          f"{s['ab_nodes_per_move']:.0f}", f"{s['saved_noorder_pct']:.1f}%",
          f"{s['saved_ordered_pct']:.1f}%", f"{s['mm_time_per_move']:.4f}",
          f"{s['ab_time_per_move']:.4f}"] for s in summary]) + "\n"


def part_e3(cfg, out_dir):
    depths = cfg["e3_depths"]
    pairs = [(AB(d), SHALLOW) for d in depths]                          # common opponent
    pairs += [(AB(hi), AB(lo)) for lo, hi in zip(depths, depths[1:])]  # head to head
    s = run_matchups("e3", pairs, cfg, out_dir)
    return "## E3: Effect of search depth\n\n" + matchup_md(s) + "\n"


def part_e4(cfg, out_dir):
    d = cfg["main_depth"]
    feats = HeuristicEvaluator.FEATURES
    pairs = [(AB(d), SHALLOW)] + [(AB(d, [f]), SHALLOW) for f in feats]
    pairs += [(AB(d, [f]), AB(d)) for f in feats]
    s = run_matchups("e4", pairs, cfg, out_dir)
    return "## E4: Evaluation features (one removed at a time)\n\n" + matchup_md(s) + "\n"


# ==================================================================
# 5. Benchmark: clean time, nodes and memory per move
# ==================================================================
# Experiment times are measured while 8 games run in parallel. Here every
# agent searches the SAME fixed positions one at a time in one process.
# Memory = peak Python memory allocated during one search (tracemalloc),
# measured in a second pass because tracing slows the search down.

def collect_positions(spec, n_openings, condition=lambda b: True, every=1):
    """Positions where the agent `spec` is to move, from its games against
    the shallow baseline with both colours. every=k keeps every k-th move."""
    out = []
    for seed in range(n_openings):
        for agent_black in (True, False):
            agent, opp = build_agent(spec), build_agent(SHALLOW)
            colour, count = (1 if agent_black else 2), [0]

            def grab(board, player, move, ply):
                if player == colour and condition(board):
                    if count[0] % every == 0:
                        out.append((seed, ply, [r[:] for r in board], player))
                    count[0] += 1

            if agent_black:
                play_match(agent, opp, seed, on_move=grab)
            else:
                play_match(opp, agent, seed, on_move=grab)
    return out


def part_benchmark(cfg, out_dir):
    positions = collect_positions(AB(cfg["main_depth"]), cfg["bench_openings"], every=2)
    ev = HeuristicEvaluator()
    contenders = [
        ("Shallow Minimax d2 (baseline)", make_shallow_minimax()),
        ("Minimax d2", MinimaxAgent(2, ev)),
        ("Minimax d3", MinimaxAgent(3, ev)),
        ("Minimax d4", MinimaxAgent(4, ev)),
        ("Alpha-Beta d2", AlphaBetaAgent(2, ev)),
        ("Alpha-Beta d4", AlphaBetaAgent(4, ev)),
        ("Alpha-Beta d6", AlphaBetaAgent(6, ev)),
        ("Alpha-Beta d4, no ordering", AlphaBetaAgent(4, ev, ordering=False)),
        ("Final agent: Alpha-Beta d4 + endgame search", make_alphabeta(4)),
    ]
    if cfg["quick"]:
        contenders = [c for c in contenders if "d6" not in c[0] and "Minimax d4" not in c[0]]
    print(f"  {len(positions)} positions")
    rows = []
    for name, agent in contenders:
        agent.reset_stats()
        for _, _, board, player in positions:
            agent(board, player)
        h = list(agent.history)          # timing pass only (the memory pass adds more)
        times, nodes = [x["time"] for x in h], [x["nodes"] for x in h]
        peaks = []
        tracemalloc.start()
        for _, _, board, player in positions:
            tracemalloc.reset_peak()
            base = tracemalloc.get_traced_memory()[0]
            agent(board, player)
            peaks.append((tracemalloc.get_traced_memory()[1] - base) / 1024)
        tracemalloc.stop()
        row = {"agent": name, "positions": len(h),
               "mean_nodes": round(statistics.mean(nodes)),
               "median_nodes": round(statistics.median(nodes)), "max_nodes": max(nodes),
               "mean_time_s": round(statistics.mean(times), 4),
               "median_time_s": round(statistics.median(times), 4),
               "max_time_s": round(max(times), 3),
               "us_per_node": round(1e6 * sum(times) / sum(nodes)),
               "max_depth": max(x["max_depth"] for x in h),
               "mean_peak_kb": round(statistics.mean(peaks), 1),
               "max_peak_kb": round(max(peaks), 1)}
        rows.append(row)
        print(f"  {name}: {row['mean_nodes']} nodes, {row['mean_time_s']}s, "
              f"{row['mean_peak_kb']} KB", flush=True)
        write_csv(os.path.join(out_dir, "benchmark.csv"), rows)
    return "\n".join([
        "## Benchmark: cost per move (one search at a time)\n",
        f"{len(positions)} fixed positions (every 2nd move of Alpha-Beta depth "
        f"{cfg['main_depth']} in {2 * cfg['bench_openings']} games against the baseline), "
        "searched by every agent in one process. Memory = peak Python memory "
        "allocated during one search.\n",
        md_table(["Agent", "Mean nodes", "Max nodes", "Mean time (s)", "Max time (s)",
                  "Max depth", "Mean peak memory (KB)", "Max peak memory (KB)"],
                 [[r["agent"], r["mean_nodes"], r["max_nodes"], f"{r['mean_time_s']:.4f}",
                   f"{r['max_time_s']:.3f}", r["max_depth"], r["mean_peak_kb"],
                   r["max_peak_kb"]] for r in rows]), ""])


# ==================================================================
# 6. Failure cases
# ==================================================================
#   Case 1 - horizon effect: Alpha-Beta depth 2 picks a move that looks
#            fine 2 plies ahead, but a depth-6 search shows it is bad.
#   Case 2 - endgame misjudgement: with 10 empty squares, the heuristic
#            depth-4 move is compared with the exact best move.

def sq(move):
    """(row, col) 0-based -> 'r,c' 1-based, as in the game interfaces."""
    return "pass" if move is None else f"{move[0] + 1},{move[1] + 1}"


def board_text(board, marks=None):
    marks = marks or {}
    lines = ["    1 2 3 4 5 6 7 8"]
    for r in range(SIZE):
        cells = ["B" if v == 1 else "W" if v == 2 else marks.get((r, c), ".")
                 for c, v in enumerate(board[r])]
        lines.append(f"{r + 1} | " + " ".join(cells))
    return "\n".join(lines)


def val_text(v):
    if abs(v) >= TERMINAL_WEIGHT:
        n = int(abs(v) // TERMINAL_WEIGHT)
        return f"a {'won' if v > 0 else 'lost'} game ({'+' if v > 0 else '-'}{n} discs)"
    return f"{v:+.0f}"


def pv_search(board, to_move, depth, alpha, beta, root, evaluate):
    """Alpha-Beta that also returns the principal variation (best line)."""
    if depth == 0:
        if is_terminal(board):
            return terminal_utility(board, root), []
        return evaluate(board, root), []
    moves = order_moves(moves_with_flips(board, to_move))
    if not moves:
        if not has_legal_move(board, 3 - to_move):
            return terminal_utility(board, root), []
        v, line = pv_search(board, 3 - to_move, depth - 1, alpha, beta, root, evaluate)
        return v, [(to_move, None)] + line
    best_line = []
    maximise = to_move == root
    value = -math.inf if maximise else math.inf
    for move, flips in moves:
        v, line = pv_search(apply_move(board, move, flips, to_move), 3 - to_move,
                            depth - 1, alpha, beta, root, evaluate)
        if (v > value) if maximise else (v < value):
            value, best_line = v, [(to_move, move)] + line
        if maximise:
            alpha = max(alpha, value)
        else:
            beta = min(beta, value)
        if alpha >= beta:
            break
    return value, best_line


def line_text(line):
    return " -> ".join(f"{'B' if p == 1 else 'W'} {sq(m)}" for p, m in line)


def _horizon_job(item):
    seed, ply, board, player = item
    ev = HeuristicEvaluator()
    m2, v2 = AlphaBetaAgent(2, ev).choose(board, player)
    m6, v6 = AlphaBetaAgent(6, ev).choose(board, player)
    flips = dict(moves_with_flips(board, player))[m2]
    v6_of_m2, _ = pv_search(apply_move(board, m2, flips, player), 3 - player, 5,
                            -math.inf, math.inf, player, ev)
    return {"opening_seed": seed, "ply": ply, "player": player,
            "empties": count_empties(board), "d2_move": sq(m2), "d2_value": round(v2, 1),
            "d6_move": sq(m6), "d6_value": round(v6, 1),
            "d6_value_of_d2_move": round(v6_of_m2, 1),
            "overestimate": round(v2 - v6_of_m2, 1),
            "_board": board, "_m2": m2, "_m6": m6, "_v2": v2, "_v6": v6, "_v6m2": v6_of_m2}


def exact_values(board, player):
    """Exact final disc difference (player's view) of every legal move."""
    solver = AlphaBetaAgent(EXACT_DEPTH, HeuristicEvaluator())
    return {move: solver._alphabeta(apply_move(board, move, flips, player), 3 - player,
                                    EXACT_DEPTH - 1, -math.inf, math.inf, player, 1)
            // TERMINAL_WEIGHT
            for move, flips in order_moves(moves_with_flips(board, player))}


def _endgame_job(item):
    seed, ply, board, player = item
    plain = AlphaBetaAgent(4, HeuristicEvaluator())       # heuristic only
    m4, v4 = plain.choose(board, player)
    m_fx, _ = make_alphabeta(4).choose(board, player)     # final agent (endgame search on)
    vals = exact_values(board, player)
    best = max(vals.values())
    best_moves = sorted(m for m, v in vals.items() if v == best)
    search = {move: plain._alphabeta(apply_move(board, move, flips, player), 3 - player,
                                     3, -math.inf, math.inf, player, 1)
              for move, flips in moves_with_flips(board, player)}
    return {"opening_seed": seed, "ply": ply, "player": player,
            "empties": count_empties(board), "d4_move": sq(m4), "d4_value": round(v4, 1),
            "d4_move_exact": vals[m4], "best_exact": best,
            "best_moves": " ".join(sq(m) for m in best_moves),
            "discs_lost": best - vals[m4], "win_to_loss": best > 0 and vals[m4] < 0,
            "final_agent_move": sq(m_fx), "final_agent_discs_lost": best - vals[m_fx],
            "_board": board, "_m4": m4, "_best": best_moves[0], "_vals": vals,
            "_search": search}


def part_failures(cfg, out_dir):
    examples = {}
    with ProcessPoolExecutor(max_workers=cfg["workers"]) as pool:
        # ---- Case 1: horizon effect
        print("  case 1: horizon effect...", flush=True)
        positions = collect_positions(AB(2), cfg["horizon_openings"],
                                      lambda b: count_empties(b) > 12, every=3)
        rows = list(pool.map(_horizon_job, positions))
        write_csv(os.path.join(out_dir, "failures_horizon.csv"),
                  [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows])
        differ = [r for r in rows if r["_m2"] != r["_m6"]]
        fails = [r for r in differ if r["overestimate"] >= HORIZON_THRESHOLD]
        md = ["## Failure cases\n", "### Case 1: Horizon effect (Alpha-Beta depth 2)\n",
              f"{len(rows)} positions (every third move of Alpha-Beta depth 2 with more than "
              f"12 empty squares, {2 * cfg['horizon_openings']} games against the baseline), "
              "each also searched at depth 6 with the same evaluation.\n",
              f"- Depth 2 and depth 6 chose different moves in {len(differ)} positions "
              f"({100 * len(differ) / len(rows):.0f}%).",
              f"- In {len(fails)} positions ({100 * len(fails) / len(rows):.0f}%) depth 6 "
              f"valued the depth-2 move at least {HORIZON_THRESHOLD} points below what "
              "depth 2 expected.\n"]
        examples["horizon"] = {"positions": len(rows), "games": 2 * cfg["horizon_openings"],
                               "differ": len(differ), "failures": len(fails),
                               "threshold": HORIZON_THRESHOLD}
        if fails:
            w = max(fails, key=lambda r: r["overestimate"])
            board, player, ev = w["_board"], w["player"], HeuristicEvaluator()
            after = apply_move(board, w["_m2"], dict(moves_with_flips(board, player))[w["_m2"]],
                               player)
            _, line2 = pv_search(after, 3 - player, 1, -math.inf, math.inf, player, ev)
            _, line6 = pv_search(after, 3 - player, 5, -math.inf, math.inf, player, ev)
            me = "Black" if player == 1 else "White"
            md += [f"Example: opening seed {w['opening_seed']}, ply {w['ply']}, {me} to move, "
                   f"{w['empties']} empty squares (a = depth-2 move, b = depth-6 move).\n",
                   "```", board_text(board, {w["_m2"]: "a", w["_m6"]: "b"}), "```\n",
                   f"- Depth 2 plays {w['d2_move']}, valued {val_text(w['_v2'])}; expected "
                   f"line {me[0]} {w['d2_move']} -> {line_text(line2) or '(end)'}.",
                   f"- Depth 6 values that move at {val_text(w['_v6m2'])}; line "
                   f"{me[0]} {w['d2_move']} -> {line_text(line6)}.",
                   f"- Depth 6 plays {w['d6_move']} instead, valued {val_text(w['_v6'])}.\n"]
            examples["horizon"].update({
                "opening_seed": w["opening_seed"], "ply": w["ply"], "player": player,
                "empties": w["empties"], "board": board, "d2_move": list(w["_m2"]),
                "d6_move": list(w["_m6"]), "d2_value": w["_v2"],
                "d6_value_of_d2_move": w["_v6m2"], "d6_value": w["_v6"],
                "line2": [[p, list(m) if m else None] for p, m in line2],
                "line6": [[p, list(m) if m else None] for p, m in line6]})

        # ---- Case 2: endgame misjudgement
        print("  case 2: endgame misjudgement...", flush=True)
        positions = collect_positions(AB(4), cfg["endgame_openings"],
                                      lambda b: count_empties(b) == ENDGAME_EMPTIES)
        rows = list(pool.map(_endgame_job, positions))
    write_csv(os.path.join(out_dir, "failures_endgame.csv"),
              [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows])
    n = max(1, len(rows))
    wrong = [r for r in rows if r["discs_lost"] > 0]
    to_loss = [r for r in rows if r["win_to_loss"]]
    lost = sum(r["discs_lost"] for r in rows)
    lost_final = sum(r["final_agent_discs_lost"] for r in rows)
    md += [f"### Case 2: Endgame misjudgement (heuristic Alpha-Beta depth 4, "
           f"{ENDGAME_EMPTIES} empty squares)\n",
           f"{len(rows)} positions with exactly {ENDGAME_EMPTIES} empty squares "
           f"({2 * cfg['endgame_openings']} games against the baseline), each solved exactly.\n",
           f"- The heuristic move was not the best in {len(wrong)} positions "
           f"({100 * len(wrong) / n:.0f}%); {len(to_loss)} turned a win into a loss.",
           f"- Discs given away in total: {lost} by the heuristic search, {lost_final} by "
           f"the final agent (exact endgame search at {ENDGAME_EMPTIES} or fewer empty "
           "squares).\n"]
    examples["endgame"] = {"positions": len(rows), "games": 2 * cfg["endgame_openings"],
                           "wrong": len(wrong), "win_to_loss": len(to_loss),
                           "total_lost": lost, "total_lost_final_agent": lost_final,
                           "avg_lost_when_wrong": lost / len(wrong) if wrong else 0}
    if wrong:
        w = max(wrong, key=lambda r: (r["win_to_loss"], r["discs_lost"]))
        board, player, m4, mb = w["_board"], w["player"], w["_m4"], w["_best"]
        md += [f"Example: opening seed {w['opening_seed']}, ply {w['ply']}, "
               f"{'Black' if player == 1 else 'White'} to move (a = heuristic move, "
               "b = best move).\n",
               "```", board_text(board, {m4: "a", mb: "b"}), "```\n",
               md_table(["Move", "Depth-4 search value", "Exact final disc difference"],
                        [[sq(m) + (" (heuristic)" if m == m4 else " (best)" if m == mb else ""),
                          val_text(w["_search"][m]), f"{w['_vals'][m]:+d}"]
                         for m in sorted(w["_vals"], key=lambda m: -w["_vals"][m])]), ""]
        examples["endgame"].update({
            "opening_seed": w["opening_seed"], "ply": w["ply"], "player": player,
            "board": board, "agent_move": list(m4), "best_move": list(mb),
            "moves": [{"move": list(m), "search_value": w["_search"][m],
                       "exact": w["_vals"][m]} for m in w["_vals"]]})
    with open(os.path.join(out_dir, "failures_examples.json"), "w") as f:
        json.dump(examples, f, indent=1)
    return "\n".join(md)


# ==================================================================
# 7. Environment record and main
# ==================================================================

def total_ram_gb():
    try:
        if sys.platform == "win32":
            import ctypes

            class MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong),
                            ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong),
                            ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong),
                            ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            m = MS(); m.dwLength = ctypes.sizeof(MS)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return round(m.ullTotalPhys / 2**30, 1)
        return round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30, 1)
    except Exception:
        return None


def cpu_name():
    if sys.platform == "win32":
        try:
            import winreg
            k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                               r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
            return winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
        except OSError:
            pass
    return platform.processor() or platform.machine()


PARTS = {"tune": part_tune, "e1": part_e1, "e2": part_e2, "e3": part_e3, "e4": part_e4,
         "benchmark": part_benchmark, "failures": part_failures}


def main():
    p = argparse.ArgumentParser(description="Run the Othello experiments.")
    p.add_argument("which", nargs="*", default=["all"], help="all, or any of " + " ".join(PARTS))
    p.add_argument("--games", type=int, default=100, help="games per matchup (even)")
    p.add_argument("--workers", type=int, default=os.cpu_count(), help="parallel processes")
    p.add_argument("--out", default="results", help="output folder")
    p.add_argument("--quick", action="store_true", help="tiny settings to check everything runs")
    args = p.parse_args()
    which = list(PARTS) if "all" in args.which else [w.lower() for w in args.which]
    for w in which:
        if w not in PARTS:
            p.error(f"unknown part {w!r}")
    if args.games % 2:
        p.error("--games must be even (each opening is played with both colours)")

    cfg = {"games": args.games, "workers": args.workers, "quick": args.quick,
           "main_depth": 4, "tune_depth": 4, "e2_games": 10, "e2_depths": [2, 3, 4],
           "e3_depths": [2, 4, 6], "bench_openings": 3, "horizon_openings": 10,
           "endgame_openings": 30}
    if args.quick:
        cfg.update(games=4, main_depth=2, tune_depth=2, e2_games=2, e2_depths=[2, 3],
                   e3_depths=[2, 3], bench_openings=1, horizon_openings=1, endgame_openings=2)
    os.makedirs(args.out, exist_ok=True)

    env_path = os.path.join(args.out, "environment.json")
    env = {}
    if os.path.exists(env_path):
        with open(env_path) as f:
            env = json.load(f)
    env.update({
        "python": platform.python_version(), "implementation": platform.python_implementation(),
        "os": platform.platform(), "cpu": cpu_name(), "logical_cores": os.cpu_count(),
        "ram_gb": total_ram_gb(), "libraries": "Python standard library only",
        "config": cfg, "opening_random_moves": OPENING_MOVES,
        "experiment_seeds": f"0..{cfg['games'] // 2 - 1}, each with both colours",
        "tuning_seeds": f"{TUNING_FIRST_SEED}..{TUNING_FIRST_SEED + cfg['games'] // 2 - 1}",
        "random_agent_seeds": "10000 + 2*seed (+1 when A is White); 20000 + ... for B",
        "evaluation_weights": agents.DEFAULT_WEIGHTS,
        "first_guess_weights": agents.FIRST_GUESS_WEIGHTS,
        "x_square_penalty": agents.X_PENALTY, "c_square_penalty": agents.C_PENALTY,
        "edge_bonus": agents.EDGE_BONUS, "terminal_weight": TERMINAL_WEIGHT,
        "endgame_empties": ENDGAME_EMPTIES})
    env.setdefault("runs", {})

    t0 = time.perf_counter()
    for w in which:
        print(f"{w}:", flush=True)
        t = time.perf_counter()
        md = PARTS[w](cfg, args.out)
        wall = round(time.perf_counter() - t, 1)
        env["runs"][w] = {"finished": datetime.now().isoformat(timespec="seconds"),
                          "wall_time_s": wall}
        with open(os.path.join(args.out, f"{w}.md"), "w", encoding="utf-8") as f:
            f.write(md + f"\n_Finished {env['runs'][w]['finished']}, {wall}s, "
                         f"{cfg['workers']} worker processes._\n")
        with open(env_path, "w") as f:
            json.dump(env, f, indent=2)
        # summary.md = every part's section found so far, in a fixed order
        parts = ["# Othello AI: results\n\nWin rate counts a draw as half a win. Numbers are "
                 "from agent A's point of view. Times inside a matchup table are measured "
                 "while games run in parallel; the benchmark gives clean times.\n"]
        for name in PARTS:
            path = os.path.join(args.out, f"{name}.md")
            if os.path.exists(path):
                with open(path, encoding="utf-8") as f:
                    parts.append(f.read())
        with open(os.path.join(args.out, "summary.md"), "w", encoding="utf-8") as f:
            f.write("\n".join(parts))
    print(f"Done in {time.perf_counter() - t0:.0f}s. Results in {args.out}/")


if __name__ == "__main__":
    main()
