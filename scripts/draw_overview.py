#!/usr/bin/env python3
"""Merge the layers of a parsed keymap-drawer YAML into one overview picture.

The base layer carries the legends of the other layers in the corners of each key.
The left half shows the layers that are active on the left half, the right half those of the right half.
All combos go onto an extra board, stacked per thumb pair.
"""

import argparse
import sys
from pathlib import Path

import yaml

LEFT_POSITIONS = {*range(0, 5), *range(10, 15), *range(20, 25), 30, 31}
CORNERS = {
    "left": {"tl": "Fun", "tr": "Sym", "bl": "Num", "br": "Button"},
    "right": {"tl": "Media", "tr": "Nav", "bl": "Mouse", "br": "Button"},
}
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
KEY_HEIGHT = 56.0
DEFAULT_COMBO_SIDE = "top"
COMBO_WIDTH = 66
COMBO_HEIGHT = 32
COMBO_FIRST_OFFSET = 0.6
COMBO_STEP = (COMBO_HEIGHT + 4) / KEY_HEIGHT
FOOTER = "left | right half:   ↖ Fun | Media   ↗ Sym | Nav   ↙ Num | Mouse   ↘ Button"


def label(legend) -> str | None:
    if isinstance(legend, dict):
        if legend.get("type") in {"trans", "held"}:
            return None
        legend = legend.get("t", "")
    text = str(legend)
    return SHORT_LABELS.get(text, text) or None


def overview_layer(layers: dict) -> list:
    keys = []
    for position, legend in enumerate(layers[BASE_LAYER]):
        key = dict(legend) if isinstance(legend, dict) else {"t": str(legend)}
        shown = {key.get("t"), key.get("h")}
        half = "left" if position in LEFT_POSITIONS else "right"
        for corner, layer in CORNERS[half].items():
            if corner == "br" and key.get("h"):
                continue
            text = label(layers[layer][position])
            if text and text not in shown:
                key[corner] = text
                shown.add(text)
        keys.append(key)
    return keys


def combo_board(layers: dict, combos: list) -> tuple[list, list]:
    thumbs = {p for combo in combos for p in combo["p"]}
    board = []
    for position, legend in enumerate(layers[BASE_LAYER]):
        if position not in thumbs:
            board.append({"type": "ghost"})
        else:
            board.append(dict(legend) if isinstance(legend, dict) else {"t": str(legend)})
    stacked: dict[tuple, int] = {}
    placed = []
    for combo in combos:
        positions = tuple(combo["p"])
        index = stacked.get(positions, 0)
        stacked[positions] = index + 1
        layer = combo["l"][0]
        legend = combo["k"]
        key = {"t": label(legend) or "", "s": layer}
        if isinstance(legend, dict) and legend.get("h"):
            key["h"] = legend["h"]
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
    board, combos = combo_board(layers, parsed.get("combos", []))
    return {
        "layout": parsed["layout"],
        "draw_config": {"footer_text": FOOTER},
        "layers": {OVERVIEW_LAYER: overview_layer(layers), COMBO_LAYER: board},
        "combos": combos,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parsed", type=Path, help="YAML written by `keymap parse`")
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args()
    overview = build_overview(yaml.safe_load(args.parsed.read_text()))
    args.output.write_text(yaml.safe_dump(overview, allow_unicode=True, sort_keys=False, default_flow_style=None))
    return 0


if __name__ == "__main__":
    sys.exit(main())
