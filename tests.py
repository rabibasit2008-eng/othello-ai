# tests.py  -  run with:  python tests.py
# ------------------------------------------------------------------
# Correctness tests for the game engine and the agents.
#
# Rules:
#   1. Hand-built positions for each rule and edge case.
#   2. Perft: the number of distinct move sequences of length n from the
#      start position is a published series. Matching it up to depth 8
#      (390,216 sequences) checks move generation, flipping and passes on
#      hundreds of thousands of positions.
# Agents:
#   3. The fast flip routine equals the simple reference version.
#   4. Minimax and Alpha-Beta choose the same move with the same value.
#   5. The exact endgame search plays the same as full-depth Minimax.
# ------------------------------------------------------------------
import random
import time

from othello import (SIZE, create_board, get_flips, get_flips_reference,
                     get_legal_moves, make_move, is_game_over, count_discs)
from agents import (MinimaxAgent, AlphaBetaAgent, HeuristicEvaluator,
                    disc_difference_eval, moves_with_flips, count_empties,
                    make_alphabeta)

# Published Othello perft counts (a pass counts as a move), depths 1-8
PERFT = [4, 12, 56, 244, 1396, 8200, 55092, 390216]


# ==================================================================
# Helpers
# ==================================================================

def perft(board, player, depth):
    if depth == 0:
        return 1
    moves = get_legal_moves(board, player)
    if not moves:
        if not get_legal_moves(board, 3 - player):
            return 1                                # game over: a leaf
        return perft(board, 3 - player, depth - 1)  # a pass is one move
    return sum(perft(make_move(board, m, player), 3 - player, depth - 1) for m in moves)


def empty():
    return [[0] * SIZE for _ in range(SIZE)]


def place(spec):
    """Board from a list of 8 strings of B, W and '.'"""
    return [[{"B": 1, "W": 2, ".": 0}[ch] for ch in row.replace(" ", "")] for row in spec]


def check(name, cond):
    assert cond, name
    print("  ok:", name)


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


# ==================================================================
# Rule tests
# ==================================================================

def test_rules():
    b = create_board()
    check("start: White d4 & e5, Black d5 & e4",
          b[3][3] == 2 and b[4][4] == 2 and b[3][4] == 1 and b[4][3] == 1
          and count_discs(b) == (2, 2))
    check("start: Black has exactly d3, c4, f5, e6",
          sorted(get_legal_moves(b, 1)) == [(2, 3), (3, 2), (4, 5), (5, 4)])

    b = place(["B . B . B . . .",
               ". W W W . . . .",
               "B W . W B . . .",
               ". W W W . . . .",
               "B . B . B . . .",
               ". . . . . . . .",
               ". . . . . . . .",
               ". . . . . . . ."])
    check("one move flips in all 8 directions",
          sorted(get_flips(b, (2, 2), 1)) ==
          sorted([(1, 1), (1, 2), (1, 3), (2, 1), (2, 3), (3, 1), (3, 2), (3, 3)]))
    nb = make_move(b, (2, 2), 1)
    check("make_move places the disc and flips", nb[2][2] == 1 and
          all(nb[r][c] == 1 for r, c in get_flips(b, (2, 2), 1)) and
          count_discs(nb) == (17, 0))
    check("make_move leaves the original board unchanged", b[2][2] == 0 and b[1][1] == 2)

    b = empty(); b[0][0] = 1
    for c in range(1, 7):
        b[0][c] = 2
    check("long line of 6 flips", sorted(get_flips(b, (0, 7), 1)) == [(0, c) for c in range(1, 7)])
    b[0][0] = 0
    check("no own disc at the end: no flip", get_flips(b, (0, 7), 1) == [])
    b = empty(); b[0][0] = 1; b[0][1] = 2; b[0][3] = 2
    check("an empty square breaks the line", get_flips(b, (0, 4), 1) == [])
    b = empty(); b[0][1] = 1; b[0][2] = 1
    check("own disc directly next to it flips nothing", get_flips(b, (0, 0), 1) == [])

    b = empty(); b[0][7] = 2; b[1][0] = 1
    check("no wrap from the end of one row to the next", get_flips(b, (0, 6), 1) == [])
    b = empty(); b[0][6] = 2; b[1][0] = 1
    check("no wrap at the right edge", get_flips(b, (0, 5), 1) == [])
    check("occupied square is never legal", get_flips(create_board(), (3, 3), 1) == [])
    check("off-board square is never legal", get_flips(create_board(), (8, 0), 1) == [])

    b = place(["W W W W W W W W",
               "W W W W W W W W",
               "W W W W W W W W",
               "W W W W W W W W",
               "W W W W W W W W",
               "W W W W W W W B",
               "W W W W W W W .",
               "W W W W W W . ."])
    check("pass: Black has no move, White does, game not over",
          get_legal_moves(b, 1) == [] and get_legal_moves(b, 2) != [] and not is_game_over(b))
    b = empty(); b[0][0] = 1; b[7][7] = 2
    check("game over with empty squares when nobody can move", is_game_over(b))
    b = [[1] * 8 for _ in range(8)]; b[0][0] = 2
    check("game over on a full board", is_game_over(b) and count_discs(b) == (63, 1))
    b = empty(); b[0][0] = 1; b[0][1] = 1
    check("game over when one colour is wiped out", is_game_over(b))


