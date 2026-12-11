import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from gen_layout import Point, assign_matrix, build_keys, check_thumb_columns, left_to_right

INNER_X, OUTER_X = 40.0, 0.0
TOP_Y, BOTTOM_Y = 20.0, 0.0


def small_layout(thumb_x: float = INNER_X - 1) -> list[Point]:
    return [
        Point("matrix_outer_top", OUTER_X, TOP_Y, 5),
        Point("matrix_outer_bottom", OUTER_X, BOTTOM_Y, 5),
        Point("matrix_inner_top", INNER_X, TOP_Y, 0),
        Point("matrix_inner_bottom", INNER_X, BOTTOM_Y, 0),
        Point("thumb_only", thumb_x, -20, -8),
    ]


def test_inner_column_is_column_zero_and_top_row_is_row_zero():
    cells, columns, rows = assign_matrix(small_layout())
    assert cells["matrix_inner_top"] == (0, 0)
    assert cells["matrix_outer_bottom"] == (1, 1)
    assert (columns, rows) == (2, 3)


def test_thumb_takes_the_column_nearest_to_it():
    near_outer = assign_matrix(small_layout(thumb_x=OUTER_X + 1))[0]
    near_inner = assign_matrix(small_layout(thumb_x=INNER_X + 1))[0]
    assert near_outer["thumb_only"] == (2, 1)
    assert near_inner["thumb_only"] == (2, 0)


def test_thumbs_that_move_to_another_column_stop_the_generator():
    cells = assign_matrix(small_layout())[0]
    with pytest.raises(SystemExit):
        check_thumb_columns(cells, {"thumb_only": 1})


def test_key_positions_run_left_to_right_and_the_right_half_starts_at_its_inner_column():
    cells, columns, rows = assign_matrix(small_layout())
    first_row = left_to_right(cells, columns, rows)[: 2 * columns]
    assert [(half, column) for _, half, _, column in first_row] == [("left", 1), ("left", 0), ("right", 2), ("right", 3)]


def test_every_key_gets_its_own_matrix_cell():
    keys, columns, rows = build_keys(small_layout(), {"thumb_only": 0})
    cells = [(k.row, k.column) for k in keys]
    assert len(set(cells)) == len(keys) == 2 * len(small_layout())
    assert all(row < rows and column < 2 * columns for row, column in cells)


def test_right_half_is_the_mirror_of_the_left_half():
    keys, _, _ = build_keys(small_layout(), {"thumb_only": 0})
    left = {k.name: k for k in keys if k.half == "left"}
    right = {k.name: k for k in keys if k.half == "right"}
    centre_sums = {left[n].rx + right[n].rx for n in left}
    assert max(centre_sums) - min(centre_sums) <= 1
    assert all(left[n].rotation == -right[n].rotation and left[n].ry == right[n].ry for n in left)
