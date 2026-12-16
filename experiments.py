# experiments.py
# ------------------------------------------------------------------
# Runs experiments E1-E4 from the proposal and writes CSV results.
#
#   python experiments.py all              # everything (depth 6 takes a while)
#   python experiments.py e1 e4            # only some experiments
#   python experiments.py all --quick      # tiny smoke test, ~1 minute
#   python experiments.py e3 --games 50 --workers 4
#
# Output folder (default: results/):
#   eN_games.csv     one row per game         (E1, E3, E4)
#   eN_summary.csv   one row per matchup      (E1, E3, E4)
#   e2_positions.csv one row per position     (E2)
#   e2_summary.csv   one row per depth        (E2)
#   eN.md            that experiment's summary table(s)
#   summary.md       all eN.md sections together, ready to paste into the report
#   eN_metadata.json seeds, depths, weights, Python version... (reproducibility)
#
# Every matchup plays n_games: n/2 opening seeds, each played once with
# agent A as Black and once as White. Opening seed k always gives the same
# 4 random opening moves, so all results are repeatable.
# ------------------------------------------------------------------
import argparse
import csv
import json
import os
import platform
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime

import agents
from agents import MinimaxAgent, AlphaBetaAgent, HeuristicEvaluator
from runner import (OPENING_MOVES, build_agent, play_match, run_matchup,
                    spec_name, summarise)

RANDOM = {"kind": "random"}
SHALLOW = {"kind": "shallow_minimax", "depth": 2}


def AB(depth, disabled=(), ordering=True):
    spec = {"kind": "alphabeta", "depth": depth}
    if disabled:
        spec["disabled"] = list(disabled)
    if not ordering:
        spec["ordering"] = False
    return spec


# ==================================================================
# Output helpers
# ==================================================================

def write_csv(path, rows):
    if not rows:
        return
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


MATCHUP_COLUMNS = [
    ("A", "agent_a", "{}"), ("B", "agent_b", "{}"), ("Games", "games", "{}"),
    ("W-L-D", None, None), ("Win rate", "win_rate", "{:.0%}"),
    ("Avg disc diff", "avg_diff", "{:+.1f}"),
    ("A nodes/move", "a_nodes_per_move", "{:.0f}"),
    ("A time/move (s)", "a_time_per_move", "{:.4f}"),
    ("A max move time (s)", "a_max_move_time", "{:.2f}"),
    ("A max depth", "a_max_depth", "{}"),
]


def matchup_table(summaries):
    head = "| " + " | ".join(c[0] for c in MATCHUP_COLUMNS) + " |"
    sep = "|" + "---|" * len(MATCHUP_COLUMNS)
    lines = [head, sep]
    for s in summaries:
        cells = []
        for _, key, fmt in MATCHUP_COLUMNS:
            if key is None:
                cells.append(f"{s['wins']}-{s['losses']}-{s['draws']}")
            else:
                cells.append(fmt.format(s[key]))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def run_matchups(name, pairs, n_games, workers, out_dir, report):
    """Play each (A, B) pair, save per-game and summary CSVs."""
    all_rows, summaries = [], []
    for spec_a, spec_b in pairs:
        t = time.perf_counter()
        print(f"  {spec_name(spec_a)} vs {spec_name(spec_b)} ({n_games} games)...",
              end=" ", flush=True)
        rows = run_matchup(spec_a, spec_b, n_games, workers=workers)
        s = summarise(rows)
        s["wall_time_s"] = round(time.perf_counter() - t, 1)
        print(f"{s['wins']}-{s['losses']}-{s['draws']}, avg diff {s['avg_diff']:+.1f}, "
              f"{s['a_nodes_per_move']:.0f} nodes/move [{s['wall_time_s']}s]", flush=True)
        for r in rows:
            r["experiment"] = name
        all_rows += rows
        summaries.append(s)
        # save after every matchup so a long run keeps partial results
        write_csv(os.path.join(out_dir, f"{name}_games.csv"), all_rows)
        write_csv(os.path.join(out_dir, f"{name}_summary.csv"), summaries)
    report.append(matchup_table(summaries))
    return summaries


