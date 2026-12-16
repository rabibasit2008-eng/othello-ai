# tune.py
# ------------------------------------------------------------------
# Experimental tuning of the evaluation weights (done BEFORE E1-E4).
#
# Method (one round of coordinate search):
#   1. For each feature, try its weight x0.5 and x2, all other weights fixed.
#   2. Each candidate plays the current weights head to head:
#      Alpha-Beta depth 4 vs Alpha-Beta depth 4, 100 games, colours swapped.
#   3. Changes that win clearly (win rate >= 55%) are combined, and the
#      combination is checked against the starting weights the same way.
#
# Tuning uses opening seeds 1000+, the experiments use seeds 0-49, so the
# weights are not tuned on the same openings they are tested on.
#
#   python tune.py              (about 15-20 minutes on 8 cores)
#   python tune.py --depth 2    (fast check)
# ------------------------------------------------------------------
import argparse
import os

import agents
from experiments import write_csv
from runner import run_matchup, summarise

TUNING_FIRST_SEED = 1000
THRESHOLD = 0.55


def ab(depth, weights):
    return {"kind": "alphabeta", "depth": depth, "weights": weights}


def play(candidate, base, depth, games, workers):
    s = summarise(run_matchup(ab(depth, candidate), ab(depth, base), games,
                              first_seed=TUNING_FIRST_SEED, workers=workers))
    return s


def fmt(w):
    return ", ".join(f"{k}={v:g}" for k, v in w.items())


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--depth", type=int, default=4)
    p.add_argument("--games", type=int, default=100)
    p.add_argument("--workers", type=int, default=os.cpu_count())
    p.add_argument("--out", default="results")
    args = p.parse_args()
    os.makedirs(args.out, exist_ok=True)

    base = dict(agents.FIRST_GUESS_WEIGHTS)
    rows, accepted = [], {}
    print(f"Base weights: {fmt(base)}  (depth {args.depth}, {args.games} games each)")

    for feat in agents.HeuristicEvaluator.FEATURES:
        best = None
        for factor in (0.5, 2.0):
            cand = dict(base)
            cand[feat] = base[feat] * factor
            s = play(cand, base, args.depth, args.games, args.workers)
            rows.append({"step": "single", "feature": feat, "factor": factor,
                         "weights": fmt(cand), "wins": s["wins"], "losses": s["losses"],
                         "draws": s["draws"], "win_rate": round(s["win_rate"], 3),
                         "avg_diff": round(s["avg_diff"], 2)})
            print(f"  {feat} x{factor:g}: {s['wins']}-{s['losses']}-{s['draws']} "
                  f"win rate {s['win_rate']:.0%}, avg diff {s['avg_diff']:+.1f}", flush=True)
            if s["win_rate"] >= THRESHOLD and (best is None or s["win_rate"] > best[1]):
                best = (factor, s["win_rate"])
        if best:
            accepted[feat] = base[feat] * best[0]
        write_csv(os.path.join(args.out, "tuning.csv"), rows)

    final = dict(base)
    final.update(accepted)
    lines = ["## Weight tuning\n",
             f"Alpha-Beta depth {args.depth}, {args.games} games per candidate against "
             f"the starting weights, opening seeds {TUNING_FIRST_SEED}+. "
             f"A change is kept when it reaches a {THRESHOLD:.0%} win rate.\n",
             "| Feature | Factor | Weights tried | W-L-D | Win rate | Avg disc diff |",
             "|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['feature']} | x{r['factor']:g} | {r['weights']} | "
                     f"{r['wins']}-{r['losses']}-{r['draws']} | {r['win_rate']:.0%} | "
                     f"{r['avg_diff']:+.1f} |")

    if accepted:
        s = play(final, base, args.depth, args.games, args.workers)
        rows.append({"step": "combined", "feature": "+".join(accepted), "factor": "",
                     "weights": fmt(final), "wins": s["wins"], "losses": s["losses"],
                     "draws": s["draws"], "win_rate": round(s["win_rate"], 3),
                     "avg_diff": round(s["avg_diff"], 2)})
        write_csv(os.path.join(args.out, "tuning.csv"), rows)
        print(f"Combined {fmt(final)}: {s['wins']}-{s['losses']}-{s['draws']} "
              f"win rate {s['win_rate']:.0%}, avg diff {s['avg_diff']:+.1f}")
        lines.append(f"\nCombined weights ({fmt(final)}) against the starting weights: "
                     f"{s['wins']}-{s['losses']}-{s['draws']}, win rate {s['win_rate']:.0%}, "
                     f"avg disc diff {s['avg_diff']:+.1f}.")
    else:
        lines.append("\nNo single change reached the threshold; the starting weights are kept.")
    print(f"Suggested weights: {fmt(final)}")
    lines.append(f"\nSuggested weights: {fmt(final)}\n")
    with open(os.path.join(args.out, "tuning.md"), "w") as f:
        f.write("\n".join(lines))


if __name__ == "__main__":
    main()
