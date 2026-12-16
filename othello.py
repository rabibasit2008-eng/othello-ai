# OTHELLO GAME ENGINE

# 0 = Empty
# 1 = Black
# 2 = White
SIZE = 8
# All 8 directions
DIRECTIONS = [
    (-1, -1), (-1, 0), (-1, 1),
    (0, -1),           (0, 1),
    (1, -1),  (1, 0),  (1, 1)
]
# ==========================================
# 1. CREATE THE BOARD
# ==========================================
def create_board():
    board = [[0 for _ in range(SIZE)] for _ in range(SIZE)]

    # Starting four discs
    board[3][3] = 2
    board[3][4] = 1
    board[4][3] = 1
    board[4][4] = 2

    return board
# ==========================================
# 2. DISPLAY THE BOARD
# ==========================================
def display_board(board, legal_moves=None):

    if legal_moves is None:
        legal_moves = []

    print("\n    1 2 3 4 5 6 7 8")
    print("   -----------------")

    for row in range(SIZE):

        print(row + 1, "|", end=" ")

        for col in range(SIZE):

            if board[row][col] == 1:
                print("B", end=" ")
            elif board[row][col] == 2:
                print("W", end=" ")
            elif (row, col) in legal_moves:
                print("*", end=" ")
            else:
                print(".", end=" ")
        print("|")
    print("   -----------------")
    black_count, white_count = count_discs(board)
    print("Black:", black_count)
    print("White:", white_count)
    print()
# ==========================================
# 3. CHECK BOUNDS
# ==========================================

def is_valid_position(row, col):

    return (
        0 <= row < SIZE and
        0 <= col < SIZE
    )


# ==========================================
# 4. FIND DISCS THAT WOULD BE FLIPPED
# ==========================================

# Precomputed rays: for every square, the list of squares in each of the
# 8 directions (nearest first). Search calls get_flips hundreds of thousands
# of times, so walking a ready-made list is much faster than recomputing
# coordinates and bounds checks every time.
RAYS = {}
for _r in range(SIZE):
    for _c in range(SIZE):
        _rays = []
        for _dr, _dc in DIRECTIONS:
            _ray = []
            _rr, _cc = _r + _dr, _c + _dc
            while 0 <= _rr < SIZE and 0 <= _cc < SIZE:
                _ray.append((_rr, _cc))
                _rr += _dr
                _cc += _dc
            if len(_ray) >= 2:          # need room for opponent disc + own disc
                _rays.append(_ray)
        RAYS[(_r, _c)] = _rays


def get_flips(board, move, player):

    row, col = move

    if not is_valid_position(row, col) or board[row][col] != 0:
        return []

    opponent = 3 - player
    all_flips = []

    for ray in RAYS[(row, col)]:
        line = []
        for r, c in ray:
            v = board[r][c]
            if v == opponent:
                line.append((r, c))
            elif v == player:
                if line:
                    all_flips.extend(line)
                break
            else:                       # empty square ends the line
                break

    return all_flips


def has_legal_move(board, player):
    """True as soon as one legal move is found (faster than listing them all)."""
    for row in range(SIZE):
        for col in range(SIZE):
            if board[row][col] == 0 and get_flips(board, (row, col), player):
                return True
    return False


# Original direction-walking version, kept as a reference implementation
# so tests can check the fast version gives exactly the same flips.
def get_flips_reference(board, move, player):

    row, col = move

    # Move must be inside board
    if not is_valid_position(row, col):
        return []

    # Square must be empty
    if board[row][col] != 0:
        return []

    opponent = 3 - player

    all_flips = []

    # Check all eight directions
    for dr, dc in DIRECTIONS:

        r = row + dr
        c = col + dc

        direction_flips = []

        # Find consecutive opponent discs
        while (
            is_valid_position(r, c) and
            board[r][c] == opponent
        ):

            direction_flips.append((r, c))

            r += dr
            c += dc

        # The opponent discs must end with our own disc
        if (
            len(direction_flips) > 0 and
            is_valid_position(r, c) and
            board[r][c] == player
        ):

            all_flips.extend(direction_flips)

    return all_flips


# ==========================================
# 5. GET ALL LEGAL MOVES
# ==========================================

def get_legal_moves(board, player):

    legal_moves = []

    for row in range(SIZE):

        for col in range(SIZE):

            # Only check empty squares
            if board[row][col] == 0:

                move = (row, col)

                flips = get_flips(board, move, player)

                # A move must flip at least one disc
                if len(flips) > 0:
                    legal_moves.append(move)

    return legal_moves


# ==========================================
# 6. APPLY A MOVE
# ==========================================

def make_move(board, move, player):

    flips = get_flips(board, move, player)

    # Illegal move
    if len(flips) == 0:
        return None

    row, col = move

    # Create a copy of the board
    new_board = [r[:] for r in board]

    # Place our disc
    new_board[row][col] = player

    # Flip captured discs
    for r, c in flips:
        new_board[r][c] = player

    return new_board


# ==========================================
# 7. CHECK IF GAME IS OVER
# ==========================================

def is_game_over(board):

    # Neither player can move (also covers a full board)
    return not has_legal_move(board, 1) and not has_legal_move(board, 2)


# ==========================================
# 8. COUNT DISCS
# ==========================================

def count_discs(board):

    black_count = 0
    white_count = 0

    for row in range(SIZE):

        for col in range(SIZE):

            if board[row][col] == 1:
                black_count += 1

            elif board[row][col] == 2:
                white_count += 1

    return black_count, white_count


# ==========================================
# 9. DISPLAY WINNER
# ==========================================

def display_winner(board):

    black_count, white_count = count_discs(board)

    print("\n========== GAME OVER ==========")

    print("Black:", black_count)
    print("White:", white_count)

    if black_count > white_count:
        print("BLACK WINS!")

    elif white_count > black_count:
        print("WHITE WINS!")

    else:
        print("DRAW!")

    print("==============================")


# ==========================================
# 10. MAIN GAME
# ==========================================

def play_game():

    board = create_board()

    current_player = 1

    while True:

        # Check if game ended
        if is_game_over(board):
            break

        # Determine player name
        if current_player == 1:
            player_name = "BLACK"
        else:
            player_name = "WHITE"

        # Find legal moves
        legal_moves = get_legal_moves(board, current_player)

        # Display board
        display_board(board, legal_moves)

        print(player_name + "'s turn")

        # ==================================
        # HANDLE PASS
        # ==================================

        if len(legal_moves) == 0:

            print(player_name, "has no legal moves.")
            print("Turn is passed.")

            current_player = 3 - current_player

            continue

        # ==================================
        # GET USER INPUT
        # ==================================

        while True:

            try:

                move_input = input(
                    "Enter row and column (e.g. 3 4): "
                )

                parts = move_input.split()

                if len(parts) != 2:
                    print("Enter TWO numbers.")
                    continue

                row = int(parts[0]) - 1
                col = int(parts[1]) - 1

                move = (row, col)

                # Check if move is legal
                if move not in legal_moves:

                    print("Invalid move! Try again.")
                    continue

                # Apply move
                board = make_move(
                    board,
                    move,
                    current_player
                )

                break

            except ValueError:

                print("Invalid input. Enter numbers only.")

        # ==================================
        # SWITCH PLAYER
        # ==================================

        current_player = 3 - current_player

    # Display final board
    display_board(board)

    # Display result
    display_winner(board)


# ==========================================
# 11. START GAME
# ==========================================

if __name__ == "__main__":

    play_game()