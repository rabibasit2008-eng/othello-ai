# agents.py
# ------------------------------------------------------------------
# Othello agents for P08.
#
# Every agent is called the same way:  agent(board, player) -> (row, col)
# and is only ever called when `player` has at least one legal move
# (the runner handles passes).
#
# Agents:
#   RandomAgent            - uniformly random legal move (sanity floor)
#   MinimaxAgent           - plain Minimax, no pruning
#   AlphaBetaAgent         - Minimax + Alpha-Beta pruning + move ordering
#   make_shallow_minimax() - the main baseline: Minimax depth 2, disc difference
#   make_alphabeta()       - the improved agent: Alpha-Beta + heuristic evaluation
#
# Search agents record, for every move they make:
#   nodes      - nodes expanded (each call of the search function = 1 node)
#   max_depth  - deepest ply reached (= max recursion depth = nodes stored
#                on the path at once, the spatial cost)
#   time       - seconds spent choosing the move
#   value      - backed-up value of the chosen move
# ------------------------------------------------------------------
import math
import random
import time

from othello import SIZE, get_flips, has_legal_move, count_discs

BLACK, WHITE = 1, 2

# A finished game is worth TERMINAL_WEIGHT per disc of final difference.
# This is far bigger than any heuristic value, so a guaranteed win (even
# by 1 disc) always beats a merely "good-looking" position, and bigger
# wins are preferred over smaller ones.
TERMINAL_WEIGHT = 10000

# Used only at the root of Alpha-Beta so that tied moves get exact values
# (see AlphaBetaAgent._root).
ROOT_EPS = 1e-6

# Exact endgame search: with this many empty squares or fewer, the improved
# agent searches to the end of the game instead of using the heuristic.
ENDGAME_EMPTIES = 10
EXACT_DEPTH = 64          # more plies than any game can still last


# ==================================================================
# Helpers shared by the search agents
# ==================================================================

def moves_with_flips(board, player):
    """All legal moves as (move, flips) pairs, in row-major order.
    Returning the flips lets us apply a move without recomputing them."""
    result = []
    for r in range(SIZE):
        row = board[r]
        for c in range(SIZE):
            if row[c] == 0:
                flips = get_flips(board, (r, c), player)
                if flips:
                    result.append(((r, c), flips))
    return result


def apply_move(board, move, flips, player):
    new_board = [row[:] for row in board]
    r, c = move
    new_board[r][c] = player
    for fr, fc in flips:
        new_board[fr][fc] = player
    return new_board


def count_moves(board, player):
    n = 0
    for r in range(SIZE):
        row = board[r]
        for c in range(SIZE):
            if row[c] == 0 and get_flips(board, (r, c), player):
                n += 1
    return n


def count_empties(board):
    return sum(row.count(0) for row in board)


def is_terminal(board):
    return not has_legal_move(board, BLACK) and not has_legal_move(board, WHITE)


def terminal_utility(board, player):
    """Final disc difference from `player`'s point of view, scaled."""
    b, w = count_discs(board)
    diff = b - w if player == BLACK else w - b
    return TERMINAL_WEIGHT * diff


# ==================================================================
# Evaluation functions
# ==================================================================

def disc_difference_eval(board, player):
    """Baseline evaluation: own discs minus opponent discs."""
    b, w = count_discs(board)
    return b - w if player == BLACK else w - b


CORNERS = [(0, 0), (0, 7), (7, 0), (7, 7)]

# Squares next to each corner. X = diagonal neighbour, C = edge neighbours.
# Owning them while the corner is empty usually hands the corner to the
# opponent, so they are penalised (only while that corner is still empty).
X_SQUARE = {(0, 0): (1, 1), (0, 7): (1, 6), (7, 0): (6, 1), (7, 7): (6, 6)}
C_SQUARES = {(0, 0): [(0, 1), (1, 0)], (0, 7): [(0, 6), (1, 7)],
             (7, 0): [(7, 1), (6, 0)], (7, 7): [(7, 6), (6, 7)]}

