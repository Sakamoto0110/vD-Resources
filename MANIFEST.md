# Manifest

Inventory of this repository: **94 curated files** across **8 categories**, plus **20 raw originals** and **1 declared source**.

Generated `2026-12-31` by [`tools/gen_manifest.py`](tools/gen_manifest.py). Do not edit the tables by hand -- edit [`manifest.json`](manifest.json) and re-run the script.

Curated names follow `<family>-<variant>[-<modifier>].<ext>`, lowercase kebab-case. See the [README](README.md#naming) for the rules.

## Categories

| Category | Count | Contents |
|---|---|---|
| [`data/`](data) | 1 file | Data files that describe other assets -- coordinates, anchors, generation options. Not art and not images: a sprite's pin anchors and hit box live here while the sprite itself lives in `sprites/`. |
| [`fonts/`](fonts) | 7 files | Typefaces for embedding in an application, with the licence text that has to travel with them. Only static instances with TrueType (`glyf`) outlines are kept: that is what a minimal rasteriser such as stb_truetype can read, where OpenType/CFF outlines and variable-font axes are not. Where an item records a `license_file`, `vdr cp` copies it alongside automatically. |
| [`images/`](images) | 1 file | Bitmaps that are not our own marks: third-party brand images we are allowed to show (each item says under which terms). |
| [`logos/`](logos) | 5 files | The nekolib cat mark as a transparent PNG, one file per color variant. All are 838x855 with alpha and share the same silhouette, so they are drop-in swaps for each other. |
| [`scripts/`](scripts) | 1 file | Generators, kept because the assets they produce are only reproducible with them. One subfolder per script, holding the script and a `README.md` documenting every option -- the README is deliberately not a manifest item, since it is prose for a human and the manifest indexes assets. Any item elsewhere whose derivation reads `generated` names its script here as its source. |
| [`sprites/`](sprites) | 60 files | Game sprites: square, transparent PNGs meant to be drawn by an engine rather than looked at. The logic set is white-stroked on purpose so a runtime sprite tint can color it. Each size is a separate file because each is drawn and supersampled at its own resolution -- reducing the largest is not equivalent (about 10/255 mean channel difference against the native 32 px), so regenerate with the script's `--sizes` rather than scaling these. |
| [`vectors/`](vectors) | 12 files | Resolution-independent masters. Where a raster set was generated from geometry, the SVG is the shape with no size chosen yet; to get a raster at a new size, re-run the generator rather than scaling a PNG. |
| [`windows_icons/`](windows_icons) | 7 files | Multi-resolution `.ico` files for Windows apps -- WPF/WinForms `<ApplicationIcon>`, Win32 resource scripts, shortcuts. Every icon carries 16/32/48/64/128/256 px frames at 32bpp. The neko set stores BMP below 256 and PNG at 256 (the layout legacy Win32 icon loaders can read); `pixie.ico` is PNG-compressed at every size, which anything from Vista on reads fine. Note the neko mark is drawn with hairline strokes: below ~32px it thins out badly, so prefer a solid glyph if you need a tray icon. |
| [`raw/`](raw) | 20 files | originals, listed at the end |

Plus **1 source** — large artifacts that are declared rather than stored, listed at the end. They are not in this repo: `vdr fetch <alias>` downloads one into a local cache git never sees.

## Sets

Files that came from one source and belong together. A set spans categories by nature -- a logic gate is a PNG and an SVG and a row in a JSON -- so the folders cannot show it and this table does. `vdr sets` prints the same thing, and `vdr info` on any member names its set.

| Set | From | Members | Spread across |
|---|---|---|---|
| `Neko_Logo_Gray75_AA` | [`Neko_Logo_Gray75_AA.png`](raw/neko-logo/Neko_Logo_Gray75_AA.png) | 2 | `logos/` 1 · `windows_icons/` 1 |
| `Neko_Logo_White` | [`Neko_Logo_White.png`](raw/neko-logo/Neko_Logo_White.png) | 2 | `logos/` 1 · `windows_icons/` 1 |
| `logic-gates` | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) | 73 | `data/` 1 · `sprites/` 60 · `vectors/` 12 |

## Packs

Third-party bundles, held whole. Nobody curated these file by file -- one library alone repeats `idle.png` nineteen times -- so a pack is one row here and its own `inventory.json` carries the per-sprite detail. Inside, a sprite is addressed by section and path, not by a global alias.

| Pack | Sprites | Animated | Tagged | Formats | Sections | Size | Licence |
|---|---|---|---|---|---|---|---|
| [`megapack`](packs/megapack) | 1031 | 641 (18 with a checked cut) | 159 of 160 folders | aseprite 14 · gif 20 · png 997 | 5 | 7.9 MB | Commercial — 'MEGA BUNDLE Forest, Cat, Ui user interface, Animals' by ToffeeCraft, purchased 2026-11-13. Vendor terms not captured: check the product page before redistributing this folder or shipping the art. |
| [`sprites-free`](packs/sprites-free) | 367 | 292 (246 with a checked cut) | 53 of 58 folders | aseprite 3 · gif 44 · png 320 | 26 | 13.5 MB | Mixed and unrecorded — separately authored free packs (Monster Pack series, PixelHorse, Canines, and others), each under its own terms, none of which shipped a licence file. Treat per subfolder; this is not one grant. |
| [`topdown-basic`](packs/topdown-basic) | 12 | — | 2 of 3 folders | png 12 | 1 | 2.5 MB | Unknown — Cainos 'Pixel Art Top Down - Basic' v1.2.3, obtained free; vendor terms not captured (docs.cainos.net/pixel-art-top-down-basic) |

- **megapack** -- The ToffeeCraft mega bundle: five sections -- AnimalPack (461), CatMegaBundle (203), EnvironmentPack (179), BONUS (170) and UI Bundle (18). Mostly PNG, with 20 animated GIFs and 14 .aseprite sources. The paid one, and the only pack here whose terms are tied to a specific purchase.
- **sprites-free** -- A collection of free sprite packs gathered from several authors: the Monster Pack series, PixelHorse, Canines, Golem, and about twenty more, each in its own folder. 320 PNG, 44 animated GIF, 3 .aseprite. Because the authors differ, so do the terms -- check the subfolder before shipping anything from here.
- **topdown-basic** -- Cainos' top-down starter tileset: eleven 512x512 texture sheets under `Texture/` plus a scene overview. The only pack here that is tiles rather than characters.

## Materials

PBR materials, one row each. A material is a folder of maps plus its own `material.json`, which says what each map is, its colour space, and which way the normal map's green channel points -- the facts that break a material silently when guessed. Only the variant in the *repo* column is committed; the rest are declared by sha256 and held in the local cache: `vdr fetch <alias>` fills it, `vdr cp <alias> <dir> --res 4k` copies one out.

