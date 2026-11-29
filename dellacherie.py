from math import sqrt
from piece import Piece

ROWS, COLS = 40, 10
WEIGHTS = {
    'landing_height': -1,
    'eroded_cells': 1,
    'row_transitions': -1,
    'column_transitions': -1,
    'holes': -4,
    'wells': -1,
}

def piece_cells(state): # returns the coordinates of the 4 occupied cells
    my_map = Piece.MINO_MAPS[state.type][state.rotation]
    dimension = int(sqrt(len(my_map)))
    return [(index % dimension + state.x, index // dimension + state.y) for index, mino in enumerate(my_map) if mino]

def calculate_features(matrix, state):
    cells = piece_cells(state)
    board = [row[:] for row in matrix]
    for (x, y) in cells:
        board[y][x] = state.type

    # landing height (number of rows off the floor of the average between lowest/highest point of the piece)
    lowest = max(y for _, y in cells)
    highest = min(y for _, y in cells)
    landing_height = (ROWS - lowest) + (lowest - highest) / 2

    # eroded cells (cleared lines * numbers of cells in cleared lines)
    cleared_lines = set()
    for y in range(ROWS):
        if all(board[y]):
            cleared_lines.add(y)
    cleared_cells = 0
    for x, y in cells:
        if y in cleared_lines:
            cleared_cells += 1
    eroded_cells = len(cleared_lines) * cleared_cells

    # delete the cleared rows off the board
    if cleared_lines:
        for cleared_line in sorted(cleared_lines):
            board.pop(cleared_line)
            board.insert(0, [None for _ in range(10)])

    # row transitions (number of times a row goes from filled to empty, edges considered filled)
    row_transitions = 0
    for row in board:
        previous = True # left edge is filled
        for cell in row:
            current = cell is not None
            if current != previous:
                row_transitions += 1
            previous = current
        row_transitions += not previous # right edge is filled

    # column transitions (number of times a column goes from filled to empty)
    # holes (number of empty cells with a filled cell above it)
    # and cumulative wells (sum of well runs; 3-high well adds 1 + 2 + 3 to sum)
    column_transitions = holes = wells = 0
    for x in range(COLS):
        previous = False
        hole = False
        run = 0
        for y in range(ROWS):
            current = board[y][x] is not None
            if current != previous:
                column_transitions += 1
                if current:
                    hole = True
                elif hole:
                    holes += 1
            previous = current

            if (not current and (x == 0 or board[y][x - 1] is not None)
                    and (x == COLS - 1 or board[y][x + 1] is not None)):
                run += 1
                wells += run
            else:
                run = 0

        column_transitions += not previous # floor counts as filled

    return {
        'landing_height': landing_height,
        'eroded_cells': eroded_cells,
        'row_transitions': row_transitions,
        'column_transitions': column_transitions,
        'holes': holes,
        'wells': wells,
    }

def score(matrix, state):
    features = calculate_features(matrix, state)
    return sum(WEIGHTS[feature] * value for feature, value in features.items())

def choose_placement(matrix, states):
    best_score = score(matrix, states[0])
    best_state = states[0]
    for state in states[1:]:
        current_score = score(matrix, state)
        if best_score is None or current_score > best_score:
            best_score = current_score
            best_state = state
    return best_state
