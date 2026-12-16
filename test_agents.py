# test_agents.py  -  run with:  python test_agents.py
# Checks the engine and the search agents on positions from seeded random games.
import random

from othello import (SIZE, create_board, get_flips, get_flips_reference,
                     get_legal_moves, make_move)
from agents import (MinimaxAgent, AlphaBetaAgent, HeuristicEvaluator,
                    disc_difference_eval, moves_with_flips)


def random_positions(n_games=20, seed=0):
    """Yield (board, player) for every position of n seeded random games."""
    rng = random.Random(seed)
    for _ in range(n_games):
        board, player = create_board(), 1
        while True:
            moves = get_legal_moves(board, player)
            if not moves:
                if not get_legal_moves(board, 3 - player):
                    break
                player = 3 - player
                continue
            yield board, player
            board = make_move(board, rng.choice(moves), player)
            player = 3 - player


def test_fast_flips_match_reference():
    checked = 0
    for board, player in random_positions(30, seed=1):
        for p in (1, 2):
            for r in range(SIZE):
                for c in range(SIZE):
                    a = sorted(get_flips(board, (r, c), p))
                    b = sorted(get_flips_reference(board, (r, c), p))
                    assert a == b, (board, p, (r, c), a, b)
                    checked += 1
    print(f"  fast get_flips == reference on {checked} square checks")


def test_minimax_equals_alphabeta(depth, evaluate, label, every=6, n_games=6):
    """E2 requirement: same move and same value, fewer nodes."""
    mm_nodes = ab_nodes = n = 0
    for i, (board, player) in enumerate(random_positions(n_games, seed=2)):
        if i % every:
            continue
        mm = MinimaxAgent(depth, evaluate)
        ab = AlphaBetaAgent(depth, evaluate, ordering=True)
        ab_plain = AlphaBetaAgent(depth, evaluate, ordering=False)
        m1, v1 = mm.choose(board, player)
        m2, v2 = ab.choose(board, player)
        m3, v3 = ab_plain.choose(board, player)
        assert (m1, v1) == (m2, v2) == (m3, v3), (board, player, m1, v1, m2, v2, m3, v3)
        mm_nodes += mm.history[-1]["nodes"]
        ab_nodes += ab.history[-1]["nodes"]
        n += 1
    print(f"  {label} depth {depth}: identical on {n} positions, "
          f"nodes Minimax={mm_nodes} AlphaBeta={ab_nodes} "
          f"({100 * (1 - ab_nodes / mm_nodes):.1f}% saved)")


def test_takes_winning_corner():
    # Black to move; the a1 corner is available and strongly preferred.
    board = [[0] * 8 for _ in range(8)]
    board[1][1] = 2; board[2][2] = 1
    board[3][3] = 2; board[3][4] = 1; board[4][3] = 1; board[4][4] = 2
    legal = [m for m, _ in moves_with_flips(board, 1)]
    assert (0, 0) in legal
    move = AlphaBetaAgent(2)(board, 1)
    assert move == (0, 0), move
    print("  Alpha-Beta takes an available corner")


def test_endgame_search_is_exact():
    """With few empty squares the improved agent must play perfectly:
    same move and value as plain Minimax searching to the end of the game."""
    from agents import count_empties, make_alphabeta
    n = 0
    for board, player in random_positions(40, seed=3):
        if count_empties(board) > 7:
            continue
        ab = make_alphabeta(2)                      # depth 2, but endgame search on
        exact = MinimaxAgent(64, HeuristicEvaluator())   # full-depth Minimax = exact
        m1, v1 = ab.choose(board, player)
        m2, v2 = exact.choose(board, player)
        assert (m1, v1) == (m2, v2), (board, player, m1, v1, m2, v2)
        n += 1
    assert n > 50
    print(f"  endgame search matches exact Minimax on {n} positions (<= 7 empties)")


def test_disabled_feature():
    ev = HeuristicEvaluator(disabled=["mobility"])
    f = ev.features(create_board(), 1)
    assert ev.weights["mobility"] == 0 and f["mobility"] == 0
    print("  disabling a feature zeroes it")


if __name__ == "__main__":
    print("Engine:")
    test_fast_flips_match_reference()
    print("Agents:")
    test_takes_winning_corner()
    test_disabled_feature()
    test_endgame_search_is_exact()
    for d in (1, 2, 3):
        test_minimax_equals_alphabeta(d, disc_difference_eval, "disc-diff eval")
    for d in (1, 2, 3, 4):
        test_minimax_equals_alphabeta(d, HeuristicEvaluator(), "heuristic eval",
                                      every=10 if d == 4 else 6)
    print("All tests passed.")
