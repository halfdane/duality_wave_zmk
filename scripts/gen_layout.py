#!/usr/bin/env python3
"""Generate the physical layout and the matrix transform of the duality_wave shield from the ergogen points file."""

import argparse
import sys
import urllib.request
from dataclasses import dataclass
from itertools import permutations
from pathlib import Path
from statistics import fmean

import yaml

SOURCE_URL = "https://raw.githubusercontent.com/halfdane/duality_wave/{ref}/ergogen/wave.points.yaml"
SOURCE_REF = "1cf8f527c75d5fdbe299a0582e50d17a9260edc2"
OUTPUT = Path("boards/shields/duality_wave/duality_wave-layouts.dtsi")
CACHE_DIR = Path(".cache")

UNIT_MM = 18.0
KEYCAP_MM = (17.45, 16.45)
SPLIT_GAP_UNITS = 1.0
THUMB_PREFIX = "thumb"
EXPECTED_THUMB_COLUMNS = {"thumb_middle": 1, "thumb_reachy": 0}


@dataclass(frozen=True)
class Point:
    name: str
    x: float
    y: float
    r: float


@dataclass(frozen=True)
class Key:
    name: str
    half: str
    row: int
    column: int
    x: int
    y: int
    rotation: int
    rx: int
    ry: int


def parse_points(text: str) -> list[Point]:
    points = yaml.safe_load(text)
    return [Point(name, float(p["x"]), float(p["y"]), float(p["r"])) for name, p in points.items() if not p["meta"].get("skip")]


def assign_matrix(points: list[Point]) -> tuple[dict[str, tuple[int, int]], int, int]:
    """Row and electrical column of every key, the number of columns and the number of rows including the thumb row.

    Column 0 is the column with the highest x (the inner column), row 0 is the top row.
    A thumb takes the column that puts all thumbs closest to their columns."""
    matrix = {p.name: p.name.split("_")[1:3] for p in points if not p.name.startswith(THUMB_PREFIX)}
    thumbs = [p for p in points if p.name.startswith(THUMB_PREFIX)]
    by_name = {p.name: p for p in points}

    def mean(names: list[str], axis: str) -> float:
        return fmean(getattr(by_name[n], axis) for n in names)

    columns = sorted({c for c, _ in matrix.values()}, key=lambda c: -mean([n for n, v in matrix.items() if v[0] == c], "x"))
    rows = sorted({r for _, r in matrix.values()}, key=lambda r: -mean([n for n, v in matrix.items() if v[1] == r], "y"))
    cells = {n: (rows.index(r), columns.index(c)) for n, (c, r) in matrix.items()}
    column_x = [mean([n for n, v in matrix.items() if v[0] == c], "x") for c in columns]
    best = min(permutations(range(len(columns)), len(thumbs)), key=lambda cs: sum(abs(t.x - column_x[c]) for t, c in zip(thumbs, cs)))
    for thumb, column in zip(thumbs, best):
        cells[thumb.name] = (len(rows), column)
    return cells, len(columns), len(rows) + 1


def check_thumb_columns(cells: dict[str, tuple[int, int]], expected: dict[str, int]) -> None:
    found = {name: cells[name][1] for name in expected}
    if found != expected:
        raise SystemExit(f"thumb columns changed: found {found}, wired as {expected}")


def left_to_right(cells: dict[str, tuple[int, int]], columns: int, rows: int) -> list[tuple[str, str, int, int]]:
    """Name, half, row and logical column of every key in key position order: the left half, then the right half, row by row."""
    by_cell = {cell: name for name, cell in cells.items()}
    order = []
    for row in range(rows):
        order += [(by_cell[(row, c)], "left", row, c) for c in reversed(range(columns)) if (row, c) in by_cell]
        order += [(by_cell[(row, c)], "right", row, columns + c) for c in range(columns) if (row, c) in by_cell]
    return order


def to_zmk(point: Point) -> tuple[float, float, float]:
    return point.x / UNIT_MM * 100, -point.y / UNIT_MM * 100, -point.r * 100