def test_perft():
    for depth, expected in enumerate(PERFT, start=1):
        t = time.perf_counter()
        n = perft(create_board(), 1, depth)
        assert n == expected, f"perft({depth}) = {n}, expected {expected}"
        print(f"  ok: perft depth {depth}: {n:,} ({time.perf_counter() - t:.1f}s)", flush=True)


# ==================================================================
# Agent tests
# ==================================================================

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
    print(f"  ok: fast get_flips == reference on {checked:,} square checks")


def test_takes_corner():
    board = [[0] * 8 for _ in range(8)]
    board[1][1] = 2; board[2][2] = 1
    board[3][3] = 2; board[3][4] = 1; board[4][3] = 1; board[4][4] = 2
    assert (0, 0) in [m for m, _ in moves_with_flips(board, 1)]
    move = AlphaBetaAgent(2)(board, 1)
    assert move == (0, 0), move
    print("  ok: Alpha-Beta takes an available corner")


def test_disabled_feature():
    ev = HeuristicEvaluator(disabled=["mobility"])
    f = ev.features(create_board(), 1)
    assert ev.weights["mobility"] == 0 and f["mobility"] == 0
    print("  ok: disabling a feature sets it to zero")


def test_endgame_search_is_exact():
    n = 0
    for board, player in random_positions(40, seed=3):
        if count_empties(board) > 7:
            continue
        m1, v1 = make_alphabeta(2).choose(board, player)          # endgame search on
        m2, v2 = MinimaxAgent(64, HeuristicEvaluator()).choose(board, player)  # exact
        assert (m1, v1) == (m2, v2), (board, player, m1, v1, m2, v2)
        n += 1
    assert n > 50
    print(f"  ok: endgame search == exact Minimax on {n} positions (<= 7 empty squares)")


def test_minimax_equals_alphabeta(depth, evaluate, label, every=6, n_games=6):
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
    print(f"  ok: {label} depth {depth}: same move and value on {n} positions, "
          f"nodes Minimax={mm_nodes:,} Alpha-Beta={ab_nodes:,} "
          f"({100 * (1 - ab_nodes / mm_nodes):.1f}% saved)")


def main():
    t0 = time.perf_counter()
    print("Rules:")
    test_rules()
    test_perft()
    print("Engine and agents:")
    test_fast_flips_match_reference()
    test_takes_corner()
    test_disabled_feature()
    test_endgame_search_is_exact()
    for d in (1, 2, 3):
        test_minimax_equals_alphabeta(d, disc_difference_eval, "disc-difference eval")
    for d in (1, 2, 3, 4):
        test_minimax_equals_alphabeta(d, HeuristicEvaluator(), "heuristic eval",
                                      every=10 if d == 4 else 6)
    print(f"All tests passed ({time.perf_counter() - t0:.0f}s).")


if __name__ == "__main__":
    main()
