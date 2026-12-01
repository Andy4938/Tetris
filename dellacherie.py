from math import sqrt
from piece import Piece

ROWS, COLS = 40, 10
SPRINT_WEIGHTS = {
    'landing_height': -6.500158825082766,
    'eroded_cells': 3.4181268101392694,
    'row_transitions': -3.2178882868487753,
    'column_transitions': -9.348695305445199,
    'holes': -30.899265427351652,
    'wells': -5.3855972247263626,
    'skim': -50,
    'force 9-0': -50
    # 'tetris': 100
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
    # skim (if line clear is not a tetris)
    cleared_lines = set()
    skim = 0
    for y in range(ROWS):
        if all(board[y]):
            cleared_lines.add(y)
    cleared_cells = 0
    for x, y in cells:
        if y in cleared_lines:
            cleared_cells += 1
    eroded_cells = len(cleared_lines) * cleared_cells
    if 0 < len(cleared_lines) < 4:
        skim = 1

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
    # holes (number of empty cells surrounded by filled cells on its edges)
    # and cumulative wells (sum of well runs; 3-high well adds 1 + 2 + 3 to sum)
    column_transitions = holes = wells = 0
    for x in range(COLS - 1):
        previous = False
        hole = False
        run = 0
        for y in range(ROWS):
            current = board[y][x] is not None
            if current != previous:
                column_transitions += 1
                if current:
                    hole = True
                # elif hole:
                    # holes += 1
            previous = current

            if (not current and (x == 0 or board[y][x - 1] is not None)
                    and (x == COLS - 2 or board[y][x + 1] is not None)):
                run += 1
                wells += run
                if hole:
                    holes += 1
            else:
                run = 0

        column_transitions += not previous # floor counts as filled

    # force 9-0 (penalizes other pieces getting placed in right column)
    force_90 = 0
    if len(cleared_lines) < 4:
        for x, _ in cells:
            if x == 9:
                force_90 = 1
    return {
        'landing_height': landing_height,
        'eroded_cells': eroded_cells,
        'row_transitions': row_transitions,
        'column_transitions': column_transitions,
        'holes': holes,
        'wells': wells,
        'skim': skim,
        'force 9-0': force_90
    }

def score(matrix, state):
    features = calculate_features(matrix, state)
    return sum(SPRINT_WEIGHTS[feature] * value for feature, value in features.items())

def choose_placement(matrix, states):
    best_score = score(matrix, states[0])
    best_state = states[0]
    for state in states[1:]:
        current_score = score(matrix, state)
        if best_score is None or current_score > best_score:
            best_score = current_score
            best_state = state
    return best_state