X_PENALTY = -25
C_PENALTY = -10
EDGE_BONUS = 5          # edge squares that are not corners or C-squares

EDGE_SQUARES = set()
for _i in range(2, 6):
    EDGE_SQUARES.update({(0, _i), (7, _i), (_i, 0), (_i, 7)})

# Weights first set by hand (before tuning). Kept for the record and as
# the starting point of the tuning (python experiments.py tune).
FIRST_GUESS_WEIGHTS = {
    "mobility": 5.0,
    "corners": 30.0,
    "positional": 2.0,
    "disc": 10.0,
}

# Weights after tuning (python experiments.py tune): mobility x2 and
# disc x0.5 each reached 55% against the first guess; see results/tune.md.
DEFAULT_WEIGHTS = {
    "mobility": 10.0,    # x feature in [-100, 100]
    "corners": 30.0,     # x feature in [-100, 100]
    "positional": 2.0,   # x feature, roughly [-150, 120]
    "disc": 5.0,         # x feature in [-100, 100], scaled by game phase
}


class HeuristicEvaluator:
    """Weighted linear combination of four features, all from `player`'s
    point of view (positive = good for player):

      mobility   : 100 * (my moves - opp moves) / (my moves + opp moves)
      corners    : 25 * (my corners - opp corners)
      positional : X/C-square penalties next to EMPTY corners, edge bonus
      disc       : 100 * (my discs - opp discs) / (all discs),
                   multiplied by game phase (0 at the start, 1 when full),
                   so it matters little in the opening and a lot at the end.

    Pass `disabled=["mobility"]` (etc.) to switch features off for E4.
    """

    FEATURES = ("mobility", "corners", "positional", "disc")

    def __init__(self, weights=None, disabled=()):
        self.weights = dict(DEFAULT_WEIGHTS)
        if weights:
            self.weights.update(weights)
        for name in disabled:
            if name not in self.FEATURES:
                raise ValueError(f"unknown feature {name!r}")
            self.weights[name] = 0.0
        self.disabled = tuple(disabled)

    def features(self, board, player):
        opp = 3 - player
        f = {}
        w = self.weights

        if w["mobility"]:
            my_m, op_m = count_moves(board, player), count_moves(board, opp)
            f["mobility"] = 100.0 * (my_m - op_m) / (my_m + op_m) if my_m + op_m else 0.0
        else:
            f["mobility"] = 0.0

        if w["corners"]:
            my_c = sum(board[r][c] == player for r, c in CORNERS)
            op_c = sum(board[r][c] == opp for r, c in CORNERS)
            f["corners"] = 25.0 * (my_c - op_c)
        else:
            f["corners"] = 0.0

        if w["positional"]:
            score = 0
            for corner in CORNERS:
                if board[corner[0]][corner[1]] != 0:
                    continue                      # corner taken: no danger left
                xr, xc = X_SQUARE[corner]
                if board[xr][xc] == player:
                    score += X_PENALTY
                elif board[xr][xc] == opp:
                    score -= X_PENALTY
                for cr, cc in C_SQUARES[corner]:
                    if board[cr][cc] == player:
                        score += C_PENALTY
                    elif board[cr][cc] == opp:
                        score -= C_PENALTY
            for r, c in EDGE_SQUARES:
                if board[r][c] == player:
                    score += EDGE_BONUS
                elif board[r][c] == opp:
                    score -= EDGE_BONUS
            f["positional"] = float(score)
        else:
            f["positional"] = 0.0

        if w["disc"]:
            b, wh = count_discs(board)
            mine, theirs = (b, wh) if player == BLACK else (wh, b)
            total = mine + theirs
            phase = (total - 4) / 60.0
            f["disc"] = phase * 100.0 * (mine - theirs) / total
        else:
            f["disc"] = 0.0

        return f

    def __call__(self, board, player):
        f = self.features(board, player)
        return sum(self.weights[k] * f[k] for k in self.FEATURES)


# ==================================================================
# Move ordering
# ==================================================================

