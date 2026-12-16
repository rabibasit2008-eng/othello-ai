# runner.py
# ------------------------------------------------------------------
# Plays agent-vs-agent games and collects statistics.
#
# Agents are described by small "specs" (plain dicts) instead of objects,
# so games can be run in parallel worker processes and the exact settings
# can be written into the result files:
#
#   {"kind": "random"}
#   {"kind": "shallow_minimax", "depth": 2}
#   {"kind": "minimax", "depth": 3}                      (heuristic eval)
#   {"kind": "alphabeta", "depth": 4, "disabled": ["mobility"], "ordering": True,
#    "endgame": 10}      (endgame: exact search at <= N empty squares, 0 = off)
# ------------------------------------------------------------------
import os
import random
from concurrent.futures import ProcessPoolExecutor

from othello import create_board, get_legal_moves, make_move, count_discs
from agents import (RandomAgent, MinimaxAgent, make_shallow_minimax,
                    make_alphabeta, ENDGAME_EMPTIES)

OPENING_MOVES = 4      # random moves played before the agents take over


# ==================================================================
# Agent specs
# ==================================================================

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
    if spec.get("endgame") is not None and spec["endgame"] != ENDGAME_EMPTIES:
        name += f"-endgame{spec['endgame']}"
    return name


# ==================================================================
# One game
# ==================================================================

def random_opening(seed, n_moves=OPENING_MOVES):
    """Board and player to move after n seeded random moves.
    The same seed always gives the same opening."""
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


def play_match(agent_black, agent_white, seed=0, opening_moves=OPENING_MOVES,
               on_move=None):
    """Play one full game. Returns the final score and per-side stats.
    `on_move(board, player, move, ply)` is called after each agent move
    (used by E2 to inspect positions)."""
    board, player = random_opening(seed, opening_moves)
    agents = {1: agent_black, 2: agent_white}
    for a in agents.values():
        if hasattr(a, "reset_stats"):
            a.reset_stats()
    moves = {1: 0, 2: 0}
    ply = 0

    while True:
        lm = get_legal_moves(board, player)
        if not lm:
            if not get_legal_moves(board, 3 - player):
                break                      # terminal: nobody can move
            player = 3 - player            # pass
            continue
        move = agents[player](board, player)
        assert move in lm, f"illegal move {move} by player {player}"
        if on_move:
            on_move(board, player, move, ply)
        board = make_move(board, move, player)
        moves[player] += 1
        ply += 1
        player = 3 - player

    b, w = count_discs(board)
    result = {"seed": seed, "black_discs": b, "white_discs": w,
              "diff_black": b - w}
    for side, colour in ((1, "black"), (2, "white")):
        hist = getattr(agents[side], "history", [])
        result[f"{colour}_moves"] = moves[side]
        result[f"{colour}_nodes"] = sum(h["nodes"] for h in hist)
        result[f"{colour}_time"] = sum(h["time"] for h in hist)
        result[f"{colour}_max_depth"] = max((h["max_depth"] for h in hist), default=0)
        result[f"{colour}_max_move_time"] = max((h["time"] for h in hist), default=0.0)
    return result


# ==================================================================
# A matchup: many games, colours swapped
# ==================================================================

def _play_one(args):
    spec_a, spec_b, opening_seed, a_is_black = args
    # Random agents get a seed tied to the game so everything is repeatable
    a = build_agent(spec_a, seed=10_000 + 2 * opening_seed + (0 if a_is_black else 1))
    b = build_agent(spec_b, seed=20_000 + 2 * opening_seed + (0 if a_is_black else 1))
    if a_is_black:
        r = play_match(a, b, seed=opening_seed)
    else:
        r = play_match(b, a, seed=opening_seed)
    a_col, b_col = ("black", "white") if a_is_black else ("white", "black")
    diff_a = r["diff_black"] if a_is_black else -r["diff_black"]
    row = {"agent_a": spec_name(spec_a), "agent_b": spec_name(spec_b),
           "opening_seed": opening_seed, "a_colour": a_col,
           "a_discs": r[f"{a_col}_discs"], "b_discs": r[f"{b_col}_discs"],
           "diff_a": diff_a,
           "result_a": "win" if diff_a > 0 else "loss" if diff_a < 0 else "draw"}
    for who, col in (("a", a_col), ("b", b_col)):
        for k in ("moves", "nodes", "time", "max_depth", "max_move_time"):
            row[f"{who}_{k}"] = r[f"{col}_{k}"]
    return row


def run_matchup(spec_a, spec_b, n_games=100, first_seed=0, workers=None):
    """n_games games (n/2 openings, each played once with A as Black and once
    with A as White). Returns one row per game, from A's point of view."""
    if n_games % 2:
        raise ValueError("n_games must be even (each opening is played twice)")
    jobs = []
    for k in range(n_games // 2):
        seed = first_seed + k
        jobs.append((spec_a, spec_b, seed, True))
        jobs.append((spec_a, spec_b, seed, False))
    workers = workers or os.cpu_count() or 1
    if workers == 1:
        return [_play_one(j) for j in jobs]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(_play_one, jobs))


def summarise(rows):
    """One summary dict for a matchup, from A's point of view."""
    n = len(rows)
    wins = sum(r["result_a"] == "win" for r in rows)
    losses = sum(r["result_a"] == "loss" for r in rows)
    draws = n - wins - losses
    out = {"agent_a": rows[0]["agent_a"], "agent_b": rows[0]["agent_b"],
           "games": n, "wins": wins, "losses": losses, "draws": draws,
           "win_rate": (wins + 0.5 * draws) / n,
           "avg_diff": sum(r["diff_a"] for r in rows) / n}
    for who in ("a", "b"):
        moves = sum(r[f"{who}_moves"] for r in rows) or 1
        out[f"{who}_nodes_per_move"] = sum(r[f"{who}_nodes"] for r in rows) / moves
        out[f"{who}_time_per_move"] = sum(r[f"{who}_time"] for r in rows) / moves
        out[f"{who}_max_depth"] = max(r[f"{who}_max_depth"] for r in rows)
        out[f"{who}_max_move_time"] = max(r[f"{who}_max_move_time"] for r in rows)
    return out


if __name__ == "__main__":
    rows = run_matchup({"kind": "alphabeta", "depth": 2}, {"kind": "random"}, 20)
    s = summarise(rows)
    print(f"{s['agent_a']} vs {s['agent_b']}: {s['wins']}-{s['losses']}-{s['draws']}, "
          f"avg diff {s['avg_diff']:+.1f}")
