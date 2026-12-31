# vD-Resources

Shared store for reusable assets across the projects in `dev/` — icons, logos,
and whatever else earns a place here later. One repository so an asset is
curated, named, and described **once**, instead of being copied between projects
under a slightly different name every time.

Start at **[MANIFEST.md](MANIFEST.md)** — it lists every file with a preview, its
description, dimensions, colors, and where it came from.

## How agents find this

[`AGENTS.md`](AGENTS.md) is the contract for coding agents — where assets live,
how to reach them with `vdr`, how to wire an icon into a `.vcxproj` or
`.csproj`, and what not to touch. It is the single source of truth; everything
else just routes to it, because agents discover instruction files by walking
**up** from the working directory and never descend into sibling folders:

| File | Reached by |
|---|---|
| `AGENTS.md` | Codex, working anywhere in this repo |
| `CLAUDE.md` | Claude Code, when this folder is added to a session |
| `../CLAUDE.md`, `../AGENTS.md` | any session in any project under `dev/` |

The two files in `dev/` are short pointers and live outside this repo (`dev/` is
not a git repository). On a new machine, recreate them from the copies in
[`templates/`](templates).

## Layout

```
raw/            originals, exactly as they arrived — never consumed directly
<category>/     curated, normalized, ready to use (windows_icons/, logos/, ...)
packs/          third-party sprite bundles, held whole
materials/      PBR materials: <collection>/<alias>/ with material.json + the repo variant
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

## vdr

`vdr` is the command line for the store. Run it from anywhere by putting this
folder on `PATH`; `vdr.cmd` (Windows) and `vdr` (sh) both forward to
`tools/vdr.py`.

| Command | |
|---|---|
| `vdr get <alias>` | path of the file an alias points at |
| `vdr get <alias> --src` | its raw original instead |
| `vdr get [tag1,tag2]` | every file carrying **all** those tags (`--any` for any) |
| `vdr search <str>` | find by alias or tag; `--F` also searches paths, raw included |
| `vdr exists <str>` | prints `true`/`false` and exits 0/1 to match; takes `--F` |
| `vdr info <alias>` | everything known about one file |
| `vdr list [category]` | what is in the store |
| `vdr tags` | every tag, with counts |
| `vdr sets [--members]` | files that came from one source and belong together |
| `vdr pack <folder> <alias>` | bring a third-party bundle in whole, as one entry |
| `vdr packs [--sections]` | the bundles held whole, with their terms |
| `vdr ls <pack[:path\|glob]>` | what is inside a pack; `*` one folder, `**` any depth |
| `vdr material <staging> --collection <c>` | import PBR materials; one variant to git, the rest to the cache |
| `vdr polyhaven <id>` | import a Poly Haven texture: 2K JPG to git, 4K declared by URL and md5 |
| `vdr materials` | every material, its variants, and what this machine has cached |
| `vdr add <file> [type] [tags]` | copy in, curate, tag, register |
| `vdr addset <folder> <type> [tags]` | register a whole generated set at once |
| `vdr reg <file> <alias>` | attach another alias |
| `vdr rem <alias>` | detach one (the file stays) |
| `vdr del <alias>` | delete the curated file, keep its raw |
| `vdr purge <alias>` | delete the curated file **and** its raw |
| `vdr cp <alias\|[tags]> <dest>` | copy one asset, or a whole tagged set, into a project |
| `vdr sync [--check] [--strict]` | rebuild the manifests; `--strict` also fails on a layout warning |
| `vdr status [--check]` | pending changes and unpushed commits; `--check` exits 1 on either |
| `vdr commit [-m] [--push]` | stage and commit the store, writing the message for you |
| `vdr source <url> [name] [tags]` | track a large file by URL instead of storing it |
| `vdr fetch <alias>` | download a source into the local cache (`--all`, `--verify`) |
| `vdr untrack <alias>` | drop a source declaration |

Read commands take `--abs` for absolute paths and `--json` where a table would
otherwise need parsing, so `vdr` composes into scripts and `.csproj` steps.

```bash
vdr get neko-purple --abs        # C:\...\windows_icons\neko-purple.ico
vdr cp neko-purple ./MyApp       # drop the icon into a project
vdr cp [logic,sprite] ./assets   # or a whole tagged set at once
vdr search "*.ico" --F           # globs work
```

Anything that changes the store rewrites both manifests and **rolls back** if
the result would not validate — an alias collision leaves the store exactly as
it was. `del` and `purge` ask before deleting (`--yes` to skip), and `purge`
refuses to remove a raw file that other curated files still cite, rather than
orphaning them.

Neither will delete a file that other items record as their **source**, and the
refusal happens before anything is removed — catching it afterwards would mean
deleting the file and only then finding the manifest unwritable. That matters
most for a generator: for a set of generated assets the script is the only route
back to the files, so losing it turns seventy-three reproducible sprites into
art nobody can redraw, with a provenance note that lies. A `source` naming a
file that is not in the store is a validation error too, so it cannot creep in
by hand-editing `manifest.json` either.

### Versioning

The store is a git repo, and an asset that reached the folder but not the
remote is an asset the other machines do not have. `vdr` does not commit behind
your back — `vdr commit` is the only command that writes history, and it shows
the file list and the message before asking.

```bash
vdr status                       # branch, pending paths, unpushed commits
vdr status --check               # exit 1 if anything is uncommitted or unpushed
vdr commit --push                # stage, commit, push
```

After a plain `vdr add` the message is written for you, in the same shape the
hand-written ones use — subject, then the item, file, aliases, tags and raw
source. Any other change (edited tooling, a deletion, two assets at once) is a
judgement call, so it asks for `-m` instead of guessing.

The good path keeps the description out of history as a `TODO`:

```bash
vdr add ./logo.png image "[brand,logo]"   # lands with description: TODO
#   ... write the real description in manifest.json ...
vdr sync
vdr commit --push
```

`vdr add --commit --push` does the whole loop in one go, which is the shortcut
rather than the good path: it commits with the description still `TODO`, and
says so. `vdr status --check` is the one to hang off a shell prompt or a
pre-flight check — note it answers a different question from `vdr sync --check`,
which compares the manifests against the files on disk and says nothing about
git.

### Packs — bundles held whole

A third-party bundle is one entry, not one per file. The three here hold 1410
sprites between them, and that is exactly why: `idle.png` occurs nineteen times
across them, so the store's rule that a filename is a globally unique alias
cannot survive contact with them — and 1410 rows would take `MANIFEST.md` to
roughly 0.8 MB, past the 512 KB where GitHub stops rendering markdown.

Held as packs instead, those 1410 sprites cost **three rows, 57 KB of manifest,
and no scan time at all**: the pack's own `inventory.json` is the measurement,
so a rescan stats one file per pack rather than walking a thousand.

```bash
vdr pack ./SomeBundle somepack "[sprite,pack]" --license "..."
vdr packs --sections
vdr ls "megapack:AnimalPack/Bear/**/*.png"   # look before copying
vdr ls "**/idle.png" --dirs                   # every idle.png, counted per folder
vdr ls "[cat]" --tags                         # the tags in a selection, counted
vdr cp megapack:AnimalPack ./assets/     # a section, 461 sprites, tree intact
vdr cp "megapack:UI Bundle" ./assets/    # quote a vendor name with spaces
```

A section copy keeps the folders inside it. That is not tidiness: `idle.png`
occurs nine times within one section, so those folders are the only thing
keeping its sprites apart. The section itself is found by stripping the folder
every sprite sits under — one bundle nests everything beneath a second copy of
its own name, another beneath a bare `Sprites/` — which is packaging rather
than structure.

`--license` is required and `unknown` is a fine answer; silence is not, and a
pack without it fails validation. Record the vendor, the product and the date —
never the buyer's e-mail or account, which would otherwise live in every clone.
A receipt proves a purchase, not a grant: if the terms were not captured, say
that instead of guessing.

### Declared categories

The scanner treats **any** top-level folder as a category. That is what lets a
second home for one kind of thing appear without anyone deciding to create it —
an `imagens/` next to `images/`, and now the store has two answers to the same
question. `layout.categories` in `manifest.json` says which folders are meant:

```
vdr: warning: imagens/ holds 1 file and is not a declared category, so the
scanner is treating it as one. Add it to layout.categories in manifest.json if
it belongs, or move those files into a category that exists
```

It **warns and still writes**. An undeclared folder is a question, not
corruption, and a bulk import should not stop dead on one. `vdr sync --strict`
exits 1 on it instead, for a pre-flight check or a hook. `vdr add` declares a
category it creates itself, so a warning always means a human made the folder.

The check reads directory names only — no hashing, no image decoding — so it
costs nothing next to the rescan it rides along with.

### Sets — what the folders cannot show

A set is the files that came from one source: a script's output, or a raw
original feeding several curated files. It **spans categories by nature** — one
logic gate is a PNG and an SVG and a row in a JSON — so a folder tree has to
pick one axis and lose the other. The manifest holds both at once, because
every member already names the same `source`:

```bash
vdr sets
#   logic-gates  (73 members)
#     from    scripts/logic-gates/logic_gates.py
#     across  data/ 1  sprites/ 60  vectors/ 12
```

`vdr info` names the set on any member and lists the outputs on a generator,
and `MANIFEST.md` carries a Sets table. Nothing moved on disk to make this
visible; the relationship was already declared and validated, it just was not
being read back out.

### One file, one copy

Two curated files with the same sha256 are a validation error, whatever they
are named and wherever they sit. This is the duplication the store exists to
end, and the one kind no folder layout can prevent: nothing stops a copy
landing beside the original under another name, and from then on the two drift.
The hash is recorded for every file anyway, so the check costs nothing.

`raw/` is exempt — a raw original being byte-identical to the curated file it
feeds is the normal case, not a mistake.

### Licences that have to travel

A third-party asset records `license`, and `license_file` when the terms require
the licence text to go wherever the asset goes. `vdr cp` then carries it:

```bash
vdr cp inter ./MyApp/assets/
#   fonts/inter-regular.ttf   -> ./MyApp/assets/inter-regular.ttf
#   + fonts/inter-license.txt -> ./MyApp/assets/inter-license.txt  (licence, copied with it)
```

The SIL OFL does not ask that a licence be filed somewhere, it asks that the
text accompany the font wherever it goes. Leaving that to whoever remembers is
how an exported game ends up out of compliance, so the tool holds the
obligation instead: `del` and `purge` refuse to remove a licence file anything
still points at, and a `license_file` naming a file that is not in the store is
a validation error, the same as a dangling `source`.

### Generated sets

A script that draws sixty sprites produces one asset conceptually and sixty
files practically. `vdr add` sixty times would mean sixty preflights, sixty
`raw/` duplicates and sixty descriptions for twelve drawings at five sizes:

```bash
vdr addset ./out sprite "[logic,logic-gates,gate]" \
    --glob "gate-*.png" --name-tags \
    --generated-by scripts/logic-gates/logic_gates.py \
    --description 'Logic gate body, ANSI symbol, white stroke on transparent.'
