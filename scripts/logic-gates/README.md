# Logic gate sprites

`logic_gates.py` draws the sprites of the logic sandbox from geometry: the eight gates (AND, OR,
NOT, XOR, NAND, NOR, XNOR, BUF), the power source (off and on), and the lamp (off and on). Nothing is
painted by hand, so every sprite shares one line width, one canvas, and one alignment, and any of
them can be drawn again at another size or style.

- Each sprite is a square, transparent PNG of the **body only**, with no pin stubs, so one AND serves
  2, 3, or N inputs. The game draws the pins at the anchors in `gates.json`.
- Lines are **white** by default: the engine's sprite tint colors them (a powered gate, the
  selection). A device that is on uses `--on-color`.

## Regenerating

Needs Python 3 and Pillow (`pip install pillow`).

```bash
python logic_gates.py
```

writes, into `out/`:

- `gate-<name>-<size>.png` for each gate, and `power-off|power-on|lamp-off|lamp-on-<size>.png`;
- `gates.json`: the anchors of each sprite and the options it was drawn with;
- with `--svg`, one SVG per sprite; with `--sheet`, `sheet.png`, every sprite at every size on the
  engine's background, to compare.

## Options

| Option | Default | What it changes |
|---|---|---|
| `--out <folder>` | `out` | Where the files go |
| `--sizes 32,64,128` | `32,64,128` | Pixel sizes; the engine's mipmaps make the largest enough for the world, small ones are for the hotbar |
| `--gates <list>` | `all` | Which sprites: names separated by commas, or `gates`, `devices`, `all` |
| `--stroke 0.06` | `0.06` | Line width, as a fraction of the size |
| `--min-stroke 1.6` | `1.6` | Thinnest line in pixels, so 32 px icons stay legible |
| `--color #ffffff` | white | Line color |
| `--fill none` | none | Body fill, for example `#1b2030` to hide links passing behind a gate |
| `--on-color #ffd24a` | yellow | A device that is on |
| `--margin 0.12` | `0.12` | Empty border around the body |
| `--height 0.56` | `0.56` | Height of a gate's body |
| `--bubble 0.06` | `0.06` | Radius of the inverting bubble (NAND, NOR, XNOR, NOT) |
| `--xor-gap 0.08` | `0.08` | Gap between the two back curves of XOR and XNOR |
| `--back-curve 0.18` | `0.18` | How deep the back of OR, NOR, XOR, and XNOR curves in |

## Example: XNOR

```bash
# Only XNOR, at 128 px, as it is by default.
python logic_gates.py --gates xnor --sizes 128

# A larger bubble and a wider gap between the back curves.
python logic_gates.py --gates xnor --sizes 128 --bubble 0.09 --xor-gap 0.12

# Thin lines and a deeper back.
python logic_gates.py --gates xnor --sizes 128 --stroke 0.035 --back-curve 0.3

# Filled, light blue, taller.
python logic_gates.py --gates xnor --sizes 128 --fill "#1b2030" --color "#9fd3ff" --height 0.66
```

Options apply to every sprite drawn in that run; to keep the set consistent, draw them all with the
same options (`python logic_gates.py <options> --sheet`) and look at `sheet.png`.

## gates.json

Coordinates are in units of the sprite, 0 to 1, Y down, the same at every size.

- `sides`: one entry per side that has pins, `[side, sets]`, with sides numbered 0 top, 1 left,
  2 bottom, 3 right. For a side that takes inputs, `sets[n - 1]` holds the `n` points where `n`
  input pins meet the body, from 1 to 4 (NOT and BUF: 1 only); on curved backs and edges the points
  follow the outline. `[side, []]` is the side of the one output. A side that is not listed has no
  pins: the lamp takes one input at the bottom, the power source has only its output on the right.
- `output`: where the output pin starts, after the bubble when there is one.
- `body`: the body's box, `[x, y, width, height]`, for hit tests.
- `png` and `svg`: the sprite's files. `png` holds `{size}`, which stands for each of
  `options.sizes` (`gate-and-{size}.png` is `gate-and-32.png`, `gate-and-64.png`, ...); gates are
  prefixed `gate-`, devices are not.

Rotating or mirroring a sprite in the game moves its anchors with it: transform them as the sprite
is transformed, and the sides follow (a gate mirrored horizontally has its output on the left).

Large sizes (`--sizes 256,512,1024`) are drawn the same way; the script draws them at a smaller
supersampling factor, so all twelve sprites at 1024 px take about five seconds.