def build_keys(points: list[Point], expected_thumbs: dict[str, int] = EXPECTED_THUMB_COLUMNS) -> tuple[list[Key], int, int]:
    cells, columns, rows = assign_matrix(points)
    check_thumb_columns(cells, expected_thumbs)
    by_name = {p.name: to_zmk(p) for p in points}
    width, height = (round(mm / UNIT_MM * 100) for mm in KEYCAP_MM)
    min_x = min(x - width / 2 for x, _, _ in by_name.values())
    min_y = min(y - height / 2 for _, y, _ in by_name.values())
    axis = max(x + width / 2 for x, _, _ in by_name.values()) - min_x + SPLIT_GAP_UNITS * 100 / 2
    keys = []
    for name, half, row, column in left_to_right(cells, columns, rows):
        x, y, r = by_name[name]
        x, y = x - min_x, y - min_y
        if half == "right":
            x, r = 2 * axis - x, -r
        keys.append(Key(name, half, row, column, round(x - width / 2), round(y - height / 2), round(r), round(x), round(y)))
    return keys, columns, rows


def cell(value: int) -> str:
    return f"({value})" if value < 0 else str(value)


def render(keys: list[Key], columns: int, rows: int, source: str) -> str:
    width, height = (round(mm / UNIT_MM * 100) for mm in KEYCAP_MM)
    per_row = 2 * columns
    matrix_keys = [k for k in keys if k.row < rows - 1]
    thumb_keys = [k for k in keys if k.row == rows - 1]
    groups = [matrix_keys[i:i + per_row] for i in range(0, len(matrix_keys), per_row)] + [thumb_keys]
    cell_width = len("RC(0,0) ")
    map_lines = [
        " " * (12 + cell_width * ((per_row - len(group)) // 2)) + " ".join(f"RC({k.row},{k.column})" for k in group)
        for group in groups
    ]
    layout_lines = []
    for index, k in enumerate(keys):
        values = " ".join(f"{cell(v):>5}" for v in (width, height, k.x, k.y, k.rotation, k.rx, k.ry))
        prefix = "= " if index == 0 else ", "
        layout_lines.append(f"            {prefix}<&key_physical_attrs {values}>  // {index} {k.name}")
    return f"""// Generated by scripts/gen_layout.py from {source}. Do not edit.

#include <dt-bindings/zmk/matrix_transform.h>
#include <physical_layouts.dtsi>

#define DUALITY_WAVE_HALF_COLUMNS {columns}

/ {{
    default_transform: keymap_transform_0 {{
        compatible = "zmk,matrix-transform";
        columns = <{per_row}>;
        rows = <{rows}>;
        map = <
{chr(10).join(map_lines)}
        >;
    }};

    physical_layout0: physical_layout_0 {{
        compatible = "zmk,physical-layout";
        display-name = "Duality Wave";
        transform = <&default_transform>;
        keys  //{'w':>25}{'h':>6}{'x':>6}{'y':>6}{'r':>6}{'rx':>6}{'ry':>6}
{chr(10).join(layout_lines)}
            ;
    }};
}};
"""


def load_points(source: str | None) -> tuple[str, str]:
    if source:
        path = Path(source)
        return path.read_text(), str(path)
    url = SOURCE_URL.format(ref=SOURCE_REF)
    cached = CACHE_DIR / f"wave.points.{SOURCE_REF}.yaml"
    if not cached.exists():
        CACHE_DIR.mkdir(exist_ok=True)
        with urllib.request.urlopen(url) as response:
            cached.write_bytes(response.read())
    return cached.read_text(), f"halfdane/duality_wave@{SOURCE_REF}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", help="local ergogen points file instead of the pinned one on GitHub")
    parser.add_argument("--check", action="store_true", help="fail when the output file is out of date")
    args = parser.parse_args()
    text, label = load_points(args.source)
    keys, columns, rows = build_keys(parse_points(text))
    output = render(keys, columns, rows, label)
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_text() != output:
            print(f"{OUTPUT} is out of date, run `task gen`", file=sys.stderr)
            return 1
        return 0
    OUTPUT.write_text(output)
    print(f"wrote {OUTPUT} ({len(keys)} keys)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