# ==================================================================
# E1 - baseline comparison
# ==================================================================

def e1(cfg, out_dir, report):
    print("E1: baseline comparison")
    report.append("## E1: Baseline comparison\n")
    d = cfg["e1_depth"]
    run_matchups("e1", [(AB(d), RANDOM), (AB(d), SHALLOW), (SHALLOW, RANDOM)],
                 cfg["games"], cfg["workers"], out_dir, report)


# ==================================================================
# E2 - pruning effect: Minimax vs Alpha-Beta on the SAME positions
# ==================================================================

def _e2_game(args):
    """Play AB-dN vs the shallow baseline. At every AB move, also search the
    same position with Minimax-dN and Alpha-Beta without move ordering."""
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
        rows.append({
            "depth": depth, "opening_seed": seed,
            "ab_colour": "black" if ab_is_black else "white", "ply": ply,
            "ab_move": move, "mm_move": mm_move, "ab_noorder_move": pl_move,
            "same_move": move == mm_move == pl_move,
            "same_value": h_ab["value"] == mm_val == pl_val,
            "mm_nodes": h_mm["nodes"], "ab_noorder_nodes": h_pl["nodes"],
            "ab_nodes": h_ab["nodes"],
            "mm_time": h_mm["time"], "ab_noorder_time": h_pl["time"],
            "ab_time": h_ab["time"],
            "mm_max_depth": h_mm["max_depth"], "ab_max_depth": h_ab["max_depth"],
        })

    opp = build_agent(SHALLOW)
    if ab_is_black:
        play_match(ab, opp, seed=seed, on_move=inspect)
    else:
        play_match(opp, ab, seed=seed, on_move=inspect)
    return rows


def e2(cfg, out_dir, report):
    print("E2: pruning effect (Minimax vs Alpha-Beta at the same depth)")
    report.append("## E2: Pruning effect\n")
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
        s = {"depth": depth, "positions": len(rows),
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
              f"{s['saved_ordered_pct']:.1f}% nodes saved [{s['wall_time_s']}s]",
              flush=True)
        all_rows += rows
        summary.append(s)
        write_csv(os.path.join(out_dir, "e2_positions.csv"), all_rows)
        write_csv(os.path.join(out_dir, "e2_summary.csv"), summary)

    report.append("| Depth | Positions | Identical moves | Identical values | "
                  "Minimax nodes/move | AB (no ordering) nodes/move | "
                  "AB (ordered) nodes/move | Saved, no ordering | Saved, ordered | "
                  "Minimax time/move (s) | AB time/move (s) |")
    report.append("|" + "---|" * 11)
    for s in summary:
        report.append(
            f"| {s['depth']} | {s['positions']} | {s['identical_moves']} | "
            f"{s['identical_values']} | {s['mm_nodes_per_move']:.0f} | "
            f"{s['ab_noorder_nodes_per_move']:.0f} | {s['ab_nodes_per_move']:.0f} | "
            f"{s['saved_noorder_pct']:.1f}% | {s['saved_ordered_pct']:.1f}% | "
            f"{s['mm_time_per_move']:.4f} | {s['ab_time_per_move']:.4f} |")


# ==================================================================
# E3 - effect of depth
# ==================================================================

def e3(cfg, out_dir, report):
    print("E3: effect of depth")
    report.append("## E3: Effect of depth\n")
    depths = cfg["e3_depths"]
    pairs = [(AB(d), SHALLOW) for d in depths]                      # common opponent
    pairs += [(AB(hi), AB(lo)) for lo, hi in zip(depths, depths[1:])]  # head to head
    run_matchups("e3", pairs, cfg["games"], cfg["workers"], out_dir, report)


# ==================================================================
# E4 - evaluation features (remove one at a time)
# ==================================================================

def e4(cfg, out_dir, report):
    print("E4: evaluation features (one removed at a time)")
    report.append("## E4: Evaluation features\n")
    d = cfg["e4_depth"]
    feats = HeuristicEvaluator.FEATURES
    pairs = [(AB(d), SHALLOW)] + [(AB(d, [f]), SHALLOW) for f in feats]
    pairs += [(AB(d, [f]), AB(d)) for f in feats]
    run_matchups("e4", pairs, cfg["games"], cfg["workers"], out_dir, report)