# Static square values used ONLY to order moves (corners first, edges next,
# X-squares last). Good moves searched first -> earlier cut-offs.
ORDER_TABLE = [
    [100, -20, 10,  5,  5, 10, -20, 100],
    [-20, -50, -2, -2, -2, -2, -50, -20],
    [ 10,  -2,  1,  1,  1,  1,  -2,  10],
    [  5,  -2,  1,  0,  0,  1,  -2,   5],
    [  5,  -2,  1,  0,  0,  1,  -2,   5],
    [ 10,  -2,  1,  1,  1,  1,  -2,  10],
    [-20, -50, -2, -2, -2, -2, -50, -20],
    [100, -20, 10,  5,  5, 10, -20, 100],
]


def order_moves(moves):
    # sort is stable, ties keep row-major order -> deterministic
    return sorted(moves, key=lambda mf: -ORDER_TABLE[mf[0][0]][mf[0][1]])


# ==================================================================
# Agents
# ==================================================================

class RandomAgent:
    def __init__(self, seed=None):
        self.rng = random.Random(seed)
        self.name = "Random"
        self.history = []

    def __call__(self, board, player):
        return self.rng.choice(moves_with_flips(board, player))[0]

    def reset_stats(self):
        self.history = []


def make_random_agent(seed=None):        # kept for older code
    return RandomAgent(seed)


class _SearchAgent:
    """Shared code for Minimax and Alpha-Beta. Values are always from the
    ROOT player's point of view: the root player maximises, the opponent
    minimises."""

    def __init__(self, depth, evaluate, name):
        if depth < 1:
            raise ValueError("depth must be >= 1")
        self.depth = depth
        self.evaluate = evaluate
        self.name = name
        self.history = []          # one dict of stats per move made
        self.nodes = 0             # counters for the current search
        self.max_depth = 0

    def reset_stats(self):
        self.history = []

    def __call__(self, board, player):
        self.nodes = 0
        self.max_depth = 0
        t0 = time.perf_counter()
        move, value = self._root(board, player)
        self.history.append({"nodes": self.nodes, "max_depth": self.max_depth,
                             "time": time.perf_counter() - t0, "value": value})
        return move

    def choose(self, board, player):
        """Like calling the agent, but returns (move, value). Used by tests."""
        move = self(board, player)
        return move, self.history[-1]["value"]

    def _leaf_value(self, board, root):
        if is_terminal(board):
            return terminal_utility(board, root)
        return self.evaluate(board, root)

    @staticmethod
    def _better(value, move, best_value, best_move):
        # Ties broken by the smaller (row, col): Minimax and Alpha-Beta use the
        # same rule, so they always pick the same move (needed for E2).
        return value > best_value or (value == best_value and move < best_move)


class MinimaxAgent(_SearchAgent):

    def __init__(self, depth, evaluate=None, name=None):
        super().__init__(depth, evaluate or HeuristicEvaluator(),
                         name or f"Minimax-d{depth}")

    def _root(self, board, player):
        self.nodes += 1
        best_value, best_move = -math.inf, None
        for move, flips in moves_with_flips(board, player):
            child = apply_move(board, move, flips, player)
            v = self._minimax(child, 3 - player, self.depth - 1, player, 1)
            if self._better(v, move, best_value, best_move):
                best_value, best_move = v, move
        return best_move, best_value

    def _minimax(self, board, to_move, depth, root, ply):
        self.nodes += 1
        if ply > self.max_depth:
            self.max_depth = ply

        if depth == 0:
            return self._leaf_value(board, root)

        moves = moves_with_flips(board, to_move)
        if not moves:
            if not has_legal_move(board, 3 - to_move):
                return terminal_utility(board, root)       # game over
            return self._minimax(board, 3 - to_move, depth - 1, root, ply + 1)  # pass

        if to_move == root:                                 # MAX
            best = -math.inf
            for move, flips in moves:
                v = self._minimax(apply_move(board, move, flips, to_move),
                                  3 - to_move, depth - 1, root, ply + 1)
                if v > best:
                    best = v
        else:                                               # MIN
            best = math.inf
            for move, flips in moves:
                v = self._minimax(apply_move(board, move, flips, to_move),
                                  3 - to_move, depth - 1, root, ply + 1)
                if v < best:
                    best = v
        return best


