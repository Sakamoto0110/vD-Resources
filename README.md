# vD-Resources

Shared store for reusable assets across the projects in `dev/` — icons, logos,
and whatever else earns a place here later. One repository so an asset is
curated, named, and described **once**, instead of being copied between projects
under a slightly different name every time.

Start at **[MANIFEST.md](MANIFEST.md)** — it lists every file with a preview, its
description, dimensions, colors, and where it came from.

## Layout

```
raw/            originals, exactly as they arrived — never consumed directly
<category>/     curated, normalized, ready to use (windows_icons/, logos/, ...)
tools/          scripts that convert assets and rebuild the manifest
MANIFEST.md     generated index — read this first
manifest.json   the same inventory, machine-readable
```

`raw/` is the provenance archive. Names in there are whatever they came with,
and files are kept byte-for-byte even when a curated copy is identical — the
point is being able to prove what the original was. Everything else is a
category: a flat, purpose-shaped folder (`windows_icons/` for `.ico`,
`logos/` for the transparent PNG marks). New categories and subcategories get
added as new kinds of asset show up; the manifest picks them up automatically.

## Naming

Raw filenames don't matter. Curated ones do — they are what you type in a
`.csproj` or an `<Image Source>`, so they follow one rule:

```
<family>-<variant>[-<modifier>].<ext>        lowercase, kebab-case, ASCII
```

```
neko-purple.ico            family=neko  variant=purple
neko-purple-light.ico      family=neko  variant=purple  modifier=light
```

- No spaces, no capitals, no underscores, no version numbers or dates. A newer
  file replaces the old one — that's what git history is for.
- `family` groups assets that share an identity (`neko`), so files sort together
  and can be promoted into a subfolder later without a rename.
- The same logical asset keeps the same stem across categories:
  `logos/neko-white.png` and `windows_icons/neko-white.ico` are the same mark.
- Describe the asset, not its use. `neko-white`, not `neko-for-dark-titlebar` —
  the use goes in the manifest description, where it can change without breaking
  every reference.

### Aliases

A filename is what a project references; an **alias** is what you *call* a file
when asking for it — "use the neko-blue icon". Every curated file carries an
`aliases` list in `manifest.json`, and:

- **Its own filename is always an alias**, injected automatically. You never
  write that one.
- **An alias resolves to exactly one file, store-wide.** To reach a *group* —
  every purple thing, every icon — use tags. That is the split: aliases address,
  tags select.
- A file can have several. `windows_icons/neko-purple.ico` answers to
  `neko-purple.ico`, `neko-purple`, and plain `neko`.
- Lowercase, kebab-case, ASCII.

Uniqueness is enforced, not just documented: `gen_manifest.py` refuses to write
anything if two files claim the same alias, and names both culprits.

Because the same stem is reused across categories on purpose, the bare stem goes
to the **icon** (`neko-blue` → `windows_icons/neko-blue.ico`) and the PNG mark
takes a `-logo` suffix (`neko-blue-logo`). `neko` and `neko-logo` point at the
primary purple, so the common case has a one-word name. [MANIFEST.md](MANIFEST.md)
carries the full alias → file table.

## Adding an asset

1. Drop the original into `raw/<batch>/` under whatever name it has.
2. Put the curated copy in the right category, named by the rule above. If it
   needs converting, use a script in `tools/` so the recipe is reproducible.
3. Run the generator and fill in the `TODO` description it leaves behind:

```bash
python tools/gen_manifest.py
```

It rescans the tree, recomputes every measurable field (size, sha256,
dimensions, icon sizes, dominant colors), preserves the descriptions, tags and
aliases already written in `manifest.json`, and rewrites both manifest files. It
also validates aliases and reports anything that disappeared since the last run,
so neither a collision nor a deletion slips through silently. `--check` verifies
without writing, for a hook or CI.

## Tools

| Script | What it does |
|---|---|
| [`tools/gen_manifest.py`](tools/gen_manifest.py) | Rebuilds `MANIFEST.md` + `manifest.json` from the tree. |
| [`tools/png_to_ico.py`](tools/png_to_ico.py) | PNG → multi-resolution `.ico`, matching this set's format and antialiasing. |

Both need Pillow (`pip install pillow`).

The `.ico` builder is worth a note: the source art has a **binary alpha
channel**, so every bit of smoothing an icon has is produced by the downscale.
The icons this set started from measure 69.5/45.4/36.9/27.2/13.7/7.0% soft-edge
pixels at 16/32/48/64/128/256px, and a bilinear resample reproduces that within
about a point at every size — LANCZOS lands ~6 points harder at 16px and ~11 at
48px, sharper but visibly not a sibling. Hence bilinear as the default. It also
writes BMP frames below 256px and PNG at 256, which is the layout legacy Win32
icon loaders can actually read.

```bash
python tools/png_to_ico.py raw/neko-logo/Neko_Logo_White.png windows_icons/neko-white.ico
```

## The neko mark

Same silhouette in every variant, so they are drop-in swaps for each other.

| Variant | Color | Use |
|---|---|---|
| `neko-purple` | `#7D3E6E` | primary |
| `neko-purple-light` | `#A4779A` | lighter, better on dark |
| `neko-blue` | `#3A596B` | the textured original, brush strokes rather than a flat fill |
| `neko-gray` | `#4B4B4B` | neutral, when a UI has no brand color |
| `neko-white` | `#FFFFFF` + `#FF0094` eye | dark backgrounds only |

The mark is drawn with hairline strokes. It reads well from 32px up; at 16px the
lines thin out badly, so use a solid glyph for tray icons rather than shrinking
this one further.