# ==================================================================
# Main
# ==================================================================

EXPERIMENTS = {"e1": e1, "e2": e2, "e3": e3, "e4": e4}


def main():
    p = argparse.ArgumentParser(description="Run Othello experiments E1-E4.")
    p.add_argument("which", nargs="*", default=["all"],
                   help="all, or any of e1 e2 e3 e4")
    p.add_argument("--games", type=int, default=100,
                   help="games per matchup in E1/E3/E4 (even, default 100)")
    p.add_argument("--e2-games", type=int, default=10,
                   help="games per depth in E2 (Minimax is slow, default 10)")
    p.add_argument("--workers", type=int, default=os.cpu_count(),
                   help="parallel processes (default: all CPU cores)")
    p.add_argument("--out", default="results", help="output folder")
    p.add_argument("--quick", action="store_true",
                   help="tiny settings to check everything runs")
    args = p.parse_args()

    which = list(EXPERIMENTS) if "all" in args.which else [w.lower() for w in args.which]
    for w in which:
        if w not in EXPERIMENTS:
            p.error(f"unknown experiment {w!r}")

    cfg = {"games": args.games, "e2_games": args.e2_games, "workers": args.workers,
           "e1_depth": 4, "e2_depths": [2, 3, 4], "e3_depths": [2, 4, 6],
           "e4_depth": 4}
    if args.quick:
        cfg.update(games=4, e2_games=2, e2_depths=[2, 3], e3_depths=[2, 3],
                   e1_depth=2, e4_depth=2)
    for k in ("games", "e2_games"):
        if cfg[k] % 2:
            p.error(f"--{k.replace('_', '-')} must be even")

    os.makedirs(args.out, exist_ok=True)
    meta = {
        "started": datetime.now().isoformat(timespec="seconds"),
        "experiments": which, "config": cfg,
        "python": sys.version, "platform": platform.platform(),
        "libraries": "Python standard library only",
        "opening_random_moves": OPENING_MOVES,
        "opening_seeds": "0 .. games/2 - 1, each played with both colours",
        "evaluation_weights": agents.DEFAULT_WEIGHTS,
        "first_guess_weights_before_tuning": agents.FIRST_GUESS_WEIGHTS,
        "x_square_penalty": agents.X_PENALTY, "c_square_penalty": agents.C_PENALTY,
        "edge_bonus": agents.EDGE_BONUS, "terminal_weight": agents.TERMINAL_WEIGHT,
        "shallow_minimax": "Minimax depth 2, disc-difference evaluation",
        "move_ordering": "static square table, corners first",
    }

    header = ("# Othello experiment results\n\n"
              "Win rate counts a draw as half a win. All numbers are from agent A's "
              "point of view. Time per move is measured while games run in "
              "parallel, so compare times within one experiment only.\n")
    t0 = time.perf_counter()
    for w in which:
        report = []
        EXPERIMENTS[w](cfg, args.out, report)
        report.append(f"\n_Run {datetime.now().isoformat(timespec='seconds')}, "
                      f"Python {platform.python_version()}, "
                      f"{cfg['workers']} worker processes._\n")
        with open(os.path.join(args.out, f"{w}.md"), "w") as f:
            f.write("\n".join(report) + "\n")
        # summary.md = every experiment section found so far, so running
        # experiments separately still gives one combined file
        parts = [header]
        for name in EXPERIMENTS:
            path = os.path.join(args.out, f"{name}.md")
            if os.path.exists(path):
                with open(path) as f:
                    parts.append(f.read())
        with open(os.path.join(args.out, "summary.md"), "w") as f:
            f.write("\n".join(parts))
        with open(os.path.join(args.out, f"{w}_metadata.json"), "w") as f:
            json.dump(meta, f, indent=2)
    meta["total_wall_time_s"] = round(time.perf_counter() - t0, 1)
    print(f"Done in {meta['total_wall_time_s']}s. Results in {args.out}/")


if __name__ == "__main__":
    main()
