#!/usr/bin/env python3
"""Merge the layers of a parsed keymap-drawer YAML into one overview picture.

The base layer carries the legends of the other layers in the corners of each key.
The left half shows the layers that are active on the left half, the right half those of the right half.
Combos of a thumb pair are drawn on the thumb keys: the combos of the layers share one box between the keys,
its four legend slots use the colours of the corners. A combo of the base layer gets its own box below the pair.
All other combos go onto an extra board, stacked per key pair.
The thumb keys of the picture are spread apart to make room for the box between them.
"""

import argparse
import re
import sys
from pathlib import Path

import yaml

LEFT_POSITIONS = {*range(0, 5), *range(10, 15), *range(20, 25), 30, 31}
THUMB_PAIRS = ((30, 31), (32, 33))
OUTER_THUMB_DIRECTION = {30: -1, 33: 1}
THUMB_SPREAD = 80
CORNERS = {
    "left": {"tl": "Func", "tr": "Sym", "bl": "Num", "br": "Button"},
    "right": {"tl": "Media", "tr": "Nav", "bl": "Mouse", "br": "Button"},
}
CORNER_SLOTS = {"tl": "s", "tr": "right", "bl": "left", "br": "h"}
LAYER_TYPES = {layer.lower() for corners in CORNERS.values() for layer in corners.values()}
SHORT_LABELS = {
    "Mouse ←": "M←",
    "Mouse ↓": "M↓",
    "Mouse ↑": "M↑",
    "Mouse →": "M→",
    "Scroll ←": "S←",
    "Scroll ↓": "S↓",
    "Scroll ↑": "S↑",
    "Scroll →": "S→",
    "Left Click": "B1",
    "Right Click": "B2",
    "Middle Click": "B3",
    "Caps Word": "CapsW",
    "BT Clear": "BTx",
    "USB / BT": "Out",
}
BASE_LAYER = "Base"
OVERVIEW_LAYER = "Overview"
COMBO_LAYER = "Combos"
LAYER_COMBO_TYPE = "layers"
HALF_CLASS = {"left": "lh", "right": "rh"}
KEY_HEIGHT = 56.0
DEFAULT_COMBO_SIDE = "top"
COMBO_WIDTH = 52
COMBO_HEIGHT = 44
COMBO_FIRST_OFFSET = 0.6
COMBO_STEP = (COMBO_HEIGHT + 4) / KEY_HEIGHT
LAYER_COMBO_OFFSET = -0.45
ARROWS = {"tl": "↖", "tr": "↗", "bl": "↙", "br": "↘"}


def coloured(layer: str) -> str:
    return f'<tspan class="layer-{layer.lower()}">{layer}</tspan>'


def footer() -> str:
    parts = []
    for corner, arrow in ARROWS.items():
        left, right = (coloured(CORNERS[half][corner]) for half in ("left", "right"))
        parts.append(arrow + " " + (left if left == right else f"{left} | {right}"))
    return "left | right half:   " + "   ".join(parts)


FOOTER = footer()
LAYOUT_KEY = re.compile(r"(<&key_physical_attrs\s+)((?:\(-?\d+\)|-?\d+)(?:\s+(?:\(-?\d+\)|-?\d+)){6})(>)")
X_FIELD = 2
ROTATION_X_FIELD = 5


def label(legend) -> str | None:
    if isinstance(legend, dict):
        if legend.get("type") in {"trans", "held"}:
            return None
        legend = legend.get("t", "")
    text = str(legend)
    return SHORT_LABELS.get(text, text) or None


def half_of(position: int) -> str:
    return "left" if position in LEFT_POSITIONS else "right"


def layer_type(hold: str | None) -> str | None:
    return hold.lower() if hold and hold.lower() in LAYER_TYPES else None


def overview_layer(layers: dict) -> list:
    keys = []
    for position, legend in enumerate(layers[BASE_LAYER]):
        key = dict(legend) if isinstance(legend, dict) else {"t": str(legend)}
        half = half_of(position)
        key["type"] = " ".join(filter(None, [HALF_CLASS[half], layer_type(key.get("h"))]))
        shown = {key.get("t"), key.get("h")}
        for corner, layer in CORNERS[half].items():
            if corner == "br" and key.get("h"):
                continue
            text = label(layers[layer][position])
            if text and text not in shown:
                key[corner] = text
                shown.add(text)
        keys.append(key)
    return keys


def is_thumb_pair(combo: dict) -> bool:
    return tuple(combo["p"]) in THUMB_PAIRS


def corner_of(combo: dict) -> str | None:
    layer = combo["l"][0]
    return next((corner for corner, name in CORNERS[half_of(combo["p"][0])].items() if name == layer), None)


