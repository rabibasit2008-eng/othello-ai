# benchmark.py
# ------------------------------------------------------------------
# Clean temporal and spatial cost measurement.
#
# The experiments run 8 games in parallel, so their times per move depend
# on machine load. Here every agent searches the SAME fixed positions one
# at a time, in a single process, so times can be compared fairly.
#
#   python benchmark.py          (about 10 minutes)
#
# Positions: every 2nd move of Alpha-Beta depth 4 in 6 games against the
# shallow baseline (opening seeds 0-2, both colours).
# Writes results/benchmark.csv and results/benchmark.md.
# ------------------------------------------------------------------
import argparse
import os
import statistics

from agents import (MinimaxAgent, AlphaBetaAgent, HeuristicEvaluator,
                    make_shallow_minimax, make_alphabeta)
from runner import build_agent, play_match
from experiments import write_csv


def collect(n_openings=3, every=2):
    positions = []
    for seed in range(n_openings):
        for ab_black in (True, False):
            ab = build_agent({"kind": "alphabeta", "depth": 4})
            colour = 1 if ab_black else 2
            count = [0]

            def grab(board, player, move, ply):
                if player == colour:
                    if count[0] % every == 0:
                        positions.append(([r[:] for r in board], player))
                    count[0] += 1

            opp = build_agent({"kind": "shallow_minimax", "depth": 2})
            if ab_black:
                play_match(ab, opp, seed=seed, on_move=grab)
            else:
                play_match(opp, ab, seed=seed, on_move=grab)
    return positions


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", default="results")
    args = p.parse_args()
    os.makedirs(args.out, exist_ok=True)

    positions = collect()
    ev = HeuristicEvaluator()
    agents = [
        ("Shallow Minimax (d2, disc diff)", make_shallow_minimax()),
        ("Minimax d2", MinimaxAgent(2, ev)),
        ("Minimax d3", MinimaxAgent(3, ev)),
        ("Minimax d4", MinimaxAgent(4, ev)),
        ("Alpha-Beta d2", AlphaBetaAgent(2, ev)),
        ("Alpha-Beta d4", AlphaBetaAgent(4, ev)),
        ("Alpha-Beta d6", AlphaBetaAgent(6, ev)),
        ("Alpha-Beta d4, no ordering", AlphaBetaAgent(4, ev, ordering=False)),
        ("Final agent: Alpha-Beta d4 + endgame search", make_alphabeta(4)),
    ]
    print(f"{len(positions)} positions")
    rows = []
    for name, agent in agents:
        agent.reset_stats()
        for board, player in positions:
            agent(board, player)
        h = agent.history
        times = [x["time"] for x in h]
        nodes = [x["nodes"] for x in h]
        row = {"agent": name, "positions": len(h),
               "mean_nodes": round(statistics.mean(nodes)),
               "median_nodes": round(statistics.median(nodes)),
               "max_nodes": max(nodes),
               "mean_time_s": round(statistics.mean(times), 4),
               "median_time_s": round(statistics.median(times), 4),
               "max_time_s": round(max(times), 3),
               "us_per_node": round(1e6 * sum(times) / sum(nodes)),
               "max_depth": max(x["max_depth"] for x in h)}
        rows.append(row)
        print(row, flush=True)
        write_csv(os.path.join(args.out, "benchmark.csv"), rows)

    lines = ["## Benchmark: cost per move (one search at a time)\n",
             f"{len(positions)} fixed positions, searched by every agent in one process.\n",
             "| Agent | Mean nodes | Median nodes | Max nodes | Mean time (s) | "
             "Median time (s) | Max time (s) | Max recursion depth |",
             "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['agent']} | {r['mean_nodes']} | {r['median_nodes']} | "
                     f"{r['max_nodes']} | {r['mean_time_s']:.4f} | {r['median_time_s']:.4f} | "
                     f"{r['max_time_s']:.3f} | {r['max_depth']} |")
    with open(os.path.join(args.out, "benchmark.md"), "w") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