```

One preflight runs over every alias **before anything is copied**, so a set that
would collide costs nothing. The description is given once for the set — each
row in `MANIFEST.md` already carries its own filename and shape, which is where
the specifics belong. `--glob` is repeatable, and `--name-tags` tags each file by
its name segments while skipping numbers, so `gate-xor-64` is tagged `xor`
without the `64` becoming a kind of thing.

`--generated-by` records `derivation: generated` pointing at the script, and
**skips the `raw/` copies**. That is the dividing line: `raw/` archives what
arrived from outside, and for generated output the provenance is the generator
plus the command, which the script's own entry records. Sixty byte-identical
copies in `raw/` would prove nothing git does not already hold.

The generator itself goes in `scripts/<name>/`, together with a `README.md` that
documents it. That README is **not** a manifest item — `SKIP_FILES` drops
`README.md` at any depth — which is deliberate: a real usage document is prose
for a human, and an extract squeezed into a manifest field would be a worse
second copy that drifts from it. The script's `notes` point at it.

### Sources — large files, declared instead of stored

Some things do not belong in a git repo at all: a portable binary, an installer,
a multi-hundred-megabyte archive. Git is append-only, so a 200 MB file committed
once is 200 MB in every clone forever — even after a later delete — and the
`raw/` provenance rule would make it 400. GitHub refuses a single file over
100 MiB outright.

So the store carries the **recipe**, not the bytes:

```bash
vdr source https://get.videolan.org/vlc/3.0.21/win64/vlc-3.0.21-win64.zip \
    vlc-portable "[portable,player,windows]" --version 3.0.21 --license GPL-2.0-or-later
