import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from draw_overview import (
    BASE_LAYER,
    COMBO_LAYER,
    COMBO_STEP,
    CORNER_SLOTS,
    CORNERS,
    HALF_CLASS,
    LAYER_COMBO_TYPE,
    OUTER_THUMB_DIRECTION,
    OVERVIEW_LAYER,
    THUMB_PAIRS,
    THUMB_SPREAD,
    build_overview,
    cell,
    combo_board,
    overview_layer,
    spread_thumbs,
)

KEY_COUNT = 34
LEFT_KEY = 0
RIGHT_KEY = 5


def layers_named(**overrides) -> dict:
    names = {BASE_LAYER, *CORNERS["left"].values(), *CORNERS["right"].values()}
    layers = {name: [f"{name}{position}" for position in range(KEY_COUNT)] for name in names}
    layers.update(overrides)
    return layers


def test_each_half_shows_the_layers_that_are_active_on_that_half():
    overview = overview_layer(layers_named())
    for half, position in (("left", LEFT_KEY), ("right", RIGHT_KEY)):
        for corner, layer in CORNERS[half].items():
            assert overview[position][corner] == f"{layer}{position}"


def test_a_corner_legend_that_repeats_another_corner_of_the_same_key_is_dropped():
    nav_layer = CORNERS["right"]["tr"]
    button_layer = CORNERS["right"]["br"]
    layers = layers_named()
    layers[button_layer][RIGHT_KEY] = layers[nav_layer][RIGHT_KEY]
    key = overview_layer(layers)[RIGHT_KEY]
    assert "tr" in key and "br" not in key


def test_the_bottom_right_corner_stays_free_where_a_hold_legend_sits():
    base = layers_named()[BASE_LAYER]
    base[LEFT_KEY] = {"t": "A", "h": "Gui"}
    key = overview_layer(layers_named(**{BASE_LAYER: base}))[LEFT_KEY]
    assert "br" not in key and "bl" in key


def test_combos_on_the_same_keys_are_stacked_downwards_and_only_the_first_has_a_dendron():
    combos = [{"p": [0, 9], "k": "X", "l": ["Nav"]}, {"p": [0, 9], "k": "Y", "l": ["Num"]}]
    _, placed = combo_board(layers_named(), combos)
    assert placed[1]["o"] - placed[0]["o"] == COMBO_STEP
    assert [combo["d"] for combo in placed] == [True, False]


def test_a_combo_without_alignment_is_drawn_above_the_overview_board():
    parsed = {"layout": {}, "layers": layers_named(), "combos": [{"p": [0, 9], "k": "S", "l": ["Base"]}]}
    placed = build_overview(parsed)["combos"]
    assert [combo["a"] for combo in placed] == ["top"]


def test_the_offset_of_a_combo_from_the_draw_config_is_kept():
    parsed = {"layout": {}, "layers": layers_named(), "combos": [{"p": [0, 9], "k": "S", "l": ["Base"], "a": "top", "o": 2.5}]}
    placed = build_overview(parsed)["combos"]
    assert [combo["o"] for combo in placed] == [2.5]


def left_pair_combo(layer: str, legend="X") -> dict:
    return {"p": list(THUMB_PAIRS[0]), "k": legend, "l": [layer]}


def test_the_hold_legend_of_a_layer_key_gets_the_class_of_its_half_and_of_that_layer():
    layer = CORNERS["right"]["tl"]
    base = layers_named()[BASE_LAYER]
    base[LEFT_KEY] = {"t": "A", "h": layer}
    key = overview_layer(layers_named(**{BASE_LAYER: base}))[LEFT_KEY]
    assert key["type"].split() == [HALF_CLASS["left"], layer.lower()]


def test_every_key_gets_the_class_of_its_half_and_a_modifier_gets_no_layer_class():
    base = layers_named()[BASE_LAYER]
    base[LEFT_KEY] = {"t": "A", "h": "NotALayer"}
    overview = overview_layer(layers_named(**{BASE_LAYER: base}))
    assert overview[LEFT_KEY]["type"] == HALF_CLASS["left"]
    assert overview[RIGHT_KEY]["type"] == HALF_CLASS["right"]


def test_the_layer_combos_of_a_thumb_pair_share_one_box_with_a_slot_per_corner():
    corners = CORNERS["left"]
    combos = [left_pair_combo(corners["tl"], "A"), left_pair_combo(corners["bl"], "B")]
    overlay = build_overview({"layout": {}, "layers": layers_named(), "combos": combos})["combos"]
    assert len(overlay) == 1
    assert overlay[0]["l"] == [OVERVIEW_LAYER]
    assert overlay[0]["type"].split() == [LAYER_COMBO_TYPE, HALF_CLASS["left"]]
    assert overlay[0]["k"][CORNER_SLOTS["tl"]] == "A" and overlay[0]["k"][CORNER_SLOTS["bl"]] == "B"


def test_a_combo_of_a_thumb_pair_without_a_corner_gets_its_own_box():
    corners = CORNERS["left"]
    combos = [left_pair_combo(corners["tl"], "A"), left_pair_combo(BASE_LAYER, {"t": "Esc", "h": corners["bl"]})]
    overlay = build_overview({"layout": {}, "layers": layers_named(), "combos": combos})["combos"]
    own = [box for box in overlay if LAYER_COMBO_TYPE not in box.get("type", "")]
    assert len(overlay) == 2 and len(own) == 1
    assert own[0]["k"]["type"] == corners["bl"].lower()


def test_combos_away_from_the_thumb_pairs_go_to_the_combo_board_and_there_is_none_without_them():
    layers = layers_named()
    on_board = build_overview({"layout": {}, "layers": layers, "combos": [{"p": [0, 9], "k": "S", "l": ["Base"]}]})
    assert COMBO_LAYER in on_board["layers"]
    without = build_overview({"layout": {}, "layers": layers, "combos": [left_pair_combo(CORNERS["left"]["tl"])]})
    assert COMBO_LAYER not in without["layers"]


def layout_line(x: int, rotation_x: int) -> str:
    return f"<&key_physical_attrs {cell(97)} {cell(91)} {cell(x)} {cell(0)} {cell(-800)} {cell(rotation_x)} {cell(0)}>"


def numbers(line: str) -> list[int]:
    return [int(token) for token in re.findall(r"-?\d+", line)]


def test_only_the_outer_thumbs_move_outwards_when_the_thumbs_are_spread():
    keys = max(OUTER_THUMB_DIRECTION) + 1
    original = [(100 * index, 100 * index + 50) for index in range(keys)]
    layout = "\n".join(layout_line(x, rx) for x, rx in original)
    spread = spread_thumbs(layout).splitlines()
    for index, (x, rx) in enumerate(original):
        shift = OUTER_THUMB_DIRECTION.get(index, 0) * THUMB_SPREAD
        assert numbers(spread[index]) == numbers(layout_line(x + shift, rx + shift))


def test_the_boxes_of_the_two_halves_have_the_class_of_their_half():
    right_pair = list(THUMB_PAIRS[1])
    combos = [left_pair_combo(CORNERS["left"]["tl"]), {"p": right_pair, "k": "X", "l": [CORNERS["right"]["tl"]]}]
    overlay = build_overview({"layout": {}, "layers": layers_named(), "combos": combos})["combos"]
    assert sorted(box["type"].split()[1] for box in overlay) == sorted(HALF_CLASS.values())