def layer_combo_boxes(combos: list) -> list:
    boxes = {}
    for combo in combos:
        corner = corner_of(combo)
        text = label(combo["k"])
        if corner and text:
            positions = tuple(combo["p"])
            box = boxes.setdefault(
                positions,
                {
                    "p": list(positions),
                    "k": {},
                    "type": f"{LAYER_COMBO_TYPE} {HALF_CLASS[half_of(positions[0])]}",
                    "l": [OVERVIEW_LAYER],
                    "a": "bottom",
                    "o": LAYER_COMBO_OFFSET,
                    "w": COMBO_WIDTH,
                    "h": COMBO_HEIGHT,
                    "d": False,
                },
            )
            box["k"][CORNER_SLOTS[corner]] = text
    return list(boxes.values())


def base_combo_boxes(combos: list) -> list:
    stacked: dict[tuple, int] = {}
    placed = []
    for combo in combos:
        if corner_of(combo):
            continue
        positions = tuple(combo["p"])
        index = stacked.get(positions, 0)
        stacked[positions] = index + 1
        key = dict(combo["k"]) if isinstance(combo["k"], dict) else {"t": label(combo["k"]) or ""}
        if layer_type(key.get("h")):
            key["type"] = layer_type(key["h"])
        placed.append(
            {
                "p": list(positions),
                "k": key,
                "l": [OVERVIEW_LAYER],
                "a": combo.get("a", "bottom"),
                "o": combo.get("o", COMBO_FIRST_OFFSET) + COMBO_STEP * index,
                "w": COMBO_WIDTH,
                "h": COMBO_HEIGHT,
                "d": index == 0,
            }
        )
    return placed


def combo_board(layers: dict, combos: list) -> tuple[list, list]:
    keys = {p for combo in combos for p in combo["p"]}
    board = []
    for position, legend in enumerate(layers[BASE_LAYER]):
        if position not in keys:
            board.append({"type": "ghost"})
        else:
            board.append(dict(legend) if isinstance(legend, dict) else {"t": str(legend)})
    stacked: dict[tuple, int] = {}
    placed = []
    for combo in combos:
        positions = tuple(combo["p"])
        index = stacked.get(positions, 0)
        stacked[positions] = index + 1
        key = {"t": label(combo["k"]) or "", "s": combo["l"][0]}
        if isinstance(combo["k"], dict) and combo["k"].get("h"):
            key["h"] = combo["k"]["h"]
        placed.append(
            {
                "p": list(positions),
                "k": key,
                "l": [COMBO_LAYER],
                "a": combo.get("a", DEFAULT_COMBO_SIDE),
                "o": combo.get("o", COMBO_FIRST_OFFSET) + COMBO_STEP * index,
                "w": COMBO_WIDTH,
                "h": COMBO_HEIGHT,
                "d": index == 0,
            }
        )
    return board, placed


def build_overview(parsed: dict) -> dict:
    layers = parsed["layers"]
    combos = parsed.get("combos", [])
    on_thumbs = [c for c in combos if is_thumb_pair(c)]
    elsewhere = [c for c in combos if not is_thumb_pair(c)]
    overlay = layer_combo_boxes(on_thumbs) + base_combo_boxes(on_thumbs)
    result = {
        "layout": parsed["layout"],
        "draw_config": {"footer_text": FOOTER, "combo_w": COMBO_WIDTH, "combo_h": COMBO_HEIGHT},
        "layers": {OVERVIEW_LAYER: overview_layer(layers)},
        "combos": overlay,
    }
    if elsewhere:
        board, placed = combo_board(layers, elsewhere)
        result["layers"][COMBO_LAYER] = board
        result["combos"] += placed
    return result


def cell(value: int) -> str:
    return f"({value})" if value < 0 else str(value)


def spread_thumbs(layout: str, spread: int = THUMB_SPREAD) -> str:
    index = -1

    def widen(match: re.Match) -> str:
        nonlocal index
        index += 1
        direction = OUTER_THUMB_DIRECTION.get(index)
        if direction is None:
            return match.group(0)
        values = [int(token.strip("()")) for token in match.group(2).split()]
        values[X_FIELD] += direction * spread
        values[ROTATION_X_FIELD] += direction * spread
        return match.group(1) + " ".join(f"{cell(v):>5}" for v in values) + match.group(3)

    return LAYOUT_KEY.sub(widen, layout)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parsed", type=Path, help="YAML written by `keymap parse`")
    parser.add_argument("-o", "--output", type=Path, required=True)
    parser.add_argument("--layout", type=Path, required=True, help="the generated physical layout")
    parser.add_argument("--layout-output", type=Path, required=True, help="where to write the layout with the spread thumbs")
    args = parser.parse_args()
    overview = build_overview(yaml.safe_load(args.parsed.read_text()))
    args.output.write_text(yaml.safe_dump(overview, allow_unicode=True, sort_keys=False, default_flow_style=None))
    args.layout_output.write_text(spread_thumbs(args.layout.read_text()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