```

That downloads it once to compute the sha256 and size, then writes a row under
`sources` in `manifest.json` — url, filename, version, license, size, hash — and
**no file enters the repo**. The download lands in `.cache/<alias>/`, which
`.gitignore` covers; point `VDR_CACHE` elsewhere if you want it on another drive.

```bash
vdr fetch vlc-portable        # download it here
vdr fetch --all               # provision a fresh machine
vdr fetch --all --verify      # re-hash what is cached, trust nothing
vdr get vlc-portable --abs    # where the fetched copy is
vdr cp vlc-portable ./tools   # copy it out, once fetched
vdr untrack vlc-portable      # stop declaring it (--purge-cache drops the bytes)
```

A source is addressed exactly like a file — by alias, by tag, through `search`,
`info`, `get` and `cp` — and an alias still names exactly one thing, so a source
cannot take a name a file already has. The difference is that **read commands
never touch the network**: `vdr get` on a source that is not fetched tells you to
fetch it rather than quietly pulling 200 MB.

The hash stops being decoration. `fetch` streams the download a megabyte at a
time into `<file>.part`, hashes as it goes, and renames only on success — so an
interrupted fetch can never pass for a complete one. If the hash does not match
what the manifest promised, **nothing is kept** and any previously cached copy is
left untouched: the remote file changed under its URL, and that is something you
want to hear about rather than silently inherit.

`--no-fetch` registers a source without downloading it, for when you cannot
afford the transfer right now. The first `vdr fetch` then *records* the hash
instead of checking against one, and says so — that run verifies nothing.

A file with no URL at all, such as a purchase or an archive whose download page
is gone, is a **local source**: give `vdr source` a path instead of a URL. The
bytes go into the cache and the manifest records the hash. On a machine without
the file, `vdr fetch <alias>` says so, and `vdr fetch <alias> --from <file>`
takes a hand-carried copy only if it matches the hash. Git keeps the hash, not
the bytes, so a local source is not a backup.

### Materials — PBR sets, one folder each

A material's maps only mean something together, and what breaks one silently is
how to read them: which map is which, its colour space, and which way the normal
map's green channel points. So a material is one row and one folder,
`materials/<collection>/<alias>/`, whose `material.json` records all of that
and lists every file by sha256 with a tier. `repo` files are committed in the
folder. `local` files (other resolutions, lossless masters, previews) sit in the
cache under the same relative path.

```bash
vdr cp floor-tile-1 ./assets/                    # repo variant + material.json + licence
vdr cp floor-tile-1 ./assets/ --res 4k --format png
vdr fetch floor-tile-1                           # rebuild its cache: --from <folder|archive>,
                                                 # or the archive it came from, if that is cached
