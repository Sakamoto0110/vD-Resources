# Manifest

Inventory of this repository: **10 curated files** across **2 categories**, plus **9 raw originals**.

Generated `2026-09-09` by [`tools/gen_manifest.py`](tools/gen_manifest.py). Do not edit the tables by hand -- edit [`manifest.json`](manifest.json) and re-run the script.

Curated names follow `<family>-<variant>[-<modifier>].<ext>`, lowercase kebab-case. See the [README](README.md#naming) for the rules.

## Categories

| Category | Count | Contents |
|---|---|---|
| [`logos/`](logos) | 5 files | The nekolib cat mark as a transparent PNG, one file per color variant. All are 838x855 with alpha and share the same silhouette, so they are drop-in swaps for each other. |
| [`windows_icons/`](windows_icons) | 5 files | Multi-resolution `.ico` files for Windows apps -- WPF/WinForms `<ApplicationIcon>`, Win32 resource scripts, shortcuts. Every icon carries 16/32/48/64/128/256 px frames at 32bpp, stored as BMP below 256 and PNG at 256 (the layout legacy Win32 icon loaders can read). Note the mark is drawn with hairline strokes: below ~32px it thins out badly, so prefer a solid glyph if you need a tray icon. |
| [`raw/`](raw) | 9 files | originals, listed at the end |

## Aliases

What to call a file when asking for it. Each one addresses exactly one file — to reach a *group*, use tags instead. Every file answers to its own filename; the short names below are the convenient ones.

| Alias | File |
|---|---|
| `neko` | [`windows_icons/neko-purple.ico`](windows_icons/neko-purple.ico) |
| `neko-blue` | [`windows_icons/neko-blue.ico`](windows_icons/neko-blue.ico) |
| `neko-blue-logo` | [`logos/neko-blue.png`](logos/neko-blue.png) |
| `neko-blue.ico` | [`windows_icons/neko-blue.ico`](windows_icons/neko-blue.ico) |
| `neko-blue.png` | [`logos/neko-blue.png`](logos/neko-blue.png) |
| `neko-gray` | [`windows_icons/neko-gray.ico`](windows_icons/neko-gray.ico) |
| `neko-gray-logo` | [`logos/neko-gray.png`](logos/neko-gray.png) |
| `neko-gray.ico` | [`windows_icons/neko-gray.ico`](windows_icons/neko-gray.ico) |
| `neko-gray.png` | [`logos/neko-gray.png`](logos/neko-gray.png) |
| `neko-logo` | [`logos/neko-purple.png`](logos/neko-purple.png) |
| `neko-purple` | [`windows_icons/neko-purple.ico`](windows_icons/neko-purple.ico) |
| `neko-purple-light` | [`windows_icons/neko-purple-light.ico`](windows_icons/neko-purple-light.ico) |
| `neko-purple-light-logo` | [`logos/neko-purple-light.png`](logos/neko-purple-light.png) |
| `neko-purple-light.ico` | [`windows_icons/neko-purple-light.ico`](windows_icons/neko-purple-light.ico) |
| `neko-purple-light.png` | [`logos/neko-purple-light.png`](logos/neko-purple-light.png) |
| `neko-purple-logo` | [`logos/neko-purple.png`](logos/neko-purple.png) |
| `neko-purple.ico` | [`windows_icons/neko-purple.ico`](windows_icons/neko-purple.ico) |
| `neko-purple.png` | [`logos/neko-purple.png`](logos/neko-purple.png) |
| `neko-white` | [`windows_icons/neko-white.ico`](windows_icons/neko-white.ico) |
| `neko-white-logo` | [`logos/neko-white.png`](logos/neko-white.png) |
| `neko-white.ico` | [`windows_icons/neko-white.ico`](windows_icons/neko-white.ico) |
| `neko-white.png` | [`logos/neko-white.png`](logos/neko-white.png) |

## [`logos/`](logos)

The nekolib cat mark as a transparent PNG, one file per color variant. All are 838x855 with alpha and share the same silhouette, so they are drop-in swaps for each other.

| | File | Also known as | Description | Shape | Color | Size | Source |
|---|---|---|---|---|---|---|---|
| <img src="logos/neko-blue.png" width="26">| [`neko-blue.png`](logos/neko-blue.png) | `neko-blue-logo` | Painterly slate-blue mark lifted from the original artwork -- the only variant with brush texture instead of a flat fill. | PNG 838×855 | `#3A596B` | 306 KB | [`Neko_Logo_Blueish.png`](raw/neko-logo/Neko_Logo_Blueish.png) |
| <img src="logos/neko-gray.png" width="26">| [`neko-gray.png`](logos/neko-gray.png) | `neko-gray-logo` | Flat neutral gray. The safe default when a UI has no brand color of its own. | PNG 838×855 | `#4B4B4B` | 18 KB | [`Neko_Logo_Gray75_AA.png`](raw/neko-logo/Neko_Logo_Gray75_AA.png) |
| <img src="logos/neko-purple-light.png" width="26">| [`neko-purple-light.png`](logos/neko-purple-light.png) | `neko-purple-light-logo` | Flat muted purple, lighter than the primary. Holds up better on dark backgrounds. | PNG 838×855 | `#A4779A` | 18 KB | [`Neko_Logo_PurpleLight.png`](raw/neko-logo/Neko_Logo_PurpleLight.png) |
| <img src="logos/neko-purple.png" width="26">| [`neko-purple.png`](logos/neko-purple.png) | `neko-purple-logo` `neko-logo` | Flat deep purple -- the primary brand color. | PNG 838×855 | `#7D3E6E` | 18 KB | [`Neko_Logo_Purple.png`](raw/neko-logo/Neko_Logo_Purple.png) |
| <img src="logos/neko-white.png" width="26">| [`neko-white.png`](logos/neko-white.png) | `neko-white-logo` | Flat white with a magenta eye accent, for dark backgrounds. | PNG 838×855 | `#FFFFFF` `#FF0094` | 18 KB | [`Neko_Logo_White.png`](raw/neko-logo/Neko_Logo_White.png) |

- **neko-white.png** -- The only variant that is not strictly monochrome: the closed eye is `#FF0094`. Invisible on a light background.

## [`windows_icons/`](windows_icons)

Multi-resolution `.ico` files for Windows apps -- WPF/WinForms `<ApplicationIcon>`, Win32 resource scripts, shortcuts. Every icon carries 16/32/48/64/128/256 px frames at 32bpp, stored as BMP below 256 and PNG at 256 (the layout legacy Win32 icon loaders can read). Note the mark is drawn with hairline strokes: below ~32px it thins out badly, so prefer a solid glyph if you need a tray icon.

| File | Also known as | Description | Shape | Color | Size | Source |
|---|---|---|---|---|---|---|
| [`neko-blue.ico`](windows_icons/neko-blue.ico) | `neko-blue` | App icon, textured slate blue. | ICO 16/32/48/64/128/256 | `#3A596B` | 152 KB | [`Neko_Logo_Blueish.ico`](raw/neko-logo/Neko_Logo_Blueish.ico) |
| [`neko-gray.ico`](windows_icons/neko-gray.ico) | `neko-gray` | App icon, flat neutral gray. | ICO 16/32/48/64/128/256 | `#4B4B4B` | 122 KB | [`Neko_Logo_Gray75_AA.png`](raw/neko-logo/Neko_Logo_Gray75_AA.png) ⚙ |
| [`neko-purple-light.ico`](windows_icons/neko-purple-light.ico) | `neko-purple-light` | App icon, muted light purple. | ICO 16/32/48/64/128/256 | `#A4779A` | 116 KB | [`Neko_Logo_PurpleLight.ico`](raw/neko-logo/Neko_Logo_PurpleLight.ico) |
| [`neko-purple.ico`](windows_icons/neko-purple.ico) | `neko-purple` `neko` | App icon in the primary brand purple. | ICO 16/32/48/64/128/256 | `#7D3E6E` | 116 KB | [`Neko_Logo_Purple.ico`](raw/neko-logo/Neko_Logo_Purple.ico) |
| [`neko-white.ico`](windows_icons/neko-white.ico) | `neko-white` | App icon, white with the magenta eye accent -- for dark title bars and dark taskbars. | ICO 16/32/48/64/128/256 | `#FFFFFF` `#FF0094` | 113 KB | [`Neko_Logo_White.png`](raw/neko-logo/Neko_Logo_White.png) ⚙ |

⚙ = produced by conversion from the raw source, not an original file.

- **neko-gray.ico** -- Built here with `tools/png_to_ico.py` -- the gray variant shipped without an icon of its own. Bilinear resample, which reproduces the antialiasing of the three original icons to within about a point of soft-edge coverage at every size.
- **neko-white.ico** -- Built here with `tools/png_to_ico.py` -- the white variant shipped without an icon of its own. Bilinear resample, which reproduces the antialiasing of the three original icons to within about a point of soft-edge coverage at every size.

---

## [`raw/`](raw) -- originals

Untouched originals, kept for provenance. Nothing here is consumed by a project directly -- the curated copies in the category folders are. Names in this folder are whatever they arrived as.

| File | Shape | Size | sha256 | Feeds |
|---|---|---|---|---|
| [`NekoLib_Logo.png`](raw/neko-logo/NekoLib_Logo.png) | PNG 2816×1536 | 6.4 MB | `ec1f15f5f398` | _unused_ |
| [`Neko_Logo_Blueish.ico`](raw/neko-logo/Neko_Logo_Blueish.ico) | ICO 16/32/48/64/128/256 | 152 KB | `6cff0db838f7` | [`neko-blue.ico`](windows_icons/neko-blue.ico) |
| [`Neko_Logo_Blueish.png`](raw/neko-logo/Neko_Logo_Blueish.png) | PNG 838×855 | 306 KB | `7adcfdeaee0a` | [`neko-blue.png`](logos/neko-blue.png) |
| [`Neko_Logo_Gray75_AA.png`](raw/neko-logo/Neko_Logo_Gray75_AA.png) | PNG 838×855 | 18 KB | `8bf40e5f53af` | [`neko-gray.png`](logos/neko-gray.png), [`neko-gray.ico`](windows_icons/neko-gray.ico) |
| [`Neko_Logo_Purple.ico`](raw/neko-logo/Neko_Logo_Purple.ico) | ICO 16/32/48/64/128/256 | 116 KB | `a307f4347ceb` | [`neko-purple.ico`](windows_icons/neko-purple.ico) |
| [`Neko_Logo_Purple.png`](raw/neko-logo/Neko_Logo_Purple.png) | PNG 838×855 | 18 KB | `558f2978f4f0` | [`neko-purple.png`](logos/neko-purple.png) |
| [`Neko_Logo_PurpleLight.ico`](raw/neko-logo/Neko_Logo_PurpleLight.ico) | ICO 16/32/48/64/128/256 | 116 KB | `375461422cf9` | [`neko-purple-light.ico`](windows_icons/neko-purple-light.ico) |
| [`Neko_Logo_PurpleLight.png`](raw/neko-logo/Neko_Logo_PurpleLight.png) | PNG 838×855 | 18 KB | `6da93cf0b76c` | [`neko-purple-light.png`](logos/neko-purple-light.png) |
| [`Neko_Logo_White.png`](raw/neko-logo/Neko_Logo_White.png) | PNG 838×855 | 18 KB | `74144c8bc3af` | [`neko-white.png`](logos/neko-white.png), [`neko-white.ico`](windows_icons/neko-white.ico) |

