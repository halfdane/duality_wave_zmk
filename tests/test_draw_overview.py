import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from draw_overview import BASE_LAYER, CORNERS, COMBO_STEP, build_overview, combo_board, overview_layer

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
    combos = [{"p": [30, 31], "k": "X", "l": ["Nav"]}, {"p": [30, 31], "k": "Y", "l": ["Num"]}]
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
