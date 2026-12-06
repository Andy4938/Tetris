from math import sqrt, log
from piece import Piece
from bisect import bisect_left

ROWS, COLS = 40, 10
SPRINT_WEIGHTS = {
    'landing_height': -8.500158825082766,
    'eroded_cells': 3.4181268101392694,
    'row_transitions': -3.2178882868487753,
    'column_transitions': -12.348695305445199,
    'holes': -2000,
    'wells': -9.3855972247263626,
    'skim': -500,
    'force_9-0': -100,
    'finish_sprint:': 300,
    'top_out': -10000,
    'atk': 0
    # 'tetris': 100
}

VS_WEIGHTS = {
    'landing_height': -8.500158825082766,
    'eroded_cells': 3.4181268101392694,
    'row_transitions': -6.2178882868487753,
    'column_transitions': -12.348695305445199,
    'holes': -100,
    'wells': -9.3855972247263626,
    'skim': -100,
    'force_9-0': 0,
    'finish_sprint:': 0,
    'top_out': -10000,
    'atk': 500
}

def attack_for(lines, spin, combo, b2b, perfect_clear):
    if lines == 0:
        return 0, 0, b2b
    attack = [0, 2, 4, 6][lines] if spin == 'T-spin' else [0, 0, 1, 2, 4][lines]
    attack += int(combo // (1 + combo / 5) * log(2 + attack, 2))
    difficult = 'spin' in spin or lines == 4
    if difficult and b2b > 0:
        attack += 1
    attack += 7 if perfect_clear else 0
    return attack, combo + 1, b2b + 1 if difficult else 0

def movegen_spin(state): # converts movegen's spin label to lock_piece's
    if state.spin == 't-spin':
        return 'T-spin' if state.type == 't' else f'{state.type.upper()}-spin'
    if state.spin == 'mini':
        return 'Mini T-spin' if state.type == 't' else f'Mini {state.type.upper()}-spin'
    return ''

def piece_cells(state): # returns the coordinates of the 4 occupied cells
    my_map = Piece.MINO_MAPS[state.type][state.rotation]
    dimension = int(sqrt(len(my_map)))
    return [(index % dimension + state.x, index // dimension + state.y) for index, mino in enumerate(my_map) if mino]

def spawn_cells(piece): # returns the 4 spawn cells of the piece
    x = 4 if piece == 'o' else 3
    y = 17
    my_map = Piece.MINO_MAPS[piece][0]
    dimension = int(sqrt(len(my_map)))
    return [(index % dimension + x, index // dimension + y) for index, mino in enumerate(my_map) if mino]

def board_features(board, open_col9=True):
    # open_col9: skip column 9 and treat it as a wall, so the 9-0 well isn't penalized
    # row transitions (number of times a row goes from filled to empty, edges considered filled)
    row_transitions = 0
    for row in board:
        previous = True  # left edge is filled
        for cell in row:
            current = cell is not None
            if current != previous:
                row_transitions += 1
            previous = current
        row_transitions += not previous  # right edge is filled

    # column transitions (number of times a column goes from filled to empty)
    # holes (number of empty cells surrounded by filled cells on its edges)
    # and cumulative wells (sum of well runs; 3-high well adds 1 + 2 + 3 to sum)
    column_transitions = holes = wells = 0
    last = COLS - 2 if open_col9 else COLS - 1  # rightmost column that gets evaluated
    for x in range(last + 1):
        previous = False
        covered = False  # a filled cell has been seen above in this column
        run = 0
        for y in range(ROWS):
            current = board[y][x] is not None
            if current != previous:
                column_transitions += 1
            previous = current
            if current:
                covered = True
                run = 0
                continue
            if covered:
                holes += 1
            if (x == 0 or board[y][x - 1] is not None) and (x == last or board[y][x + 1] is not None):
                run += 1
                wells += run
            else:
                run = 0
        column_transitions += not previous  # floor counts as filled
    return {
        'row_transitions': row_transitions,
        'column_transitions': column_transitions,
        'holes': holes,
        'wells': wells,
    }

def calculate_features(matrix, lines, mode, pieces, state):
    cells = piece_cells(state)
    board = [row[:] for row in matrix]
    for (x, y) in cells:
        board[y][x] = state.type

    # landing height (number of rows off the floor of the average between lowest/highest point of the piece)
    lowest = max(y for _, y in cells)
    highest = min(y for _, y in cells)
    landing_height = (ROWS - lowest) + (lowest - highest) / 2

    # eroded cells (cleared lines * numbers of cells in cleared lines)
    # skim (if line clear is not a tetris or spin)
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
    if 0 < len(cleared_lines) < 4 and state.spin == 'None':
        skim = 1

    # delete the cleared rows off the board
    if cleared_lines:
        for cleared_line in sorted(cleared_lines):
            board.pop(cleared_line)
            board.insert(0, [None for _ in range(10)])

    # force_9-0 (penalizes other pieces getting placed in right column)
    force_90 = 0
    if len(cleared_lines) < 4:
        for x, _ in cells:
            if x == 9:
                force_90 = 1

    # finish_sprint (immediately finishes sprint if possible)
    finished = 0
    if mode == 'sprint':
        if lines + len(cleared_lines)>= 40:
            finished = 10
        elif lines >= 34 and len(cleared_lines) > 0:
            finished = 1

    # top_out (avoid dying at all costs)
    top_out = 0
    cells = spawn_cells(pieces[0])
    for (x, y) in cells:
        if board[y][x]:
            top_out = 1
            break
    return {
        'landing_height': landing_height,
        'eroded_cells': eroded_cells,
        'skim': skim,
        'force_9-0': force_90,
        'finish_sprint:': finished,
        'top_out': top_out
    }

def score(matrix, lines, mode, pieces, state):
    features = calculate_features(matrix, lines, mode, pieces, state)
    return sum(SPRINT_WEIGHTS[feature] * value for feature, value in features.items())

def board_score(board, weights=SPRINT_WEIGHTS, open_col9=True):
    return sum(weights[name] * value for name, value in board_features(board, open_col9).items())

def choose_placements(matrix, lines, mode, pieces, states, beam_width):
    best_scores, best_states = [], [] # ascending order
    for state in states:
        current_score = score(matrix, lines, mode, pieces, state)
        if len(best_scores) < beam_width or current_score > best_scores[0]:
            i = bisect_left(best_scores, current_score)
            best_scores.insert(i, current_score)
            best_states.insert(i, state)
            if len(best_scores) > beam_width:
                best_scores.pop(0)
                best_states.pop(0)
    return best_states, best_scores

def apply_placement(matrix, state, weights, lines, mode, next_piece, combo=0, b2b=0):
    cells = piece_cells(state)
    board = [row[:] for row in matrix]
    for x, y in cells:
        board[y][x] = state.type

    lowest = max(y for _, y in cells)
    highest = min(y for _, y in cells)
    landing_height = (ROWS - lowest) + (lowest - highest) / 2

    cleared = {y for y in range(ROWS) if all(board[y])}
    eroded_cells = len(cleared) * sum(1 for _, y in cells if y in cleared)
    skim = 1 if 0 < len(cleared) < 4 and state.spin == 'None' else 0  # spins aren't skims
    for y in sorted(cleared):
        board.pop(y)
        board.insert(0, [None] * COLS)

    force_90 = 1 if len(cleared) < 4 and any(x == 9 for x, _ in cells) else 0

    perfect_clear = bool(cleared) and not any(board[ROWS - 1])
    atk, combo, b2b = attack_for(len(cleared), movegen_spin(state), combo, b2b, perfect_clear)

    finished = 0
    if mode == 'sprint':
        if lines + len(cleared) >= 40:
            finished = 10
        elif lines >= 34 and cleared:
            finished = 1

    top_out = 0
    if next_piece is not None and any(board[y][x] for x, y in spawn_cells(next_piece)):
        top_out = 1

    features = {'landing_height': landing_height, 'eroded_cells': eroded_cells, 'skim': skim,
                'force_9-0': force_90, 'finish_sprint:': finished, 'top_out': top_out, 'atk': atk}
    return board, sum(weights[k] * v for k, v in features.items()), len(cleared), combo, b2b