| | Material | Maps | In the repo | Local only | Normal | Licence |
|---|---|---|---|---|---|---|
| <img src="materials/polyhaven/brick-wall-001/JPG/2k/brick-wall-001_2k_basecolor.jpg" width="48"> | [`brick-wall-001`](materials/polyhaven/brick-wall-001) | ao arm basecolor height normal roughness | 2k JPG, 5.7 MB | 4k JPG · 4k PNG, 136.1 MB | opengl | CC0 1.0 -- Poly Haven dedicates its assets to the public domain; no attribution required |
| <img src="materials/scifi-vol3/floor-tile-1/JPG/2k/floor-tile-1_2k_basecolor.jpg" width="48"> | [`floor-tile-1`](materials/scifi-vol3/floor-tile-1) | ao basecolor edge height metallic normal roughness | 2k JPG, 10.1 MB | 1k JPG · 4k JPG · 1k PNG · 2k PNG · 4k PNG, 154.9 MB | opengl | Free for personal and commercial projects; attribution appreciated, not required. May not be resold or redistributed on other platforms without significant modification, so this store has to stay private. ([text](materials/scifi-vol3/scifi-vol3-readme.txt)) |
| <img src="materials/scifi-vol3/organic-tech-1/JPG/2k/organic-tech-1_2k_basecolor.jpg" width="48"> | [`organic-tech-1`](materials/scifi-vol3/organic-tech-1) | ao basecolor edge height metallic normal roughness | 2k JPG, 12.0 MB | 1k JPG · 4k JPG · 1k PNG · 2k PNG · 4k PNG, 168.2 MB | directx | Free for personal and commercial projects; attribution appreciated, not required. May not be resold or redistributed on other platforms without significant modification, so this store has to stay private. ([text](materials/scifi-vol3/scifi-vol3-readme.txt)) |
| <img src="materials/scifi-vol3/organic-wall-1/JPG/2k/organic-wall-1_2k_basecolor.jpg" width="48"> | [`organic-wall-1`](materials/scifi-vol3/organic-wall-1) | ao basecolor edge height metallic normal roughness | 2k JPG, 7.8 MB | 1k JPG · 4k JPG · 1k PNG · 2k PNG · 4k PNG, 141.1 MB | directx | Free for personal and commercial projects; attribution appreciated, not required. May not be resold or redistributed on other platforms without significant modification, so this store has to stay private. ([text](materials/scifi-vol3/scifi-vol3-readme.txt)) |
| <img src="materials/scifi-vol3/scifi-panel-1/JPG/2k/scifi-panel-1_2k_basecolor.jpg" width="48"> | [`scifi-panel-1`](materials/scifi-vol3/scifi-panel-1) | ao basecolor edge height metallic normal roughness | 2k JPG, 8.2 MB | 1k JPG · 4k JPG · 1k PNG · 2k PNG · 4k PNG, 132.3 MB | directx | Free for personal and commercial projects; attribution appreciated, not required. May not be resold or redistributed on other platforms without significant modification, so this store has to stay private. ([text](materials/scifi-vol3/scifi-vol3-readme.txt)) |
| <img src="materials/scifi-vol3/scifi-panel-2/JPG/2k/scifi-panel-2_2k_basecolor.jpg" width="48"> | [`scifi-panel-2`](materials/scifi-vol3/scifi-panel-2) | ao basecolor edge height metallic normal roughness | 2k JPG, 7.6 MB | 1k JPG · 4k JPG · 1k PNG · 2k PNG · 4k PNG, 130.9 MB | directx | Free for personal and commercial projects; attribution appreciated, not required. May not be resold or redistributed on other platforms without significant modification, so this store has to stay private. ([text](materials/scifi-vol3/scifi-vol3-readme.txt)) |

- **brick-wall-001** -- Weathered red brick wall in running bond: bricks from orange-red to near black, some with flaking white residue, in grey-brown mortar. One tile covers 3 x 3 m. _Its arm map packs ambient occlusion, roughness and metallic in R, G, B, glTF's order; metallic is zero throughout._
- **floor-tile-1** -- Dark grey metal floor tiles on a square grid, with blue and violet light strips painted along some of the seams. _Its normal map is OpenGL (Y+), unlike the other four in this collection, and its vectors decode to length 0.53: normalise after sampling. The glowing lines are painted into the basecolor: there is no emissive map, so in an engine they read as bright paint, not light. Most of the PNG variants carry an sRGB tag even on linear maps -- take the colour space from material.json, not from the file._
- **organic-tech-1** -- Dark blue-grey cells set in raised blue and violet webbing, crossed by segmented black tubes. _Normal map is DirectX (Y-). The glowing lines are painted into the basecolor: there is no emissive map, so in an engine they read as bright paint, not light. Most of the PNG variants carry an sRGB tag even on linear maps -- take the colour space from material.json, not from the file._
- **organic-wall-1** -- Dark red-brown fleshy relief with glowing orange-red cracks running diagonally and oval pods embedded in it. _Normal map is DirectX (Y-). The glowing lines are painted into the basecolor: there is no emissive map, so in an engine they read as bright paint, not light. Most of the PNG variants carry an sRGB tag even on linear maps -- take the colour space from material.json, not from the file._
- **scifi-panel-1** -- Dark grey metal panel with thin cyan and violet circuit-like lines, a ring and small display blocks. _Normal map is DirectX (Y-). The glowing lines are painted into the basecolor: there is no emissive map, so in an engine they read as bright paint, not light. Most of the PNG variants carry an sRGB tag even on linear maps -- take the colour space from material.json, not from the file._
- **scifi-panel-2** -- Weathered dark metal hatch: four inset plates, yellow and black hazard stripes along top and bottom, and the words HATCH PANEL and WARNING in gold. _Carries text, so it reads as one panel rather than a surface to tile across a wall. Normal map is DirectX (Y-). Most of the PNG variants carry an sRGB tag even on linear maps -- take the colour space from material.json, not from the file._

## Aliases

What to call a file when asking for it. Each one addresses exactly one file — to reach a *group*, use tags instead. Every file answers to its own filename; the short names below are the convenient ones.

