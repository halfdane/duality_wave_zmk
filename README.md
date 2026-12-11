# duality_wave_zmk

ZMK firmware for the [duality_wave](https://github.com/halfdane/duality_wave) split keyboard.
Two Seeed XIAO nRF52840, 34 keys, a hand-wired col2row matrix with one diode per key.
The keymap is [Miryoku](https://github.com/manna-harbour/miryoku_zmk) with Colemak-DH, in its 34 key variant.

![Keymap](docs/keymap.svg)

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
| `task setup` | Fetches ZMK, Zephyr and Miryoku into `.workspace`. Needs network. Run it once and after a change of `config/west.yml`. |
| `task gen` | Regenerates the physical layout and the matrix transform. |
| `task check` | Fast checks: the generated layout is current, the unit tests pass. |
| `task test` | `check`, then builds every firmware of `build.yaml`. |
| `task build` | Builds into `build/*.uf2`. `task build -- duality_wave_left` builds one. |
| `task bringup` | Builds the matrix test firmware. |
| `task flash -- <name>` | Copies `build/<name>.uf2` to the XIAO bootloader drive. |
| `task draw` | Draws the keymap into `docs/keymap.svg`. |

## Bring-up: test the wiring

Do this before the bottom plates go on, while the diodes and wires are still reachable.

1. Check every diode with a multimeter in diode mode.
2. `task bringup` builds `build/bringup_left.uf2` and `build/bringup_right.uf2`.
3. Double-tap the reset button of a XIAO and run `task flash -- bringup_left`. Do the same for the right half.
4. Plug in the left half and press every key in an editor.
   The keys type plain QWERTY, in key position order: three rows of ten, then the four thumb keys.
   Holding the left outer thumb key (`thumb_middle`) opens a layer with Bluetooth profiles, the USB and Bluetooth output switch, `&bootloader` and `&sys_reset`.
5. Pair the left half with the host and check that the right half types, too.

The bring-up firmware has USB logging on.
Read it with `tio /dev/ttyACM0`.

## First flash of the real firmware

1. Flash `duality_wave_settings_reset.uf2` to both halves.
2. Flash `duality_wave_left.uf2` to the left half and `duality_wave_right.uf2` to the right half.
3. Remove the keyboard from the host and pair it again.

Repeat step 1 when the halves do not find each other, or when you swap a controller.

## ZMK Studio

The left half carries ZMK Studio.
Press the two outer top row keys (positions 0 and 9) together on the base layer to unlock it.
`config/duality_wave.keymap` is the source of truth.
Do not save changes in Studio: once it has stored a keymap, later edits of the file are ignored until you use Restore Stock Settings.

## How the firmware is put together

- `boards/shields/duality_wave` is the shield: the kscan, the matrix transform and the physical layout.
  `duality_wave-layouts.dtsi` is generated.
  `duality_wave.keymap` in this folder is the bring-up keymap. The file in `config/` takes its place for the real firmware.
- `scripts/gen_layout.py` reads `ergogen/wave.points.yaml` of the duality_wave repository, at the commit pinned in the script.
  It numbers the keys left to right, assigns the matrix cells and writes the physical layout.
  It stops when a thumb key moves to another column, because the wiring would no longer match.
  After a change of the layout, bump the commit in the script and run `task gen`.
- `config/west.yml` pins ZMK (the `v0.3` branch, Zephyr 3.5, board `seeeduino_xiao_ble`) and Miryoku by commit.
- `config/duality_wave.keymap` includes the 34 key mapping and the keymap of Miryoku from the west project.
  Miryoku brings its thumb combos: the left thumb pair is Esc and the Media layer, the right thumb pair is Del and the Fun layer.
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
Miryoku has no licence.
Its files are therefore fetched from its repository at build time and not copied into this one.
