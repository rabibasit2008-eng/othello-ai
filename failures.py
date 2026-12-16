# failures.py
# ------------------------------------------------------------------
# Failure analysis (proposal section 6). Finds and documents real
# positions where the agent goes wrong, from seeded games:
#
#   Case 1 - Horizon effect: Alpha-Beta at depth 2 picks a move that looks
#            fine 2 plies ahead, but a depth-6 search shows it loses
#            heavily just past the horizon (e.g. it gives away a corner).
#
#   Case 2 - Endgame misjudgement: with 10 empty squares left, the
#            heuristic agent (Alpha-Beta depth 4, mobility etc.) picks a
#            move, and an exact search to the end of the game shows a
#            different move was better - often turning a win into a loss.
#
#   python failures.py            (a few minutes on 8 cores)
#
# Writes results/failures.md and results/failures_*.csv.
# ------------------------------------------------------------------
import argparse
import math
import os
from concurrent.futures import ProcessPoolExecutor

from othello import SIZE, count_discs
from agents import (AlphaBetaAgent, HeuristicEvaluator, TERMINAL_WEIGHT, make_alphabeta,
                    apply_move, moves_with_flips, order_moves, is_terminal,
                    terminal_utility, has_legal_move)
from runner import build_agent, play_match
from experiments import write_csv

SHALLOW = {"kind": "shallow_minimax", "depth": 2}
ENDGAME_EMPTIES = 10
EXACT_DEPTH = 64          # deeper than any remaining game: search to the end
EXAMPLES = {}             # example positions, saved to failures_examples.json


# ==================================================================
# Helpers
# ==================================================================

def sq(move):
    """(row, col) 0-based -> 'r,c' 1-based, as typed in the console game."""
    return "pass" if move is None else f"{move[0] + 1},{move[1] + 1}"


def board_text(board, marks=None):
    """Board as text. marks: {(r, c): 'x'} drawn on empty squares."""
    marks = marks or {}
    lines = ["    1 2 3 4 5 6 7 8"]
    for r in range(SIZE):
        cells = []
        for c in range(SIZE):
            v = board[r][c]
            cells.append("B" if v == 1 else "W" if v == 2 else marks.get((r, c), "."))
        lines.append(f"{r + 1} | " + " ".join(cells))
    return "\n".join(lines)


def empties(board):
    return sum(row.count(0) for row in board)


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
    if to_move == root:
        value = -math.inf
        for move, flips in moves:
            v, line = pv_search(apply_move(board, move, flips, to_move), 3 - to_move,
                                depth - 1, alpha, beta, root, evaluate)
            if v > value:
                value, best_line = v, [(to_move, move)] + line
            alpha = max(alpha, value)
            if alpha >= beta:
                break
    else:
        value = math.inf
        for move, flips in moves:
            v, line = pv_search(apply_move(board, move, flips, to_move), 3 - to_move,
                                depth - 1, alpha, beta, root, evaluate)
            if v < value:
                value, best_line = v, [(to_move, move)] + line
            beta = min(beta, value)
            if alpha >= beta:
                break
    return value, best_line


def line_text(line):
    return " -> ".join(f"{'B' if p == 1 else 'W'} {sq(m)}" for p, m in line)