| Alias | File |
|---|---|
| `brick-wall-001` | [`materials/polyhaven/brick-wall-001`](materials/polyhaven/brick-wall-001) |
| `floor-tile-1` | [`materials/scifi-vol3/floor-tile-1`](materials/scifi-vol3/floor-tile-1) |
| `gate-and-128.png` | [`sprites/gate-and-128.png`](sprites/gate-and-128.png) |
| `gate-and-256.png` | [`sprites/gate-and-256.png`](sprites/gate-and-256.png) |
| `gate-and-32.png` | [`sprites/gate-and-32.png`](sprites/gate-and-32.png) |
| `gate-and-512.png` | [`sprites/gate-and-512.png`](sprites/gate-and-512.png) |
| `gate-and-64.png` | [`sprites/gate-and-64.png`](sprites/gate-and-64.png) |
| `gate-and.svg` | [`vectors/gate-and.svg`](vectors/gate-and.svg) |
| `gate-buf-128.png` | [`sprites/gate-buf-128.png`](sprites/gate-buf-128.png) |
| `gate-buf-256.png` | [`sprites/gate-buf-256.png`](sprites/gate-buf-256.png) |
| `gate-buf-32.png` | [`sprites/gate-buf-32.png`](sprites/gate-buf-32.png) |
| `gate-buf-512.png` | [`sprites/gate-buf-512.png`](sprites/gate-buf-512.png) |
| `gate-buf-64.png` | [`sprites/gate-buf-64.png`](sprites/gate-buf-64.png) |
| `gate-buf.svg` | [`vectors/gate-buf.svg`](vectors/gate-buf.svg) |
| `gate-nand-128.png` | [`sprites/gate-nand-128.png`](sprites/gate-nand-128.png) |
| `gate-nand-256.png` | [`sprites/gate-nand-256.png`](sprites/gate-nand-256.png) |
| `gate-nand-32.png` | [`sprites/gate-nand-32.png`](sprites/gate-nand-32.png) |
| `gate-nand-512.png` | [`sprites/gate-nand-512.png`](sprites/gate-nand-512.png) |
| `gate-nand-64.png` | [`sprites/gate-nand-64.png`](sprites/gate-nand-64.png) |
| `gate-nand.svg` | [`vectors/gate-nand.svg`](vectors/gate-nand.svg) |
| `gate-nor-128.png` | [`sprites/gate-nor-128.png`](sprites/gate-nor-128.png) |
| `gate-nor-256.png` | [`sprites/gate-nor-256.png`](sprites/gate-nor-256.png) |
| `gate-nor-32.png` | [`sprites/gate-nor-32.png`](sprites/gate-nor-32.png) |
| `gate-nor-512.png` | [`sprites/gate-nor-512.png`](sprites/gate-nor-512.png) |
| `gate-nor-64.png` | [`sprites/gate-nor-64.png`](sprites/gate-nor-64.png) |
| `gate-nor.svg` | [`vectors/gate-nor.svg`](vectors/gate-nor.svg) |
| `gate-not-128.png` | [`sprites/gate-not-128.png`](sprites/gate-not-128.png) |
| `gate-not-256.png` | [`sprites/gate-not-256.png`](sprites/gate-not-256.png) |
| `gate-not-32.png` | [`sprites/gate-not-32.png`](sprites/gate-not-32.png) |
| `gate-not-512.png` | [`sprites/gate-not-512.png`](sprites/gate-not-512.png) |
| `gate-not-64.png` | [`sprites/gate-not-64.png`](sprites/gate-not-64.png) |
| `gate-not.svg` | [`vectors/gate-not.svg`](vectors/gate-not.svg) |
| `gate-or-128.png` | [`sprites/gate-or-128.png`](sprites/gate-or-128.png) |
| `gate-or-256.png` | [`sprites/gate-or-256.png`](sprites/gate-or-256.png) |
| `gate-or-32.png` | [`sprites/gate-or-32.png`](sprites/gate-or-32.png) |
| `gate-or-512.png` | [`sprites/gate-or-512.png`](sprites/gate-or-512.png) |
| `gate-or-64.png` | [`sprites/gate-or-64.png`](sprites/gate-or-64.png) |
| `gate-or.svg` | [`vectors/gate-or.svg`](vectors/gate-or.svg) |
| `gate-xnor-128.png` | [`sprites/gate-xnor-128.png`](sprites/gate-xnor-128.png) |
| `gate-xnor-256.png` | [`sprites/gate-xnor-256.png`](sprites/gate-xnor-256.png) |
| `gate-xnor-32.png` | [`sprites/gate-xnor-32.png`](sprites/gate-xnor-32.png) |
| `gate-xnor-512.png` | [`sprites/gate-xnor-512.png`](sprites/gate-xnor-512.png) |
| `gate-xnor-64.png` | [`sprites/gate-xnor-64.png`](sprites/gate-xnor-64.png) |
| `gate-xnor.svg` | [`vectors/gate-xnor.svg`](vectors/gate-xnor.svg) |
| `gate-xor-128.png` | [`sprites/gate-xor-128.png`](sprites/gate-xor-128.png) |
| `gate-xor-256.png` | [`sprites/gate-xor-256.png`](sprites/gate-xor-256.png) |
| `gate-xor-32.png` | [`sprites/gate-xor-32.png`](sprites/gate-xor-32.png) |
| `gate-xor-512.png` | [`sprites/gate-xor-512.png`](sprites/gate-xor-512.png) |
| `gate-xor-64.png` | [`sprites/gate-xor-64.png`](sprites/gate-xor-64.png) |
| `gate-xor.svg` | [`vectors/gate-xor.svg`](vectors/gate-xor.svg) |
| `gates.json` | [`data/gates.json`](data/gates.json) |
| `inter` | [`fonts/inter-regular.ttf`](fonts/inter-regular.ttf) |
| `inter-bold.ttf` | [`fonts/inter-bold.ttf`](fonts/inter-bold.ttf) |
| `inter-license.txt` | [`fonts/inter-license.txt`](fonts/inter-license.txt) |
| `inter-regular.ttf` | [`fonts/inter-regular.ttf`](fonts/inter-regular.ttf) |
| `lamp-off-128.png` | [`sprites/lamp-off-128.png`](sprites/lamp-off-128.png) |
| `lamp-off-256.png` | [`sprites/lamp-off-256.png`](sprites/lamp-off-256.png) |
| `lamp-off-32.png` | [`sprites/lamp-off-32.png`](sprites/lamp-off-32.png) |
| `lamp-off-512.png` | [`sprites/lamp-off-512.png`](sprites/lamp-off-512.png) |
| `lamp-off-64.png` | [`sprites/lamp-off-64.png`](sprites/lamp-off-64.png) |
| `lamp-off.svg` | [`vectors/lamp-off.svg`](vectors/lamp-off.svg) |
| `lamp-on-128.png` | [`sprites/lamp-on-128.png`](sprites/lamp-on-128.png) |
| `lamp-on-256.png` | [`sprites/lamp-on-256.png`](sprites/lamp-on-256.png) |
| `lamp-on-32.png` | [`sprites/lamp-on-32.png`](sprites/lamp-on-32.png) |
| `lamp-on-512.png` | [`sprites/lamp-on-512.png`](sprites/lamp-on-512.png) |
| `lamp-on-64.png` | [`sprites/lamp-on-64.png`](sprites/lamp-on-64.png) |
| `lamp-on.svg` | [`vectors/lamp-on.svg`](vectors/lamp-on.svg) |
| `logic-gates` | [`scripts/logic-gates/logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| `logic_gates.py` | [`scripts/logic-gates/logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| `megapack` | [`packs/megapack`](packs/megapack) |
| `neko` | [`windows_icons/neko-purple.ico`](windows_icons/neko-purple.ico) |
| `neko-blue` | [`windows_icons/neko-blue.ico`](windows_icons/neko-blue.ico) |
| `neko-blue.ico` | [`windows_icons/neko-blue.ico`](windows_icons/neko-blue.ico) |
| `neko-blue.png` | [`logos/neko-blue.png`](logos/neko-blue.png) |
| `neko-gray` | [`windows_icons/neko-gray.ico`](windows_icons/neko-gray.ico) |
| `neko-gray.ico` | [`windows_icons/neko-gray.ico`](windows_icons/neko-gray.ico) |
| `neko-gray.png` | [`logos/neko-gray.png`](logos/neko-gray.png) |
| `neko-purple` | [`windows_icons/neko-purple.ico`](windows_icons/neko-purple.ico) |
| `neko-purple-light` | [`windows_icons/neko-purple-light.ico`](windows_icons/neko-purple-light.ico) |
| `neko-purple-light.ico` | [`windows_icons/neko-purple-light.ico`](windows_icons/neko-purple-light.ico) |
| `neko-purple-light.png` | [`logos/neko-purple-light.png`](logos/neko-purple-light.png) |
| `neko-purple.ico` | [`windows_icons/neko-purple.ico`](windows_icons/neko-purple.ico) |
| `neko-purple.png` | [`logos/neko-purple.png`](logos/neko-purple.png) |
| `neko-white` | [`windows_icons/neko-white.ico`](windows_icons/neko-white.ico) |
| `neko-white.ico` | [`windows_icons/neko-white.ico`](windows_icons/neko-white.ico) |
| `neko-white.png` | [`logos/neko-white.png`](logos/neko-white.png) |
| `nk57` | [`fonts/nk57-monospace-regular.ttf`](fonts/nk57-monospace-regular.ttf) |
| `nk57-monospace-bold-italic.ttf` | [`fonts/nk57-monospace-bold-italic.ttf`](fonts/nk57-monospace-bold-italic.ttf) |
| `nk57-monospace-bold.ttf` | [`fonts/nk57-monospace-bold.ttf`](fonts/nk57-monospace-bold.ttf) |
| `nk57-monospace-italic.ttf` | [`fonts/nk57-monospace-italic.ttf`](fonts/nk57-monospace-italic.ttf) |
| `nk57-monospace-regular.ttf` | [`fonts/nk57-monospace-regular.ttf`](fonts/nk57-monospace-regular.ttf) |
| `organic-tech-1` | [`materials/scifi-vol3/organic-tech-1`](materials/scifi-vol3/organic-tech-1) |
| `organic-wall-1` | [`materials/scifi-vol3/organic-wall-1`](materials/scifi-vol3/organic-wall-1) |
| `pixie` | [`windows_icons/pixie.ico`](windows_icons/pixie.ico) |
| `pixie.ico` | [`windows_icons/pixie.ico`](windows_icons/pixie.ico) |
| `power-off-128.png` | [`sprites/power-off-128.png`](sprites/power-off-128.png) |
| `power-off-256.png` | [`sprites/power-off-256.png`](sprites/power-off-256.png) |
| `power-off-32.png` | [`sprites/power-off-32.png`](sprites/power-off-32.png) |
| `power-off-512.png` | [`sprites/power-off-512.png`](sprites/power-off-512.png) |
| `power-off-64.png` | [`sprites/power-off-64.png`](sprites/power-off-64.png) |
| `power-off.svg` | [`vectors/power-off.svg`](vectors/power-off.svg) |
| `power-on-128.png` | [`sprites/power-on-128.png`](sprites/power-on-128.png) |
| `power-on-256.png` | [`sprites/power-on-256.png`](sprites/power-on-256.png) |
| `power-on-32.png` | [`sprites/power-on-32.png`](sprites/power-on-32.png) |
| `power-on-512.png` | [`sprites/power-on-512.png`](sprites/power-on-512.png) |
| `power-on-64.png` | [`sprites/power-on-64.png`](sprites/power-on-64.png) |
| `power-on.svg` | [`vectors/power-on.svg`](vectors/power-on.svg) |
| `scifi-panel-1` | [`materials/scifi-vol3/scifi-panel-1`](materials/scifi-vol3/scifi-panel-1) |
| `scifi-panel-2` | [`materials/scifi-vol3/scifi-panel-2`](materials/scifi-vol3/scifi-panel-2) |
| `sprites-free` | [`packs/sprites-free`](packs/sprites-free) |
| `topdown-basic` | [`packs/topdown-basic`](packs/topdown-basic) |
| `vlc` | [`windows_icons/vlc.ico`](windows_icons/vlc.ico) |
| `vlc.ico` | [`windows_icons/vlc.ico`](windows_icons/vlc.ico) |
| `vlc.png` | [`images/vlc.png`](images/vlc.png) |

## [`data/`](data)

Data files that describe other assets -- coordinates, anchors, generation options. Not art and not images: a sprite's pin anchors and hit box live here while the sprite itself lives in `sprites/`.

| File | Also known as | Description | Shape | Color | Size | Source |
|---|---|---|---|---|---|---|
| [`gates.json`](data/gates.json) | — | Pin anchors, body boxes and filenames for the logic sprite set. Anchors are in sprite units (0 to 1, Y down), identical at every size, so one file serves all five. Each sprite also declares its `png` as a `{size}` template and its `svg`, so the `gate-` prefix the gates carry and the devices do not is declared rather than inferred. Also records the options the set was drawn with. Format is documented in `scripts/logic-gates/README.md`. | — | — | 24 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |

## [`fonts/`](fonts)

Typefaces for embedding in an application, with the licence text that has to travel with them. Only static instances with TrueType (`glyf`) outlines are kept: that is what a minimal rasteriser such as stb_truetype can read, where OpenType/CFF outlines and variable-font axes are not. Where an item records a `license_file`, `vdr cp` copies it alongside automatically.

| File | Also known as | Description | Shape | Color | Size | Source |
|---|---|---|---|---|---|---|
| [`inter-bold.ttf`](fonts/inter-bold.ttf) | — | Inter Bold, the companion weight to inter-regular, for emphasis and headings. Inter 4.001, the static instance from the official rsms/inter release Inter-4.1.zip (github.com/rsms/inter, tag v4.1, published 2024-11-16), taken unchanged from `extras/ttf/` in that archive. Verified on the way in: sfnt version 0x00010000 with a `glyf` table, no `CFF`, no `fvar` -- so stb_truetype can rasterise it and no variable axis is silently ignored.  | TTF glyf, static | — | 411 KB | [`Inter-Bold.ttf`](raw/inter/Inter-Bold.ttf) |
| [`inter-license.txt`](fonts/inter-license.txt) | — | The SIL Open Font License 1.1 as shipped with Inter 4.1, copyright 2016 The Inter Project Authors. Not reference material: the OFL requires this text to accompany the font wherever the font goes, so anything shipping inter-regular or inter-bold has to ship this too. `vdr cp` copies it automatically alongside either weight. | — | — | 4 KB | [`LICENSE.txt`](raw/inter/LICENSE.txt) |
| [`inter-regular.ttf`](fonts/inter-regular.ttf) | `inter` | Inter Regular, a sans-serif designed for screen UI, which holds up at the small sizes a tool UI runs at. Inter 4.001, the static instance from the official rsms/inter release Inter-4.1.zip (github.com/rsms/inter, tag v4.1, published 2024-11-16), taken unchanged from `extras/ttf/` in that archive. Verified on the way in: sfnt version 0x00010000 with a `glyf` table, no `CFF`, no `fvar` -- so stb_truetype can rasterise it and no variable axis is silently ignored. The alias `inter` resolves here. | TTF glyf, static | — | 402 KB | [`Inter-Regular.ttf`](raw/inter/Inter-Regular.ttf) |
| [`nk57-monospace-bold-italic.ttf`](fonts/nk57-monospace-bold-italic.ttf) | — | NK57 Monospace Bold Italic, weight 700 with the slant drawn into the glyphs. Version 1.001 by Ray Larabie, released 2024. Taken unchanged from the Weapons-Lab project's assets folder. Static TrueType: sfnt 0x00010000 with `glyf`, no `CFF`, no `fvar`, so stb_truetype rasterises it as is. | TTF glyf, static | — | 91 KB | [`nk57-monospace-bold-italic.ttf`](raw/nk57/nk57-monospace-bold-italic.ttf) |
| [`nk57-monospace-bold.ttf`](fonts/nk57-monospace-bold.ttf) | — | NK57 Monospace Bold, weight 700. Version 1.001 by Ray Larabie, released 2024. Taken unchanged from the Weapons-Lab project's assets folder. Static TrueType: sfnt 0x00010000 with `glyf`, no `CFF`, no `fvar`, so stb_truetype rasterises it as is. | TTF glyf, static | — | 78 KB | [`nk57-monospace-bold.ttf`](raw/nk57/nk57-monospace-bold.ttf) |
| [`nk57-monospace-italic.ttf`](fonts/nk57-monospace-italic.ttf) | — | NK57 Monospace Italic, weight 400 with the slant drawn into the glyphs. Version 1.001 by Ray Larabie, released 2024. Taken unchanged from the Weapons-Lab project's assets folder. Static TrueType: sfnt 0x00010000 with `glyf`, no `CFF`, no `fvar`, so stb_truetype rasterises it as is. | TTF glyf, static | — | 92 KB | [`nk57-monospace-italic.ttf`](raw/nk57/nk57-monospace-italic.ttf) |
| [`nk57-monospace-regular.ttf`](fonts/nk57-monospace-regular.ttf) | `nk57` | NK57 Monospace Regular, weight 400. The alias `nk57` resolves here. Version 1.001 by Ray Larabie, released 2024. Taken unchanged from the Weapons-Lab project's assets folder. Static TrueType: sfnt 0x00010000 with `glyf`, no `CFF`, no `fvar`, so stb_truetype rasterises it as is. | TTF glyf, static | — | 78 KB | [`nk57-monospace-regular.ttf`](raw/nk57/nk57-monospace-regular.ttf) |

- **inter-bold.ttf** -- SIL Open Font License 1.1, and the licence text travels with it in [`fonts/inter-license.txt`](fonts/inter-license.txt) -- `vdr cp` copies it alongside.
- **inter-regular.ttf** -- SIL Open Font License 1.1, and the licence text travels with it in [`fonts/inter-license.txt`](fonts/inter-license.txt) -- `vdr cp` copies it alongside.
- **nk57-monospace-bold-italic.ttf** -- CC0 1.0 Universal -- public domain dedication, no conditions.
- **nk57-monospace-bold.ttf** -- CC0 1.0 Universal -- public domain dedication, no conditions.
- **nk57-monospace-italic.ttf** -- CC0 1.0 Universal -- public domain dedication, no conditions.
- **nk57-monospace-regular.ttf** -- CC0 1.0 Universal -- public domain dedication, no conditions.

- **inter-license.txt** -- Renamed from the archive's `LICENSE.txt`, which says nothing about whose licence it is once it sits in a shared store next to other families. The OFL does not require a particular filename, only that the text accompany the font.
- **nk57-monospace-bold-italic.ttf** -- CC0 1.0 is a public-domain dedication, not a licence with conditions: the font's own name table says 'No rights reserved' and 'whatever you want to do with this font, the answer will be yes'. So unlike Inter there is no `license_file` -- nothing has to travel with it -- but the terms are still recorded, because 'known to need nothing' and 'never checked' look the same otherwise. Vendor metadata quirk, harmless when loading by path: on all four files the legacy style fields say Regular -- nameID 2 is 'Regular', fsSelection sets only the regular bit, macStyle sets neither bold nor italic, and post.italicAngle is 0.0 even on the italics. The real weight is in OS/2 usWeightClass (400/700) and the real style in nameID 17 and the PostScript names. Installed system-wide, Windows will not link the four as one family, and an app's bold/italic buttons will synthesise a style instead of using these files.
- **nk57-monospace-bold.ttf** -- CC0 1.0 is a public-domain dedication, not a licence with conditions: the font's own name table says 'No rights reserved' and 'whatever you want to do with this font, the answer will be yes'. So unlike Inter there is no `license_file` -- nothing has to travel with it -- but the terms are still recorded, because 'known to need nothing' and 'never checked' look the same otherwise. Vendor metadata quirk, harmless when loading by path: on all four files the legacy style fields say Regular -- nameID 2 is 'Regular', fsSelection sets only the regular bit, macStyle sets neither bold nor italic, and post.italicAngle is 0.0 even on the italics. The real weight is in OS/2 usWeightClass (400/700) and the real style in nameID 17 and the PostScript names. Installed system-wide, Windows will not link the four as one family, and an app's bold/italic buttons will synthesise a style instead of using these files.
- **nk57-monospace-italic.ttf** -- CC0 1.0 is a public-domain dedication, not a licence with conditions: the font's own name table says 'No rights reserved' and 'whatever you want to do with this font, the answer will be yes'. So unlike Inter there is no `license_file` -- nothing has to travel with it -- but the terms are still recorded, because 'known to need nothing' and 'never checked' look the same otherwise. Vendor metadata quirk, harmless when loading by path: on all four files the legacy style fields say Regular -- nameID 2 is 'Regular', fsSelection sets only the regular bit, macStyle sets neither bold nor italic, and post.italicAngle is 0.0 even on the italics. The real weight is in OS/2 usWeightClass (400/700) and the real style in nameID 17 and the PostScript names. Installed system-wide, Windows will not link the four as one family, and an app's bold/italic buttons will synthesise a style instead of using these files.
- **nk57-monospace-regular.ttf** -- CC0 1.0 is a public-domain dedication, not a licence with conditions: the font's own name table says 'No rights reserved' and 'whatever you want to do with this font, the answer will be yes'. So unlike Inter there is no `license_file` -- nothing has to travel with it -- but the terms are still recorded, because 'known to need nothing' and 'never checked' look the same otherwise. Vendor metadata quirk, harmless when loading by path: on all four files the legacy style fields say Regular -- nameID 2 is 'Regular', fsSelection sets only the regular bit, macStyle sets neither bold nor italic, and post.italicAngle is 0.0 even on the italics. The real weight is in OS/2 usWeightClass (400/700) and the real style in nameID 17 and the PostScript names. Installed system-wide, Windows will not link the four as one family, and an app's bold/italic buttons will synthesise a style instead of using these files.

## [`images/`](images)

Bitmaps that are not our own marks: third-party brand images we are allowed to show (each item says under which terms).

| | File | Also known as | Description | Shape | Color | Size | Source |
|---|---|---|---|---|---|---|---|
| <img src="images/vlc.png" width="26">| [`vlc.png`](images/vlc.png) | — | The 256x256 frame of the official vlc.ico exported to a transparent PNG (Pillow, no retouching) for UIs that want a bitmap. VideoLAN's own vlc.ico, taken unchanged from the official release archive vlc-3.0.23-win64.zip (download.videolan.org, 2026-09-16). The cone was designed by Richard Oiestad; the artwork is CC BY-SA 3.0 and VLC/the cone are trademarks of the VideoLAN non-profit -- use only to refer to VLC itself (a 'download/open with VLC' button), never as a mark of our own. | PNG 256×256 | `#FA8A00` `#A4A8AA` | 51 KB | [`vlc.png`](raw/vlc/vlc.png) |

## [`logos/`](logos)

The nekolib cat mark as a transparent PNG, one file per color variant. All are 838x855 with alpha and share the same silhouette, so they are drop-in swaps for each other.

| | File | Also known as | Description | Shape | Color | Size | Source |
|---|---|---|---|---|---|---|---|
| <img src="logos/neko-blue.png" width="26">| [`neko-blue.png`](logos/neko-blue.png) | — | Painterly slate-blue mark lifted from the original artwork -- the only variant with brush texture instead of a flat fill. | PNG 838×855 | `#3A596B` | 306 KB | [`Neko_Logo_Blueish.png`](raw/neko-logo/Neko_Logo_Blueish.png) |
| <img src="logos/neko-gray.png" width="26">| [`neko-gray.png`](logos/neko-gray.png) | — | Flat neutral gray. The safe default when a UI has no brand color of its own. | PNG 838×855 | `#4B4B4B` | 18 KB | [`Neko_Logo_Gray75_AA.png`](raw/neko-logo/Neko_Logo_Gray75_AA.png) |
| <img src="logos/neko-purple-light.png" width="26">| [`neko-purple-light.png`](logos/neko-purple-light.png) | — | Flat muted purple, lighter than the primary. Holds up better on dark backgrounds. | PNG 838×855 | `#A4779A` | 18 KB | [`Neko_Logo_PurpleLight.png`](raw/neko-logo/Neko_Logo_PurpleLight.png) |
| <img src="logos/neko-purple.png" width="26">| [`neko-purple.png`](logos/neko-purple.png) | — | Flat deep purple -- the primary brand color. | PNG 838×855 | `#7D3E6E` | 18 KB | [`Neko_Logo_Purple.png`](raw/neko-logo/Neko_Logo_Purple.png) |
| <img src="logos/neko-white.png" width="26">| [`neko-white.png`](logos/neko-white.png) | — | Flat white with a magenta eye accent, for dark backgrounds. | PNG 838×855 | `#FFFFFF` `#FF0094` | 18 KB | [`Neko_Logo_White.png`](raw/neko-logo/Neko_Logo_White.png) |

- **neko-white.png** -- The only variant that is not strictly monochrome: the closed eye is `#FF0094`. Invisible on a light background.

## [`scripts/`](scripts)

Generators, kept because the assets they produce are only reproducible with them. One subfolder per script, holding the script and a `README.md` documenting every option -- the README is deliberately not a manifest item, since it is prose for a human and the manifest indexes assets. Any item elsewhere whose derivation reads `generated` names its script here as its source.

| File | Also known as | Description | Shape | Color | Size | Source |
|---|---|---|---|---|---|---|
| [`logic_gates.py`](scripts/logic-gates/logic_gates.py) | `logic-gates` | Draws the whole logic sandbox sprite set from geometry: the eight gates (AND, OR, NOT, XOR, NAND, NOR, XNOR, BUF), the power source and the lamp, at any size, plus the SVG masters and `gates.json`. Nothing is hand-painted, so one stroke width and one alignment hold across the set and any sprite can be redrawn at another size or style. | — | — | 14 KB | [`logic_gates.py`](raw/logic-gates/logic_gates.py) |

- **logic_gates.py** -- Arrived from the PixieEngine session that wrote it, whose scratch folder was temporary, so this store holds the only copy -- `raw/logic-gates/logic_gates.py` is the byte-identical original. Needs Python 3 and Pillow. Everything in `sprites/`, `vectors/` and `data/` came from one run of `python logic_gates.py --sizes 32,64,128,256,512 --svg` on Python 3.14.7 / Pillow 12.3.0; those three outputs are one versioned set and are regenerated together. Every option, the regeneration recipe and the `gates.json` format are documented in `scripts/logic-gates/README.md`. Keep the underscore in the filename -- the README's own commands name it. Revised once since first registered, to make `gates.json` declare each sprite's filenames; the sprites that run draws are byte-identical to the first, so only the metadata moved. `--sheet` also writes a contact sheet of every sprite at every size for eyeballing; it is deliberately not stored, being more bytes than all 72 assets together for something MANIFEST.md already does per row.

## [`sprites/`](sprites)

Game sprites: square, transparent PNGs meant to be drawn by an engine rather than looked at. The logic set is white-stroked on purpose so a runtime sprite tint can color it. Each size is a separate file because each is drawn and supersampled at its own resolution -- reducing the largest is not equivalent (about 10/255 mean channel difference against the native 32 px), so regenerate with the script's `--sizes` rather than scaling these.

| | File | Also known as | Description | Shape | Color | Size | Source |
|---|---|---|---|---|---|---|---|
| <img src="sprites/gate-and-128.png" width="26">| [`gate-and-128.png`](sprites/gate-and-128.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 128×128 | `#FFFFFF` | 2 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-and-256.png" width="26">| [`gate-and-256.png`](sprites/gate-and-256.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 256×256 | `#FFFFFF` | 5 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-and-32.png" width="26">| [`gate-and-32.png`](sprites/gate-and-32.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 32×32 | `#FFFFFF` | 0 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-and-512.png" width="26">| [`gate-and-512.png`](sprites/gate-and-512.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 512×512 | `#FFFFFF` | 10 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-and-64.png" width="26">| [`gate-and-64.png`](sprites/gate-and-64.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 64×64 | `#FFFFFF` | 1 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-buf-128.png" width="26">| [`gate-buf-128.png`](sprites/gate-buf-128.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 128×128 | `#FFFFFF` | 2 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-buf-256.png" width="26">| [`gate-buf-256.png`](sprites/gate-buf-256.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 256×256 | `#FFFFFF` | 5 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-buf-32.png" width="26">| [`gate-buf-32.png`](sprites/gate-buf-32.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 32×32 | `#FFFFFF` | 1 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-buf-512.png" width="26">| [`gate-buf-512.png`](sprites/gate-buf-512.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 512×512 | `#FFFFFF` | 9 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-buf-64.png" width="26">| [`gate-buf-64.png`](sprites/gate-buf-64.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 64×64 | `#FFFFFF` | 1 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-nand-128.png" width="26">| [`gate-nand-128.png`](sprites/gate-nand-128.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 128×128 | `#FFFFFF` | 3 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-nand-256.png" width="26">| [`gate-nand-256.png`](sprites/gate-nand-256.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 256×256 | `#FFFFFF` | 6 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-nand-32.png" width="26">| [`gate-nand-32.png`](sprites/gate-nand-32.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 32×32 | `#FFFFFF` | 1 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-nand-512.png" width="26">| [`gate-nand-512.png`](sprites/gate-nand-512.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 512×512 | `#FFFFFF` | 12 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-nand-64.png" width="26">| [`gate-nand-64.png`](sprites/gate-nand-64.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 64×64 | `#FFFFFF` | 1 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-nor-128.png" width="26">| [`gate-nor-128.png`](sprites/gate-nor-128.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 128×128 | `#FFFFFF` | 3 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-nor-256.png" width="26">| [`gate-nor-256.png`](sprites/gate-nor-256.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 256×256 | `#FFFFFF` | 8 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-nor-32.png" width="26">| [`gate-nor-32.png`](sprites/gate-nor-32.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 32×32 | `#FFFFFF` | 1 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-nor-512.png" width="26">| [`gate-nor-512.png`](sprites/gate-nor-512.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 512×512 | `#FFFFFF` | 20 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-nor-64.png" width="26">| [`gate-nor-64.png`](sprites/gate-nor-64.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 64×64 | `#FFFFFF` | 1 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-not-128.png" width="26">| [`gate-not-128.png`](sprites/gate-not-128.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 128×128 | `#FFFFFF` | 3 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-not-256.png" width="26">| [`gate-not-256.png`](sprites/gate-not-256.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 256×256 | `#FFFFFF` | 6 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-not-32.png" width="26">| [`gate-not-32.png`](sprites/gate-not-32.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 32×32 | `#FFFFFF` | 1 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-not-512.png" width="26">| [`gate-not-512.png`](sprites/gate-not-512.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 512×512 | `#FFFFFF` | 12 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-not-64.png" width="26">| [`gate-not-64.png`](sprites/gate-not-64.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 64×64 | `#FFFFFF` | 1 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-or-128.png" width="26">| [`gate-or-128.png`](sprites/gate-or-128.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 128×128 | `#FFFFFF` | 3 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-or-256.png" width="26">| [`gate-or-256.png`](sprites/gate-or-256.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 256×256 | `#FFFFFF` | 8 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-or-32.png" width="26">| [`gate-or-32.png`](sprites/gate-or-32.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 32×32 | `#FFFFFF` | 1 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-or-512.png" width="26">| [`gate-or-512.png`](sprites/gate-or-512.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 512×512 | `#FFFFFF` | 18 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-or-64.png" width="26">| [`gate-or-64.png`](sprites/gate-or-64.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 64×64 | `#FFFFFF` | 1 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-xnor-128.png" width="26">| [`gate-xnor-128.png`](sprites/gate-xnor-128.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 128×128 | `#FFFFFF` | 4 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-xnor-256.png" width="26">| [`gate-xnor-256.png`](sprites/gate-xnor-256.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 256×256 | `#FFFFFF` | 10 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-xnor-32.png" width="26">| [`gate-xnor-32.png`](sprites/gate-xnor-32.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 32×32 | `#FFFFFF` | 1 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-xnor-512.png" width="26">| [`gate-xnor-512.png`](sprites/gate-xnor-512.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 512×512 | `#FFFFFF` | 23 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-xnor-64.png" width="26">| [`gate-xnor-64.png`](sprites/gate-xnor-64.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 64×64 | `#FFFFFF` | 1 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-xor-128.png" width="26">| [`gate-xor-128.png`](sprites/gate-xor-128.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 128×128 | `#FFFFFF` | 3 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-xor-256.png" width="26">| [`gate-xor-256.png`](sprites/gate-xor-256.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 256×256 | `#FFFFFF` | 10 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-xor-32.png" width="26">| [`gate-xor-32.png`](sprites/gate-xor-32.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 32×32 | `#FFFFFF` | 1 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-xor-512.png" width="26">| [`gate-xor-512.png`](sprites/gate-xor-512.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 512×512 | `#FFFFFF` | 21 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/gate-xor-64.png" width="26">| [`gate-xor-64.png`](sprites/gate-xor-64.png) | — | Logic gate body, standard ANSI symbol, white stroke on transparent. Body only — no pin stubs — so one sprite serves any number of inputs; the engine tints it and draws the pins at the `gates.json` anchors. | PNG 64×64 | `#FFFFFF` | 1 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/lamp-off-128.png" width="26">| [`lamp-off-128.png`](sprites/lamp-off-128.png) | — | Power source / lamp sprite, off and on. White stroke on transparent, the lit state in `#ffd24a`. Same geometry pass as the gates: the lamp takes one input at the bottom, the power source has only its output on the right. | PNG 128×128 | `#FFFFFF` | 3 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/lamp-off-256.png" width="26">| [`lamp-off-256.png`](sprites/lamp-off-256.png) | — | Power source / lamp sprite, off and on. White stroke on transparent, the lit state in `#ffd24a`. Same geometry pass as the gates: the lamp takes one input at the bottom, the power source has only its output on the right. | PNG 256×256 | `#FFFFFF` | 7 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/lamp-off-32.png" width="26">| [`lamp-off-32.png`](sprites/lamp-off-32.png) | — | Power source / lamp sprite, off and on. White stroke on transparent, the lit state in `#ffd24a`. Same geometry pass as the gates: the lamp takes one input at the bottom, the power source has only its output on the right. | PNG 32×32 | `#FFFFFF` | 1 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/lamp-off-512.png" width="26">| [`lamp-off-512.png`](sprites/lamp-off-512.png) | — | Power source / lamp sprite, off and on. White stroke on transparent, the lit state in `#ffd24a`. Same geometry pass as the gates: the lamp takes one input at the bottom, the power source has only its output on the right. | PNG 512×512 | `#FFFFFF` | 15 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/lamp-off-64.png" width="26">| [`lamp-off-64.png`](sprites/lamp-off-64.png) | — | Power source / lamp sprite, off and on. White stroke on transparent, the lit state in `#ffd24a`. Same geometry pass as the gates: the lamp takes one input at the bottom, the power source has only its output on the right. | PNG 64×64 | `#FFFFFF` | 1 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/lamp-on-128.png" width="26">| [`lamp-on-128.png`](sprites/lamp-on-128.png) | — | Power source / lamp sprite, off and on. White stroke on transparent, the lit state in `#ffd24a`. Same geometry pass as the gates: the lamp takes one input at the bottom, the power source has only its output on the right. | PNG 128×128 | `#FFD24A` | 6 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/lamp-on-256.png" width="26">| [`lamp-on-256.png`](sprites/lamp-on-256.png) | — | Power source / lamp sprite, off and on. White stroke on transparent, the lit state in `#ffd24a`. Same geometry pass as the gates: the lamp takes one input at the bottom, the power source has only its output on the right. | PNG 256×256 | `#FFD24A` | 12 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/lamp-on-32.png" width="26">| [`lamp-on-32.png`](sprites/lamp-on-32.png) | — | Power source / lamp sprite, off and on. White stroke on transparent, the lit state in `#ffd24a`. Same geometry pass as the gates: the lamp takes one input at the bottom, the power source has only its output on the right. | PNG 32×32 | `#FFD24A` | 1 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/lamp-on-512.png" width="26">| [`lamp-on-512.png`](sprites/lamp-on-512.png) | — | Power source / lamp sprite, off and on. White stroke on transparent, the lit state in `#ffd24a`. Same geometry pass as the gates: the lamp takes one input at the bottom, the power source has only its output on the right. | PNG 512×512 | `#FFD24A` | 25 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/lamp-on-64.png" width="26">| [`lamp-on-64.png`](sprites/lamp-on-64.png) | — | Power source / lamp sprite, off and on. White stroke on transparent, the lit state in `#ffd24a`. Same geometry pass as the gates: the lamp takes one input at the bottom, the power source has only its output on the right. | PNG 64×64 | `#FFD24A` | 3 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/power-off-128.png" width="26">| [`power-off-128.png`](sprites/power-off-128.png) | — | Power source / lamp sprite, off and on. White stroke on transparent, the lit state in `#ffd24a`. Same geometry pass as the gates: the lamp takes one input at the bottom, the power source has only its output on the right. | PNG 128×128 | `#FFFFFF` | 4 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/power-off-256.png" width="26">| [`power-off-256.png`](sprites/power-off-256.png) | — | Power source / lamp sprite, off and on. White stroke on transparent, the lit state in `#ffd24a`. Same geometry pass as the gates: the lamp takes one input at the bottom, the power source has only its output on the right. | PNG 256×256 | `#FFFFFF` | 7 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/power-off-32.png" width="26">| [`power-off-32.png`](sprites/power-off-32.png) | — | Power source / lamp sprite, off and on. White stroke on transparent, the lit state in `#ffd24a`. Same geometry pass as the gates: the lamp takes one input at the bottom, the power source has only its output on the right. | PNG 32×32 | `#FFFFFF` | 1 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/power-off-512.png" width="26">| [`power-off-512.png`](sprites/power-off-512.png) | — | Power source / lamp sprite, off and on. White stroke on transparent, the lit state in `#ffd24a`. Same geometry pass as the gates: the lamp takes one input at the bottom, the power source has only its output on the right. | PNG 512×512 | `#FFFFFF` | 15 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/power-off-64.png" width="26">| [`power-off-64.png`](sprites/power-off-64.png) | — | Power source / lamp sprite, off and on. White stroke on transparent, the lit state in `#ffd24a`. Same geometry pass as the gates: the lamp takes one input at the bottom, the power source has only its output on the right. | PNG 64×64 | `#FFFFFF` | 2 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/power-on-128.png" width="26">| [`power-on-128.png`](sprites/power-on-128.png) | — | Power source / lamp sprite, off and on. White stroke on transparent, the lit state in `#ffd24a`. Same geometry pass as the gates: the lamp takes one input at the bottom, the power source has only its output on the right. | PNG 128×128 | `#FFD24A` | 5 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/power-on-256.png" width="26">| [`power-on-256.png`](sprites/power-on-256.png) | — | Power source / lamp sprite, off and on. White stroke on transparent, the lit state in `#ffd24a`. Same geometry pass as the gates: the lamp takes one input at the bottom, the power source has only its output on the right. | PNG 256×256 | `#FFD24A` | 9 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/power-on-32.png" width="26">| [`power-on-32.png`](sprites/power-on-32.png) | — | Power source / lamp sprite, off and on. White stroke on transparent, the lit state in `#ffd24a`. Same geometry pass as the gates: the lamp takes one input at the bottom, the power source has only its output on the right. | PNG 32×32 | `#FFD14A` | 1 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/power-on-512.png" width="26">| [`power-on-512.png`](sprites/power-on-512.png) | — | Power source / lamp sprite, off and on. White stroke on transparent, the lit state in `#ffd24a`. Same geometry pass as the gates: the lamp takes one input at the bottom, the power source has only its output on the right. | PNG 512×512 | `#FFD24A` | 18 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| <img src="sprites/power-on-64.png" width="26">| [`power-on-64.png`](sprites/power-on-64.png) | — | Power source / lamp sprite, off and on. White stroke on transparent, the lit state in `#ffd24a`. Same geometry pass as the gates: the lamp takes one input at the bottom, the power source has only its output on the right. | PNG 64×64 | `#FFD24A` | 2 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |

## [`vectors/`](vectors)

Resolution-independent masters. Where a raster set was generated from geometry, the SVG is the shape with no size chosen yet; to get a raster at a new size, re-run the generator rather than scaling a PNG.

| File | Also known as | Description | Shape | Color | Size | Source |
|---|---|---|---|---|---|---|
| [`gate-and.svg`](vectors/gate-and.svg) | — | Resolution-independent master of the logic gate body, standard ANSI symbol, white stroke. Same geometry pass as the PNG sizes. | SVG 100×100 | — | 1 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| [`gate-buf.svg`](vectors/gate-buf.svg) | — | Resolution-independent master of the logic gate body, standard ANSI symbol, white stroke. Same geometry pass as the PNG sizes. | SVG 100×100 | — | 0 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| [`gate-nand.svg`](vectors/gate-nand.svg) | — | Resolution-independent master of the logic gate body, standard ANSI symbol, white stroke. Same geometry pass as the PNG sizes. | SVG 100×100 | — | 2 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| [`gate-nor.svg`](vectors/gate-nor.svg) | — | Resolution-independent master of the logic gate body, standard ANSI symbol, white stroke. Same geometry pass as the PNG sizes. | SVG 100×100 | — | 4 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| [`gate-not.svg`](vectors/gate-not.svg) | — | Resolution-independent master of the logic gate body, standard ANSI symbol, white stroke. Same geometry pass as the PNG sizes. | SVG 100×100 | — | 1 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| [`gate-or.svg`](vectors/gate-or.svg) | — | Resolution-independent master of the logic gate body, standard ANSI symbol, white stroke. Same geometry pass as the PNG sizes. | SVG 100×100 | — | 3 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| [`gate-xnor.svg`](vectors/gate-xnor.svg) | — | Resolution-independent master of the logic gate body, standard ANSI symbol, white stroke. Same geometry pass as the PNG sizes. | SVG 100×100 | — | 4 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| [`gate-xor.svg`](vectors/gate-xor.svg) | — | Resolution-independent master of the logic gate body, standard ANSI symbol, white stroke. Same geometry pass as the PNG sizes. | SVG 100×100 | — | 3 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| [`lamp-off.svg`](vectors/lamp-off.svg) | — | Resolution-independent master of the power source / lamp sprite. Same geometry pass as the PNG sizes. | SVG 100×100 | — | 1 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| [`lamp-on.svg`](vectors/lamp-on.svg) | — | Resolution-independent master of the power source / lamp sprite. Same geometry pass as the PNG sizes. | SVG 100×100 | — | 2 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| [`power-off.svg`](vectors/power-off.svg) | — | Resolution-independent master of the power source / lamp sprite. Same geometry pass as the PNG sizes. | SVG 100×100 | — | 1 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| [`power-on.svg`](vectors/power-on.svg) | — | Resolution-independent master of the power source / lamp sprite. Same geometry pass as the PNG sizes. | SVG 100×100 | — | 1 KB | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |

## [`windows_icons/`](windows_icons)

Multi-resolution `.ico` files for Windows apps -- WPF/WinForms `<ApplicationIcon>`, Win32 resource scripts, shortcuts. Every icon carries 16/32/48/64/128/256 px frames at 32bpp. The neko set stores BMP below 256 and PNG at 256 (the layout legacy Win32 icon loaders can read); `pixie.ico` is PNG-compressed at every size, which anything from Vista on reads fine. Note the neko mark is drawn with hairline strokes: below ~32px it thins out badly, so prefer a solid glyph if you need a tray icon.

| File | Also known as | Description | Shape | Color | Size | Source |
|---|---|---|---|---|---|---|
| [`neko-blue.ico`](windows_icons/neko-blue.ico) | `neko-blue` | App icon, textured slate blue. | ICO 16/32/48/64/128/256 | `#3A596B` | 152 KB | [`Neko_Logo_Blueish.ico`](raw/neko-logo/Neko_Logo_Blueish.ico) |
| [`neko-gray.ico`](windows_icons/neko-gray.ico) | `neko-gray` | App icon, flat neutral gray. | ICO 16/32/48/64/128/256 | `#4B4B4B` | 122 KB | [`Neko_Logo_Gray75_AA.png`](raw/neko-logo/Neko_Logo_Gray75_AA.png) ⚙ |
| [`neko-purple-light.ico`](windows_icons/neko-purple-light.ico) | `neko-purple-light` | App icon, muted light purple. | ICO 16/32/48/64/128/256 | `#A4779A` | 116 KB | [`Neko_Logo_PurpleLight.ico`](raw/neko-logo/Neko_Logo_PurpleLight.ico) |
| [`neko-purple.ico`](windows_icons/neko-purple.ico) | `neko-purple` `neko` | App icon in the primary brand purple. | ICO 16/32/48/64/128/256 | `#7D3E6E` | 116 KB | [`Neko_Logo_Purple.ico`](raw/neko-logo/Neko_Logo_Purple.ico) |
| [`neko-white.ico`](windows_icons/neko-white.ico) | `neko-white` | App icon, white with the magenta eye accent -- for dark title bars and dark taskbars. | ICO 16/32/48/64/128/256 | `#FFFFFF` `#FF0094` | 113 KB | [`Neko_Logo_White.png`](raw/neko-logo/Neko_Logo_White.png) ⚙ |
| [`pixie.ico`](windows_icons/pixie.ico) | `pixie` | App icon shared by the Pixie apps (PixieDownloader, PixieKeyDispatcher): chibi Lulu laughing, purple hair under the big hooded hat, staff in hand, magenta-purple outer glow on a transparent background. Detailed character art rather than a flat mark, so there is no color-variant family like the neko set. | ICO 16/32/48/64/128/256 | `#432367` `#CC04FE` | 150 KB | [`logo.ico`](raw/pixie-logo/logo.ico) |
| [`vlc.ico`](windows_icons/vlc.ico) | `vlc` | The official VLC media player cone as a multi-frame .ico (16/32/48/256). VideoLAN's own vlc.ico, taken unchanged from the official release archive vlc-3.0.23-win64.zip (download.videolan.org, 2026-09-16). The cone was designed by Richard Oiestad; the artwork is CC BY-SA 3.0 and VLC/the cone are trademarks of the VideoLAN non-profit -- use only to refer to VLC itself (a 'download/open with VLC' button), never as a mark of our own. | ICO 16/32/48/256 | `#FA8A00` `#A4A8AA` | 71 KB | [`vlc.ico`](raw/vlc/vlc.ico) |

⚙ = produced by conversion from the raw source, not an original file.

- **neko-gray.ico** -- Built here with `tools/png_to_ico.py` -- the gray variant shipped without an icon of its own. Bilinear resample, which reproduces the antialiasing of the three original icons to within about a point of soft-edge coverage at every size.
- **neko-white.ico** -- Built here with `tools/png_to_ico.py` -- the white variant shipped without an icon of its own. Bilinear resample, which reproduces the antialiasing of the three original icons to within about a point of soft-edge coverage at every size.
- **pixie.ico** -- Shipped only as an .ico -- no PNG or vector master exists (checked PixieDownloader's full git history and dev/). Every frame is PNG-compressed inside the .ico, so the 256px frame can be extracted losslessly if a logos/ PNG is ever wanted. Reads well from 32px up; at 16px it collapses into a purple glow with a hint of the hat, so prefer a solid glyph for a tray icon. The artwork looks like Riot's Lulu emote art (League of Legends), i.e. third-party IP -- fine for personal apps, not for anything published under your own name.

---

## [`raw/`](raw) -- originals

Untouched originals, kept for provenance. Nothing here is consumed by a project directly -- the curated copies in the category folders are. Names in this folder are whatever they arrived as.

| File | Shape | Size | sha256 | Feeds |
|---|---|---|---|---|
| [`Inter-Bold.ttf`](raw/inter/Inter-Bold.ttf) | TTF glyf, static | 411 KB | `288316099b1e` | [`inter-bold.ttf`](fonts/inter-bold.ttf) |
| [`Inter-Regular.ttf`](raw/inter/Inter-Regular.ttf) | TTF glyf, static | 402 KB | `40d692fce188` | [`inter-regular.ttf`](fonts/inter-regular.ttf) |
| [`LICENSE.txt`](raw/inter/LICENSE.txt) | — | 4 KB | `262481e84452` | [`inter-license.txt`](fonts/inter-license.txt) |
| [`logic_gates.py`](raw/logic-gates/logic_gates.py) | — | 14 KB | `7f0c326d20f1` | [`logic_gates.py`](scripts/logic-gates/logic_gates.py) |
| [`NekoLib_Logo.png`](raw/neko-logo/NekoLib_Logo.png) | PNG 2816×1536 | 6.4 MB | `ec1f15f5f398` | _unused_ |
| [`Neko_Logo_Blueish.ico`](raw/neko-logo/Neko_Logo_Blueish.ico) | ICO 16/32/48/64/128/256 | 152 KB | `6cff0db838f7` | [`neko-blue.ico`](windows_icons/neko-blue.ico) |
| [`Neko_Logo_Blueish.png`](raw/neko-logo/Neko_Logo_Blueish.png) | PNG 838×855 | 306 KB | `7adcfdeaee0a` | [`neko-blue.png`](logos/neko-blue.png) |
| [`Neko_Logo_Gray75_AA.png`](raw/neko-logo/Neko_Logo_Gray75_AA.png) | PNG 838×855 | 18 KB | `8bf40e5f53af` | [`neko-gray.png`](logos/neko-gray.png), [`neko-gray.ico`](windows_icons/neko-gray.ico) |
| [`Neko_Logo_Purple.ico`](raw/neko-logo/Neko_Logo_Purple.ico) | ICO 16/32/48/64/128/256 | 116 KB | `a307f4347ceb` | [`neko-purple.ico`](windows_icons/neko-purple.ico) |
| [`Neko_Logo_Purple.png`](raw/neko-logo/Neko_Logo_Purple.png) | PNG 838×855 | 18 KB | `558f2978f4f0` | [`neko-purple.png`](logos/neko-purple.png) |
| [`Neko_Logo_PurpleLight.ico`](raw/neko-logo/Neko_Logo_PurpleLight.ico) | ICO 16/32/48/64/128/256 | 116 KB | `375461422cf9` | [`neko-purple-light.ico`](windows_icons/neko-purple-light.ico) |
| [`Neko_Logo_PurpleLight.png`](raw/neko-logo/Neko_Logo_PurpleLight.png) | PNG 838×855 | 18 KB | `6da93cf0b76c` | [`neko-purple-light.png`](logos/neko-purple-light.png) |
| [`Neko_Logo_White.png`](raw/neko-logo/Neko_Logo_White.png) | PNG 838×855 | 18 KB | `74144c8bc3af` | [`neko-white.png`](logos/neko-white.png), [`neko-white.ico`](windows_icons/neko-white.ico) |
| [`nk57-monospace-bold-italic.ttf`](raw/nk57/nk57-monospace-bold-italic.ttf) | TTF glyf, static | 91 KB | `e9773b1fa475` | [`nk57-monospace-bold-italic.ttf`](fonts/nk57-monospace-bold-italic.ttf) |
| [`nk57-monospace-bold.ttf`](raw/nk57/nk57-monospace-bold.ttf) | TTF glyf, static | 78 KB | `0550b621cf92` | [`nk57-monospace-bold.ttf`](fonts/nk57-monospace-bold.ttf) |
| [`nk57-monospace-italic.ttf`](raw/nk57/nk57-monospace-italic.ttf) | TTF glyf, static | 92 KB | `f7daf0a08fa2` | [`nk57-monospace-italic.ttf`](fonts/nk57-monospace-italic.ttf) |
| [`nk57-monospace-regular.ttf`](raw/nk57/nk57-monospace-regular.ttf) | TTF glyf, static | 78 KB | `8f1eca3b0f1e` | [`nk57-monospace-regular.ttf`](fonts/nk57-monospace-regular.ttf) |
| [`logo.ico`](raw/pixie-logo/logo.ico) | ICO 16/32/48/64/128/256 | 150 KB | `bc4e7dfbc855` | [`pixie.ico`](windows_icons/pixie.ico) |
| [`vlc.ico`](raw/vlc/vlc.ico) | ICO 16/32/48/256 | 71 KB | `e65adb3cd7a0` | [`vlc.ico`](windows_icons/vlc.ico) |
| [`vlc.png`](raw/vlc/vlc.png) | PNG 256×256 | 51 KB | `f10164568b02` | [`vlc.png`](images/vlc.png) |

---

## Sources -- declared, not stored

None of these files are in the repo. Each row is the recipe for getting one: `vdr fetch <alias>` downloads it, checks it against the sha256 below, and keeps it in a cache git ignores. That is what keeps a 200 MB portable binary out of everyone's clone forever. A *local only* source has no URL: its bytes exist on the machines it was added on, and reach another one only when someone carries them there -- `vdr fetch <alias> --from <file>` checks the copy against the hash.

| Alias | Also known as | What it is | Version | Size | License | From |
|---|---|---|---|---|---|---|
| `scifi-vol3-archive` | — | Original archive of Free Sci-Fi Texture Pack Vol. 3: five PBR materials at 1K, 2K and 4K, in JPG and PNG, with previews. materials/scifi-vol3/ came out of it byte for byte, and `vdr fetch` pulls their other variants out of it. | — | 773.1 MB | Free for personal and commercial projects; attribution appreciated, not required. May not be resold or redistributed on other platforms without significant modification, so this store has to stay private. Full text in materials/scifi-vol3/scifi-vol3-readme.txt. | local only |

| Alias | sha256 | Archive layout |
|---|---|---|
| `scifi-vol3-archive` | `82f693b43eaf` | — |

- **scifi-vol3-archive** -- Local only: no download URL was recorded, so the only copies are the ones carried by hand. Keep one somewhere other than this machine -- git holds its hash, not its bytes.