class AlphaBetaAgent(_SearchAgent):
    """endgame_empties=N: when N or fewer squares are empty, ignore the depth
    limit and search to the end of the game (exact endgame search). The
    remaining tree is small then, and the heuristic is no longer reliable.
    0 = off (used in E2 so Alpha-Beta and Minimax search the same tree)."""

    def __init__(self, depth, evaluate=None, ordering=True, name=None,
                 endgame_empties=0):
        super().__init__(depth, evaluate or HeuristicEvaluator(),
                         name or f"AlphaBeta-d{depth}")
        self.ordering = ordering
        self.endgame_empties = endgame_empties

    def _moves(self, board, player):
        moves = moves_with_flips(board, player)
        return order_moves(moves) if self.ordering else moves

    def _root(self, board, player):
        self.nodes += 1
        depth = self.depth
        if self.endgame_empties and count_empties(board) <= self.endgame_empties:
            depth = EXACT_DEPTH                       # search to the end of the game
        best_value, best_move = -math.inf, None
        for move, flips in self._moves(board, player):
            child = apply_move(board, move, flips, player)
            # Window starts just BELOW the best value so far, so a move that
            # ties the best gets its exact value (not a cut-off bound) and the
            # tie-break matches Minimax. Moves worse than best are still pruned.
            alpha = best_value - ROOT_EPS if best_value > -math.inf else -math.inf
            v = self._alphabeta(child, 3 - player, depth - 1,
                                alpha, math.inf, player, 1)
            if self._better(v, move, best_value, best_move):
                best_value, best_move = v, move
        return best_move, best_value

    def _alphabeta(self, board, to_move, depth, alpha, beta, root, ply):
        self.nodes += 1
        if ply > self.max_depth:
            self.max_depth = ply

        if depth == 0:
            return self._leaf_value(board, root)

        moves = self._moves(board, to_move)
        if not moves:
            if not has_legal_move(board, 3 - to_move):
                return terminal_utility(board, root)
            return self._alphabeta(board, 3 - to_move, depth - 1,
                                   alpha, beta, root, ply + 1)

        if to_move == root:                                 # MAX
            value = -math.inf
            for move, flips in moves:
                v = self._alphabeta(apply_move(board, move, flips, to_move),
                                    3 - to_move, depth - 1, alpha, beta, root, ply + 1)
                if v > value:
                    value = v
                if value > alpha:
                    alpha = value
                if alpha >= beta:
                    break                                   # beta cut-off
        else:                                               # MIN
            value = math.inf
            for move, flips in moves:
                v = self._alphabeta(apply_move(board, move, flips, to_move),
                                    3 - to_move, depth - 1, alpha, beta, root, ply + 1)
                if v < value:
                    value = v
                if value < beta:
                    beta = value
                if alpha >= beta:
                    break                                   # alpha cut-off
        return value


# ==================================================================
# Ready-made agents from the proposal
# ==================================================================

def make_shallow_minimax(depth=2):
    """Main baseline: plain Minimax, depth 2, disc-difference evaluation."""
    return MinimaxAgent(depth, evaluate=disc_difference_eval,
                        name=f"ShallowMinimax-d{depth}")


def make_alphabeta(depth=4, disabled=(), weights=None, ordering=True,
                   endgame=None):
    """Improved agent: Alpha-Beta + heuristic evaluation + move ordering +
    exact endgame search. `disabled` removes evaluation features (E4);
    endgame = empty squares at which the exact search starts (0 = off)."""
    endgame = ENDGAME_EMPTIES if endgame is None else endgame
    name = f"AlphaBeta-d{depth}"
    if disabled:
        name += "-no-" + "-".join(disabled)
    if endgame != ENDGAME_EMPTIES:
        name += f"-endgame{endgame}"
    return AlphaBetaAgent(depth, HeuristicEvaluator(weights, disabled),
                          ordering=ordering, name=name, endgame_empties=endgame)
