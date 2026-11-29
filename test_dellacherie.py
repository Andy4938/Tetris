"""Hand-checked cases for dellacherie.py. Run with: pytest test_dellacherie.py"""
import os
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from dellacherie import calculate_features, score, WEIGHTS


def empty_board():
    return [[None] * 10 for _ in range(40)]


def state(piece_type, x, y, rotation):
    return SimpleNamespace(type=piece_type, x=x, y=y, rotation=rotation)


def test_o_piece_in_corner():
    f = calculate_features(empty_board(), state('o', 0, 38, 0))
    assert f == {'landing_height': 1.5, 'eroded_cells': 0, 'row_transitions': 80,
                 'column_transitions': 10, 'holes': 0, 'wells': 0}


def test_hole_is_an_empty_cell_with_a_filled_cell_above():
    m = empty_board()
    m[39][0] = 'g'
    m[38][1] = 'g'                       # (1, 39) is empty, covered by (1, 38)
    assert calculate_features(m, state('o', 8, 38, 0))['holes'] == 1


def test_well_of_depth_two_counts_one_plus_two():
    m = empty_board()
    for y in (38, 39):
        for x in range(10):
            if x != 4:
                m[y][x] = 'g'
    assert calculate_features(m, state('o', 0, 36, 0))['wells'] == 3


def test_eroded_cells_is_rows_cleared_times_piece_cells_in_them():
    m = empty_board()
    for y in (37, 38, 39):
        for x in range(9):
            m[y][x] = 'g'
    f = calculate_features(m, state('i', 8, 36, 1))      # vertical I into the last column
    assert f['eroded_cells'] == 3 * 3
    assert f['holes'] == 0


def test_clearing_lines_beats_not_clearing_on_the_same_board():
    m = empty_board()
    for x in range(9):
        m[39][x] = 'g'
    clears = score(m, state('i', 8, 36, 1))             # fills column 9, clears the row
    flat = score(m, state('o', 0, 36, 0))               # just sits on the stack
    assert clears > flat


def test_published_weights():
    assert WEIGHTS == {'landing_height': -1, 'eroded_cells': 1, 'row_transitions': -1,
                       'column_transitions': -1, 'holes': -4, 'wells': -1}