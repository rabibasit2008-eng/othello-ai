# test_rules.py  -  run with:  python test_rules.py
# Independent checks that the Othello rules are implemented correctly.
#
# 1. Perft: the number of distinct move sequences of length n from the start
#    position is a well-known published series. Matching it up to depth 8
#    (390,216 sequences) checks legal-move generation, flipping and passes
#    on hundreds of thousands of positions.
# 2. Hand-built positions for each rule and edge case.
import time

from othello import (SIZE, create_board, get_flips, get_legal_moves, make_move,
                     is_game_over, count_discs)

# Published Othello perft counts (passes count as a move), depths 1-8
PERFT = [4, 12, 56, 244, 1396, 8200, 55092, 390216]


def perft(board, player, depth):
    if depth == 0:
        return 1
    moves = get_legal_moves(board, player)
    if not moves:
        if not get_legal_moves(board, 3 - player):
            return 1                               # game over: a leaf
        return perft(board, 3 - player, depth - 1)  # pass is one move
    return sum(perft(make_move(board, m, player), 3 - player, depth - 1) for m in moves)


def empty():
    return [[0] * SIZE for _ in range(SIZE)]


def place(spec):
    """Board from a list of 8 strings: B, W, '.'"""
    return [[{"B": 1, "W": 2, ".": 0}[ch] for ch in row.replace(" ", "")] for row in spec]


def check(name, cond):
    assert cond, name
    print("  ok:", name)


def rule_tests():
    b = create_board()
    check("start: White d4 & e5, Black d5 & e4, Black to move first",
          b[3][3] == 2 and b[4][4] == 2 and b[3][4] == 1 and b[4][3] == 1
          and count_discs(b) == (2, 2))
    check("start: Black has exactly d3, c4, f5, e6",
          sorted(get_legal_moves(b, 1)) == [(2, 3), (3, 2), (4, 5), (5, 4)])

    # flips in several directions at once
    b = place(["B . B . B . . .",
               ". W W W . . . .",
               "B W . W B . . .",
               ". W W W . . . .",
               "B . B . B . . .",
               ". . . . . . . .",
               ". . . . . . . .",
               ". . . . . . . ."])
    check("move flips all 8 directions at once",
          sorted(get_flips(b, (2, 2), 1)) ==
          sorted([(1, 1), (1, 2), (1, 3), (2, 1), (2, 3), (3, 1), (3, 2), (3, 3)]))
    nb = make_move(b, (2, 2), 1)
    check("make_move places the disc and flips them", nb[2][2] == 1 and
          all(nb[r][c] == 1 for r, c in get_flips(b, (2, 2), 1)) and
          count_discs(nb) == (17, 0))
    check("make_move does not change the original board", b[2][2] == 0 and b[1][1] == 2)

    # long line, and a line that must NOT flip
    b = empty(); b[0][0] = 1
    for c in range(1, 7):
        b[0][c] = 2
    check("long line of 6 flips", sorted(get_flips(b, (0, 7), 1)) == [(0, c) for c in range(1, 7)])
    b[0][0] = 0
    check("no own disc at the end: no flip, illegal", get_flips(b, (0, 7), 1) == [])
    b = empty(); b[0][0] = 1; b[0][1] = 2; b[0][3] = 2
    check("gap (empty square) breaks the line", get_flips(b, (0, 4), 1) == [])
    b = empty(); b[0][1] = 1; b[0][2] = 1
    check("own disc directly next to it flips nothing", get_flips(b, (0, 0), 1) == [])

    # no wrapping around the edge of the board
    b = empty(); b[0][7] = 2; b[1][0] = 1
    check("no wrap from end of one row to start of the next", get_flips(b, (0, 6), 1) == [])
    b = empty(); b[0][6] = 2; b[1][0] = 1          # would be "row-major" neighbours
    check("no wrap at right edge (row 1 col 8 -> row 2 col 1)",
          get_flips(b, (0, 5), 1) == [])

    check("occupied square is never legal",
          get_flips(create_board(), (3, 3), 1) == [])
    check("off-board square is never legal", get_flips(create_board(), (8, 0), 1) == [])

    # pass: player with no move while the opponent still has one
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

    # game over with empty squares left (neither side can move)
    b = empty(); b[0][0] = 1; b[7][7] = 2
    check("game over with empties when nobody can move", is_game_over(b))
    b = [[1] * 8 for _ in range(8)]; b[0][0] = 2
    check("game over on a full board", is_game_over(b) and count_discs(b) == (63, 1))
    b = empty(); b[0][0] = 1; b[0][1] = 1
    check("game over when one colour is wiped out", is_game_over(b))


def main():
    print("Rules:")
    rule_tests()
    print("Perft (move-sequence counts from the start position):")
    for depth, expected in enumerate(PERFT, start=1):
        t = time.perf_counter()
        n = perft(create_board(), 1, depth)
        assert n == expected, f"perft({depth}) = {n}, expected {expected}"
        print(f"  ok: depth {depth}: {n:,} ({time.perf_counter() - t:.1f}s)", flush=True)
    print("All rule tests passed.")


if __name__ == "__main__":
    main()
