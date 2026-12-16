# gui.py
# ------------------------------------------------------------------
# Simple graphical Othello: click a square to play.
#
#   python gui.py
#
# Choose who plays Black and White (Human or an AI), then press New game.
# Small dots show your legal moves; the last move is outlined in red.
# AI moves run in a background thread so the window never freezes, even
# at depth 6. Uses tkinter, which comes with Python.
# ------------------------------------------------------------------
import threading
import tkinter as tk
from tkinter import ttk

from othello import SIZE, create_board, get_legal_moves, make_move, count_discs
from agents import RandomAgent, make_alphabeta, make_shallow_minimax

CELL = 56
MARGIN = 24
BOARD_PX = CELL * SIZE

PLAYERS = {
    "Human": None,
    "Random": lambda: RandomAgent(),
    "Shallow Minimax (d2)": make_shallow_minimax,
    "Alpha-Beta depth 2": lambda: make_alphabeta(2),
    "Alpha-Beta depth 4": lambda: make_alphabeta(4),
    "Alpha-Beta depth 6": lambda: make_alphabeta(6),
}
COLOUR_NAME = {1: "Black", 2: "White"}
AI_DELAY_MS = 400          # pause before an AI move, so games are watchable


class OthelloGUI:
    def __init__(self, root):
        self.root = root
        root.title("Othello - P08")
        root.resizable(False, False)

        # --- controls ---------------------------------------------------
        top = ttk.Frame(root, padding=8)
        top.grid(row=0, column=0, sticky="ew")
        self.choice = {}
        for i, (colour, default) in enumerate(((1, "Human"), (2, "Alpha-Beta depth 4"))):
            ttk.Label(top, text=f"{COLOUR_NAME[colour]}:").grid(row=0, column=2 * i, padx=(0, 4))
            var = tk.StringVar(value=default)
            ttk.Combobox(top, textvariable=var, values=list(PLAYERS), state="readonly",
                         width=20).grid(row=0, column=2 * i + 1, padx=(0, 12))
            self.choice[colour] = var
        ttk.Button(top, text="New game", command=self.new_game).grid(row=0, column=4)

        # --- board ------------------------------------------------------
        size = BOARD_PX + 2 * MARGIN
        self.canvas = tk.Canvas(root, width=size, height=size, bg="#1f1f1f",
                                highlightthickness=0)
        self.canvas.grid(row=1, column=0, padx=8)
        self.canvas.bind("<Button-1>", self.on_click)

        # --- status -----------------------------------------------------
        self.score_var = tk.StringVar()
        self.status_var = tk.StringVar()
        ttk.Label(root, textvariable=self.score_var, font=("Segoe UI", 12, "bold"),
                  padding=(8, 6, 8, 0)).grid(row=2, column=0, sticky="w")
        ttk.Label(root, textvariable=self.status_var, padding=(8, 2, 8, 10),
                  wraplength=size).grid(row=3, column=0, sticky="w")

        self.game_id = 0
        self.new_game()

    # ------------------------------------------------------------------
    # Game flow
    # ------------------------------------------------------------------
    def new_game(self):
        self.game_id += 1              # makes any AI move still running be ignored
        self.board = create_board()
        self.player = 1
        self.last_move = None
        self.thinking = False
        self.over = False
        self.agents = {c: (PLAYERS[self.choice[c].get()] or (lambda: None))()
                       for c in (1, 2)}
        self.status_var.set("")
        self.next_turn()

    def is_human(self, colour):
        return self.agents[colour] is None

    def next_turn(self, note=""):
        """Handle passes and game over, then wait for a click or start the AI."""
        legal = get_legal_moves(self.board, self.player)
        if not legal:
            if not get_legal_moves(self.board, 3 - self.player):
                self.finish(note)
                return
            note += f"{COLOUR_NAME[self.player]} has no legal move and passes. "
            self.player = 3 - self.player
            legal = get_legal_moves(self.board, self.player)

        self.legal = legal
        self.draw()
        who = COLOUR_NAME[self.player]
        if self.is_human(self.player):
            self.status_var.set(note + f"{who} to move: click a square with a dot.")
        else:
            agent = self.agents[self.player]
            self.status_var.set(note + f"{who} ({agent.name}) is thinking...")
            self.thinking = True
            gid = self.game_id
            self.root.after(AI_DELAY_MS, lambda: self.start_ai(gid))

    def start_ai(self, gid):
        if gid != self.game_id:
            return
        board, player, agent = [r[:] for r in self.board], self.player, self.agents[self.player]

        result = {}

        def work():                     # runs in the background thread: no tkinter here
            result["move"] = agent(board, player)
            result["stats"] = agent.history[-1] if getattr(agent, "history", None) else None

        thread = threading.Thread(target=work, daemon=True)
        thread.start()

        def poll():                     # runs in the GUI thread
            if thread.is_alive():
                self.root.after(30, poll)
            else:
                self.ai_done(gid, result["move"], result["stats"])

        poll()

    def ai_done(self, gid, move, stats):
        if gid != self.game_id:
            return                      # a new game was started meanwhile
        self.thinking = False
        agent = self.agents[self.player]
        info = ""
        if stats:
            info = (f" ({stats['nodes']:,} nodes, {stats['time']:.2f}s)")
        note = f"{agent.name} played {move[0] + 1},{move[1] + 1}{info}. "
        self.play(move, note)

    def on_click(self, event):
        if self.over or self.thinking or not self.is_human(self.player):
            return
        col = (event.x - MARGIN) // CELL
        row = (event.y - MARGIN) // CELL
        if (row, col) in self.legal:
            self.play((row, col))

    def play(self, move, note=""):
        self.board = make_move(self.board, move, self.player)
        self.last_move = move
        self.player = 3 - self.player
        self.next_turn(note)

    def finish(self, note=""):
        self.over = True
        self.legal = []
        self.draw()
        b, w = count_discs(self.board)
        result = "Black wins!" if b > w else "White wins!" if w > b else "Draw!"
        self.status_var.set(note + f"Game over. {result}  Press New game to play again.")

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------
    def draw(self):
        c = self.canvas
        c.delete("all")
        for i in range(SIZE):              # coordinates, 1-8 like the console game
            mid = MARGIN + i * CELL + CELL // 2
            c.create_text(mid, MARGIN // 2, text=str(i + 1), fill="#cccccc")
            c.create_text(MARGIN // 2, mid, text=str(i + 1), fill="#cccccc")
        show_hints = not self.over and self.is_human(self.player)
        for r in range(SIZE):
            for col in range(SIZE):
                x0, y0 = MARGIN + col * CELL, MARGIN + r * CELL
                c.create_rectangle(x0, y0, x0 + CELL, y0 + CELL, fill="#2e7d32",
                                   outline="#1b4d1f", width=2)
                v = self.board[r][col]
                if v:
                    pad = 7
                    c.create_oval(x0 + pad, y0 + pad, x0 + CELL - pad, y0 + CELL - pad,
                                  fill="#111111" if v == 1 else "#f5f5f5",
                                  outline="#000000")
                elif show_hints and (r, col) in self.legal:
                    d = 7
                    cx, cy = x0 + CELL // 2, y0 + CELL // 2
                    c.create_oval(cx - d, cy - d, cx + d, cy + d, fill="#a5d6a7",
                                  outline="")
        if self.last_move:
            r, col = self.last_move
            x0, y0 = MARGIN + col * CELL, MARGIN + r * CELL
            c.create_rectangle(x0 + 2, y0 + 2, x0 + CELL - 2, y0 + CELL - 2,
                               outline="#e53935", width=3)
        b, w = count_discs(self.board)
        turn = "" if self.over else f"     {COLOUR_NAME[self.player]} to move"
        self.score_var.set(f"Black {b}  -  White {w}{turn}")


def main():
    root = tk.Tk()
    OthelloGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