```

The normal convention is measured at import against the height map, never read
off a filename, and a collection can mix them. Details are in
[AGENTS.md](AGENTS.md#materials-pbr-texture-sets).

A Poly Haven texture comes in by id, `vdr polyhaven brick_wall_001`. The 2K JPG
is downloaded and committed. The 4K JPG and PNG are declared by the URL and md5
Poly Haven publishes, and only `vdr fetch` downloads them. A map whose meaning
is not settled (`Mask`, `col_1` ...) is left out and listed by `vdr questions`
until `--map KEY=ROLE` decides it. Details are in
[AGENTS.md](AGENTS.md#from-poly-haven).

### Search vs. get

`get` resolves: one alias, one file. `search` explores: it returns a list, and
finding nothing is a normal result rather than an error. Since every curated
filename is already an alias, what `--F` really adds is reaching **raw**
originals, which carry no aliases at all.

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
- Lowercase, kebab-case, ASCII. `vdr` folds case for you rather than refusing:
  `--alias Dummy` registers `dummy` and says so.

Uniqueness is enforced, not just documented: both `gen_manifest.py` and `vdr`
refuse to write anything if two files claim the same alias, and name both
culprits. Register and unregister with `vdr reg <file> <alias>` and
`vdr rem <alias>`; the filename alias is protected and can only change by
renaming the file.

**Right now only the `.ico` files carry short aliases** — the stem is
deliberately reused across categories, so `neko-blue` resolves to
`windows_icons/neko-blue.ico`, and the PNG marks answer only to their filenames
(`neko-blue.png`). `neko` points at the primary purple icon, so the common case
has a one-word name. [MANIFEST.md](MANIFEST.md) carries the full alias → file
table.

## Adding an asset

```bash
vdr add ./logo.png image "[brand,logo]"
vdr add ./photo.png ico --name dummy --alias dummy    # converts on the way in
```

That copies the file into `raw/<batch>/` untouched, writes the curated copy into
the category its type maps to under a kebab-cased name, registers the aliases,
and rebuilds the manifests. Left to itself it infers the resource type from the
extension and the tags from the file (format, family, dominant color,
transparency) — `--no-autos` and `--no-auto-tags` turn each off, and `--name`,
`--category`, `--batch` and `--alias` override the rest. Then write the
description it leaves as `TODO`.

**Asking for a type the file isn't converts it.** `vdr add photo.png ico` runs
the PNG through `png_to_ico.py`, files the result in `windows_icons/`, and
records it as `derivation: converted` with the raw PNG as its source — the same
provenance a hand conversion would leave. Without a converter for that pair it
says so instead of guessing.

**Nothing is copied until the whole thing is known to work.** Aliases are
checked for format and availability, and the destination for collisions, before
the first byte moves — so `vdr add photo.png ico --alias neko` fails with the
store untouched rather than leaving an orphan in `raw/`. If a later step fails
anyway, the files it created are removed again.

By hand it is the same three steps: original into `raw/<batch>/` under whatever
name it has, curated copy into the right category named by the rule above (use a
script in `tools/` if it needs converting, so the recipe is reproducible), then:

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
| [`tools/vdr.py`](tools/vdr.py) | The CLI above — query, register, add, delete. |
| [`tools/gen_manifest.py`](tools/gen_manifest.py) | Rebuilds `MANIFEST.md` + `manifest.json` from the tree. |
| [`tools/materials.py`](tools/materials.py) | Material records: scanning, validation, measuring the normal convention. |
| [`tools/polyhaven.py`](tools/polyhaven.py) | The Poly Haven API, and which of its keys map to which role. |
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