def collect_positions(spec, n_openings, condition, every=1):
    """Positions where the agent described by `spec` is to move, from games
    against the shallow baseline (both colours). condition(board) filters;
    every=k keeps one of every k of the agent's moves (to limit run time)."""
    out = []
    for seed in range(n_openings):
        for agent_black in (True, False):
            agent = build_agent(spec)
            colour = 1 if agent_black else 2

            def grab(board, player, move, ply):
                if player == colour and condition(board) and (ply // 2) % every == 0:
                    out.append((seed, ply, [r[:] for r in board], player))

            opp = build_agent(SHALLOW)
            play_match(agent, opp, seed=seed, on_move=grab) if agent_black \
                else play_match(opp, agent, seed=seed, on_move=grab)
    return out


# ==================================================================
# Case 1 - horizon effect
# ==================================================================

def val_text(v):
    """Search value in words: finished games are shown as a disc result."""
    if abs(v) >= TERMINAL_WEIGHT:
        n = int(abs(v) // TERMINAL_WEIGHT)
        return f"a {'won' if v > 0 else 'lost'} game ({'+' if v > 0 else '-'}{n} discs)"
    return f"{v:+.0f}"


def _horizon_job(item):
    seed, ply, board, player = item
    ev = HeuristicEvaluator()
    shallow = AlphaBetaAgent(2, ev)
    deep = AlphaBetaAgent(6, ev)
    m2, v2 = shallow.choose(board, player)
    m6, v6 = deep.choose(board, player)
    # value of the shallow agent's move according to the deep search
    flips = dict(moves_with_flips(board, player))[m2]
    v6_of_m2, _ = pv_search(apply_move(board, m2, flips, player), 3 - player, 5,
                            -math.inf, math.inf, player, ev)
    return {"opening_seed": seed, "ply": ply, "player": player,
            "empties": empties(board),
            "d2_move": sq(m2), "d2_value": round(v2, 1),
            "d6_move": sq(m6), "d6_value": round(v6, 1),
            "d6_value_of_d2_move": round(v6_of_m2, 1),
            # how much the shallow search over-rated its own move
            "overestimate": round(v2 - v6_of_m2, 1),
            # how much better the deep search's own choice is
            "d6_gain": round(v6 - v6_of_m2, 1),
            "_board": board, "_m2": m2, "_m6": m6, "_v2": v2, "_v6": v6,
            "_v6m2": v6_of_m2}


HORIZON_THRESHOLD = 500


def horizon_case(n_openings, workers, out_dir):
    positions = collect_positions({"kind": "alphabeta", "depth": 2}, n_openings,
                                  lambda b: empties(b) > 12, every=3)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(_horizon_job, positions))
    write_csv(os.path.join(out_dir, "failures_horizon.csv"),
              [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows])

    differ = [r for r in rows if r["_m2"] != r["_m6"]]
    # horizon failures: the shallow search over-rated its move by a lot, and
    # the deep search, seeing further, chose a different move
    failures = [r for r in differ if r["overestimate"] >= HORIZON_THRESHOLD]
    md = ["### Case 1: Horizon effect (Alpha-Beta depth 2)\n",
          f"Positions: {len(rows)} (every third move of Alpha-Beta depth 2, more than "
          f"12 empty squares, {2 * n_openings} games against the shallow baseline). "
          f"Each was also searched at depth 6 with the same evaluation.\n",
          f"- The depth-2 move differed from the depth-6 move in {len(differ)} positions "
          f"({100 * len(differ) / len(rows):.0f}%).",
          f"- In {len(failures)} positions ({100 * len(failures) / len(rows):.0f}%) the "
          f"moves differed and the depth-6 search valued the depth-2 move at least "
          f"{HORIZON_THRESHOLD} points below what the depth-2 search expected: the "
          f"shallow search walked into something it could not see.\n"]
    if not failures:
        md.append("No such position was found in this sample.\n")
        return md

    worst = max(failures, key=lambda r: r["overestimate"])
    board, player = worst["_board"], worst["player"]
    ev = HeuristicEvaluator()
    flips = dict(moves_with_flips(board, player))[worst["_m2"]]
    after = apply_move(board, worst["_m2"], flips, player)
    _, line2 = pv_search(after, 3 - player, 1, -math.inf, math.inf, player, ev)
    _, line6 = pv_search(after, 3 - player, 5, -math.inf, math.inf, player, ev)
    me = "Black" if player == 1 else "White"
    md += [f"Clearest example: opening seed {worst['opening_seed']}, ply {worst['ply']}, "
           f"{me} to move, {worst['empties']} empty squares. `a` = depth-2 move, "
           f"`b` = depth-6 move.\n",
           "```", board_text(board, {worst["_m2"]: "a", worst["_m6"]: "b"}), "```\n",
           f"- Depth 2 plays **{worst['d2_move']}**, valued at {val_text(worst['_v2'])}. "
           f"Expected line: {me[0]} {worst['d2_move']} -> {line_text(line2) or '(end)'}.",
           f"- Depth 6 values the same move at {val_text(worst['_v6m2'])}. "
           f"Line it sees: {me[0]} {worst['d2_move']} -> {line_text(line6)}.",
           f"- Depth 6 plays **{worst['d6_move']}** instead, valued at "
           f"{val_text(worst['_v6'])}.\n",
           "The reply that punishes the depth-2 move comes after ply 2, beyond its "
           "horizon, so the evaluation is applied to a position that still looks good.\n"]
    EXAMPLES["horizon"] = {
        "positions": len(rows), "games": 2 * n_openings, "differ": len(differ),
        "failures": len(failures), "threshold": HORIZON_THRESHOLD,
        "opening_seed": worst["opening_seed"], "ply": worst["ply"], "player": player,
        "empties": worst["empties"], "board": board,
        "d2_move": list(worst["_m2"]), "d6_move": list(worst["_m6"]),
        "d2_value": worst["_v2"], "d6_value_of_d2_move": worst["_v6m2"],
        "d6_value": worst["_v6"],
        "line2": [[pl, list(m) if m else None] for pl, m in line2],
        "line6": [[pl, list(m) if m else None] for pl, m in line6]}
    return md


# ==================================================================
# Case 2 - endgame misjudgement
# ==================================================================

def exact_values(board, player):
    """Exact final disc difference (player's view) of every legal move."""
    solver = AlphaBetaAgent(EXACT_DEPTH, HeuristicEvaluator())
    vals = {}
    for move, flips in order_moves(moves_with_flips(board, player)):
        v = solver._alphabeta(apply_move(board, move, flips, player), 3 - player,
                              EXACT_DEPTH - 1, -math.inf, math.inf, player, 1)
        vals[move] = v // TERMINAL_WEIGHT
    return vals


def search_values(agent, board, player):
    """The value the agent's search gives each root move (full window)."""
    vals = {}
    for move, flips in moves_with_flips(board, player):
        vals[move] = agent._alphabeta(apply_move(board, move, flips, player), 3 - player,
                                      agent.depth - 1, -math.inf, math.inf, player, 1)
    return vals


def _endgame_job(item):
    seed, ply, board, player = item
    agent = AlphaBetaAgent(4, HeuristicEvaluator())
    no_mob = AlphaBetaAgent(4, HeuristicEvaluator(disabled=["mobility"]))
    m4, v4 = agent.choose(board, player)
    m_nm, _ = no_mob.choose(board, player)
    fixed = make_alphabeta(4)                 # same agent with exact endgame search on
    m_fx, _ = fixed.choose(board, player)
    vals = exact_values(board, player)
    best = max(vals.values())
    best_moves = [m for m, v in vals.items() if v == best]
    return {"opening_seed": seed, "ply": ply, "player": player,
            "empties": empties(board), "d4_move": sq(m4), "d4_value": round(v4, 1),
            "d4_move_exact": vals[m4], "best_exact": best,
            "best_moves": " ".join(sq(m) for m in sorted(best_moves)),
            "discs_lost": best - vals[m4],
            "win_to_loss": best > 0 and vals[m4] < 0,
            "no_mobility_move": sq(m_nm), "no_mobility_discs_lost": best - vals[m_nm],
            "with_endgame_search_move": sq(m_fx),
            "with_endgame_search_discs_lost": best - vals[m_fx],
            "_board": board, "_m4": m4, "_best": min(best_moves), "_vals": vals,
            "_search": search_values(agent, board, player)}


def endgame_case(n_openings, workers, out_dir):
    positions = collect_positions({"kind": "alphabeta", "depth": 4}, n_openings,
                                  lambda b: empties(b) == ENDGAME_EMPTIES)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(_endgame_job, positions))
    write_csv(os.path.join(out_dir, "failures_endgame.csv"),
              [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows])

    n = max(1, len(rows))
    wrong = [r for r in rows if r["discs_lost"] > 0]
    flips_result = [r for r in rows if r["win_to_loss"]]
    wrong_nm = [r for r in rows if r["no_mobility_discs_lost"] > 0]
    md = ["### Case 2: Endgame misjudgement (Alpha-Beta depth 4, "
          f"{ENDGAME_EMPTIES} empty squares)\n",
          f"Positions: {len(rows)} with exactly {ENDGAME_EMPTIES} empty squares and "
          f"Alpha-Beta depth 4 to move ({2 * n_openings} games against the shallow "
          f"baseline). Each was solved exactly by searching to the end of the game.\n",
          f"- The agent's move was not the best in {len(wrong)} positions "
          f"({100 * len(wrong) / n:.0f}%), costing "
          f"{sum(r['discs_lost'] for r in wrong) / max(1, len(wrong)):.1f} discs on "
          f"average when wrong. {len(flips_result)} of these turned a win into a loss.",
          f"- Total discs given away: {sum(r['discs_lost'] for r in rows)} with the full "
          f"evaluation, {sum(r['no_mobility_discs_lost'] for r in rows)} with mobility "
          f"switched off ({len(wrong_nm)} wrong positions), and "
          f"{sum(r['with_endgame_search_discs_lost'] for r in rows)} with the exact "
          f"endgame search that the final agent uses at {ENDGAME_EMPTIES} or fewer "
          f"empty squares.\n"]
    if not wrong:
        md.append("No misjudged position was found in this sample.\n")
        return md

    worst = max(wrong, key=lambda r: (r["win_to_loss"], r["discs_lost"]))
    board, player, m4, mb = worst["_board"], worst["player"], worst["_m4"], worst["_best"]
    me = "Black" if player == 1 else "White"
    md += [f"Clearest example: opening seed {worst['opening_seed']}, ply {worst['ply']}, "
           f"{me} to move. `a` = agent's move, `b` = best move by exact search.\n",
           "```", board_text(board, {m4: "a", mb: "b"}), "```\n",
           "| Move | Depth-4 search value | Exact final disc difference |",
           "|---|---|---|"]
    for move in sorted(worst["_vals"], key=lambda m: -worst["_vals"][m]):
        tag = " (agent)" if move == m4 else " (best)" if move == mb else ""
        md.append(f"| {sq(move)}{tag} | {val_text(worst['_search'][move])} | "
                  f"{worst['_vals'][move]:+d} |")
    md += ["",
           "The depth-4 search stops before the end of the game and scores those "
           "positions with the heuristic, which rewards mobility, corners and edges. "
           "With so few squares left those features no longer predict the result; only "
           "the final disc count matters. The remaining tree is small enough to search "
           f"exactly, so the final agent switches to an exact endgame search at "
           f"{ENDGAME_EMPTIES} or fewer empty squares, which removes this failure.\n"]
    EXAMPLES["endgame"] = {
        "positions": len(rows), "games": 2 * n_openings, "wrong": len(wrong),
        "avg_lost_when_wrong": sum(r["discs_lost"] for r in wrong) / len(wrong),
        "win_to_loss": len(flips_result),
        "total_lost": sum(r["discs_lost"] for r in rows),
        "total_lost_no_mobility": sum(r["no_mobility_discs_lost"] for r in rows),
        "wrong_no_mobility": len(wrong_nm),
        "total_lost_with_endgame_search": sum(r["with_endgame_search_discs_lost"] for r in rows),
        "opening_seed": worst["opening_seed"], "ply": worst["ply"], "player": player,
        "board": board, "agent_move": list(m4), "best_move": list(mb),
        "moves": [{"move": list(m), "search_value": worst["_search"][m],
                   "exact": worst["_vals"][m]} for m in worst["_vals"]]}
    return md


# ==================================================================

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--openings", type=int, default=10,
                   help="horizon case: opening seeds (each played with both colours)")
    p.add_argument("--endgame-openings", type=int, default=30,
                   help="endgame case: opening seeds (each played with both colours)")
    p.add_argument("--workers", type=int, default=os.cpu_count())
    p.add_argument("--out", default="results")
    args = p.parse_args()
    os.makedirs(args.out, exist_ok=True)

    print("Case 1: horizon effect...", flush=True)
    md = ["## Failure analysis\n"] + horizon_case(args.openings, args.workers, args.out)
    print("Case 2: endgame misjudgement...", flush=True)
    md += endgame_case(args.endgame_openings, args.workers, args.out)
    with open(os.path.join(args.out, "failures.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    import json
    with open(os.path.join(args.out, "failures_examples.json"), "w") as f:
        json.dump(EXAMPLES, f, indent=1)
    print("\n".join(md))


if __name__ == "__main__":
    main()
