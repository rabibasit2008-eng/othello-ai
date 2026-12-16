# play.py
# ------------------------------------------------------------------
# Console interface: play Othello against the AI, or watch two agents.
#
#   python play.py                          (asks who plays each colour)
#   python play.py --black human --white ab4
#   python play.py --black ab6 --white shallow --delay 0.5   (demo)
#
# Player codes:
#   human     you type moves as "row col", e.g. "3 4"
#   random    Random agent
#   shallow   Shallow Minimax baseline (depth 2, disc difference)
#   abN       Alpha-Beta with the heuristic evaluation at depth N (ab2, ab4, ab6)
#   mmN       plain Minimax with the heuristic evaluation at depth N
# ------------------------------------------------------------------
import argparse
import time

from othello import (create_board, display_board, display_winner,
                     get_legal_moves, make_move)
from agents import (RandomAgent, MinimaxAgent, make_alphabeta,
                    make_shallow_minimax)

NAMES = {1: "BLACK (B)", 2: "WHITE (W)"}


def make_player(code, seed=None):
    code = code.strip().lower()
    if code == "human":
        return None
    if code == "random":
        return RandomAgent(seed)
    if code == "shallow":
        return make_shallow_minimax()
    if code[:2] in ("ab", "mm") and code[2:].isdigit() and int(code[2:]) >= 1:
        depth = int(code[2:])
        return make_alphabeta(depth) if code.startswith("ab") else MinimaxAgent(depth)
    raise ValueError(f"unknown player {code!r}")


def ask_player(colour):
    while True:
        code = input(f"Who plays {NAMES[colour]}? "
                     "[human / random / shallow / ab2 / ab4 / ab6 / mmN]: ") or "human"
        try:
            return code, make_player(code)
        except ValueError as e:
            print(e)


def human_move(board, player, legal):
    while True:
        text = input("Enter row and column (e.g. 3 4), or q to quit: ").strip()
        if text.lower() == "q":
            raise KeyboardInterrupt
        parts = text.replace(",", " ").split()
        if len(parts) != 2 or not all(p.isdigit() for p in parts):
            print("Enter TWO numbers.")
            continue
        move = (int(parts[0]) - 1, int(parts[1]) - 1)
        if move not in legal:
            print("Invalid move! Legal moves:",
                  ", ".join(f"{r + 1} {c + 1}" for r, c in legal))
            continue
        return move


def play(black, white, delay=0.0):
    board, player = create_board(), 1
    players = {1: black, 2: white}
    while True:
        legal = get_legal_moves(board, player)
        if not legal:
            if not get_legal_moves(board, 3 - player):
                break
            print(f"{NAMES[player]} has no legal moves and passes.")
            player = 3 - player
            continue

        display_board(board, legal)
        print(f"{NAMES[player]} to move")
        agent = players[player]
        if agent is None:
            move = human_move(board, player, legal)
        else:
            move = agent(board, player)
            stats = agent.history[-1] if getattr(agent, "history", None) else None
            info = (f"  [{stats['nodes']} nodes, depth {stats['max_depth']}, "
                    f"{stats['time']:.2f}s, value {stats['value']:+.1f}]") if stats else ""
            print(f"{agent.name} plays {move[0] + 1} {move[1] + 1}{info}")
            if delay:
                time.sleep(delay)
        board = make_move(board, move, player)
        player = 3 - player

    display_board(board)
    display_winner(board)


def main():
    p = argparse.ArgumentParser(description="Play Othello in the console.")
    p.add_argument("--black", help="player code for Black (see top of file)")
    p.add_argument("--white", help="player code for White")
    p.add_argument("--delay", type=float, default=0.0,
                   help="seconds to pause after each AI move (for demos)")
    args = p.parse_args()

    print("=== OTHELLO ===  Black moves first. '*' marks your legal moves.")
    black = make_player(args.black) if args.black else ask_player(1)[1]
    white = make_player(args.white, seed=1) if args.white else ask_player(2)[1]
    try:
        play(black, white, args.delay)
    except KeyboardInterrupt:
        print("\nGame stopped.")


if __name__ == "__main__":
    main()
