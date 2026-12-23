# duality_wave_zmk

ZMK firmware for the [duality_wave](https://github.com/halfdane/duality_wave) split keyboard.
Two Seeed XIAO nRF52840, 34 keys, a hand-wired col2row matrix with one diode per key.
The keymap is Colemak-DH with home-row mods and layers, in the spirit of [Miryoku](https://github.com/manna-harbour/miryoku), written from scratch for 34 keys.

![Keymap overview](docs/overview.svg)

[The same keymap, one picture per layer.](docs/keymap.svg)

## Hardware

| Net | Pad | | Net | Pad |
| --- | --- | --- | --- | --- |
| col 1 (inner) | D0 | | row 1 (top) | D7 |
| col 2 (index) | D1 | | row 2 (home) | D8 |
| col 3 (middle) | D4 | | row 3 (bottom) | D9 |
| col 4 (ring) | D5 | | row 4 (thumbs) | D10 |
| col 5 (pinky) | D6 | | | |

Both halves use the same pads.
The thumb keys sit in the columns 1 (`thumb_reachy`) and 2 (`thumb_middle`).
The left half is the central, the right half is the peripheral.
The XIAO gets its side when you flash it.

## Tasks

Run `direnv allow` or `nix develop` first.

| Task | What it does |
| --- | --- |
| `task setup` | Fetches ZMK and Zephyr into `.workspace`. Needs network. Run it once and after a change of `config/west.yml`. |
| `task gen` | Regenerates the physical layout and the matrix transform. |
| `task check` | Fast checks: the generated layout is current, the unit tests pass. |
| `task test` | `check`, then builds every firmware of `build.yaml`. |
| `task build` | Runs `setup` when needed, then builds into `build/*.uf2`. `task build -- duality_wave_left` builds one. |
| `task left`, `task right`, `task reset` | Flash the left half, the right half or the settings reset. Each runs `setup` and the build first when they are missing or out of date, then copies the `.uf2` to the XIAO. |
| `task draw` | Draws the keymap into `docs/keymap.svg` (one picture per layer) and `docs/overview.svg` (all layers in one). Labels, colours and combo placement come from `draw/config.yaml`, the overview is merged by `scripts/draw_overview.py`. |

When the XIAO is not in the bootloader, the flash tasks ask you to double-tap the reset button and wait up to 60 s.
They mount the `XIAO-SENSE` drive themselves with `udisksctl`.
Connect only the half you flash.

## First flash of the real firmware

1. Run `task reset` with each half connected in turn.
2. Run `task left` with the left half connected and `task right` with the right half connected.
3. Remove the keyboard from the host and pair it again.

Repeat step 1 when the halves do not find each other, or when you swap a controller.

## Keymap

In the overview picture the corners of each key show the other layers, named in its footer.
Every layer has its own colour, used for its hold label, its corner legends, its slot in the box between the thumbs and its name in the footer.
The box between the two thumbs of a pair shows what both thumbs together do on each layer that is active on that half, for example Func, Sym, Num and Button on the left half, whose layers the right thumbs hold.
The thumbs are spread apart in the picture to make room for it.
The two bootloader keys and the home-row mods of the inactive half are left out of it.
Combos that are not on a thumb pair, for example the Studio unlock, are listed on the Combos board below it.

Key positions are numbered left half then right half, row by row (10 per row), then the thumbs 30 to 33.

| Thumb | Position | Tap | Hold |
| --- | --- | --- | --- |
| left outer | 30 | Space | Nav |
| left inner | 31 | Tab | Media |
| right inner | 32 | Return | Sym |
| right outer | 33 | Backspace | Num |

The two left thumbs together are Esc on tap and Mouse on hold, the two right thumbs together are Del on tap and Func on hold (combos, both thumbs pressed within 75 ms).
The two inner home keys G and M together (positions 14 and 15, within 35 ms) are Caps word, and Shift with them gives a real Caps Lock.
Z and slash open the Button layer on hold (250 ms, and they still type the letter when released without another key).

Home-row mods are GUI, Alt, Ctrl, Shift from the pinky to the index finger on both hands.
X and dot hold AltGr.
A home-row key becomes a modifier only when the next key is on the other hand or a thumb (`hold-trigger-key-positions`).
Same-hand and rolling presses always type letters, so use the mod of the other hand for same-hand shortcuts.
The numbers (280 ms term, 175 ms quick tap, 150 ms prior idle) are the starting point and need tuning on the real keyboard.

Each layer has its third thumb function on a combo of the two thumbs of the active half:

| Layer | Combo |
| --- | --- |
| Nav | Del |
| Mouse, Button | Mouse button 3 |
| Media | Mute |
| Num | Dot |
| Sym | Opening parenthesis |
| Func | Menu key |

Layer locks and default layer switching do not exist.
Each half has a `&bootloader` key: Nav, position 0 (left half), and Num, position 9 (right half).
ZMK runs the reset on the half where the key was pressed.
Undo and redo are Ctrl+Z and Ctrl+Shift+Z.
Copy, paste and cut are Ctrl+Insert, Shift+Insert and Shift+Delete, which work in terminals, too.

## Which half to flash

The left half is the central: it runs the keymap, the hold-taps, the combos and the pointing behaviours.
After a change to anything in `config/keymap/` or to `config/duality_wave_left.conf`, flash only the left half.
Flash both halves after a change of the shield (pins, matrix, kscan), of `Kconfig.defconfig` or of `config/duality_wave.conf`.
Flash the settings reset to both halves first when the halves stop finding each other.

## Scrolling

Scroll keys are on the Mouse layer, on the bottom row of the right hand.
Smooth scrolling is on (`CONFIG_ZMK_POINTING_SMOOTH_SCROLLING`), so the host scrolls in fine steps instead of whole notches.
`ZMK_POINTING_DEFAULT_SCRL_VAL` in `config/duality_wave.keymap` is the scroll speed in 1/16 notch per second.

## ZMK Studio

The left half carries ZMK Studio.
Press the two outer top row keys (positions 0 and 9) together on the base layer to unlock it.
`config/duality_wave.keymap` is the source of truth.
Do not save changes in Studio: once it has stored a keymap, later edits of the file are ignored until you use Restore Stock Settings.

## Layer HUD

The left half sends the active layer and the pressed key positions to [zmk-layer-hud](https://github.com/rafaelromao/zmk-layer-hud), over USB (snippet `layer-hud-usb-uart`) and over BLE.
The node is in `config/keymap/layer_signal.dtsi`, the module is pinned in `config/west.yml`.
On the host run `zmk-layer-hud import github.com/halfdane/duality_wave_zmk`, then `zmk-layer-hud start`.

## How the firmware is put together

- `boards/shields/duality_wave` is the shield: the kscan, the matrix transform and the physical layout.
  `duality_wave-layouts.dtsi` is generated.
- `scripts/gen_layout.py` reads `ergogen/wave.points.yaml` of the duality_wave repository, at the commit pinned in the script.
  It numbers the keys left to right, assigns the matrix cells and writes the physical layout.
  It stops when a thumb key moves to another column, because the wiring would no longer match.
  After a change of the layout, bump the commit in the script and run `task gen`.
- `config/west.yml` pins ZMK (`main`, Zephyr 4.1, board `xiao_ble//zmk`) by commit.
- `config/duality_wave.keymap` includes the files in `config/keymap/`:
  `positions.h` (key positions and layer numbers), `behaviors.dtsi`, `layers.dtsi` and `combos.dtsi`.
- `scripts/build.py` runs the same `west build` as the GitHub Actions workflow of ZMK.
  `build.yaml` is the matrix for both.

## Power

The firmware leaves the charge current of the XIAO alone.
The XIAO then charges the battery with about 50 mA.
ZMK has no setting for it.
A `gpio-hog` on P0.13 selects 100 mA, see the wiki of Seeed.
Only use it with a battery of 200 mAh or more.

## Licence

MIT, see `LICENSE`.
