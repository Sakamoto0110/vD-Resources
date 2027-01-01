# Shared asset store — instructions for agents

Reusable assets for every project under `%USERPROFILE%\dev` live in one
place: **`%USERPROFILE%\dev\.resources`** (the private repo `vD-Resources`).

**If a task needs an icon, a logo, or any reusable asset, look here first.** Do
not search the project tree for one, do not generate a new one, and do not copy
an asset in by hand under an ad-hoc name — that is the duplication this store
exists to end.

## Finding an asset

`vdr` is the interface. It works from any directory.

```bash
vdr list                        # everything in the store
vdr search neko                 # by alias or tag; --F also searches paths
vdr get neko-purple-light       # the path an alias resolves to
vdr get neko-purple-light --abs # absolute, for pasting into a project file
vdr info neko-purple-light      # colors, sizes, provenance, usage notes
vdr get [icon,white]            # every file carrying all those tags
```

If `vdr` is not on `PATH` in the current shell, call it directly — same tool:

```bash
%USERPROFILE%\dev\.resources\vdr.cmd get neko-purple-light --abs
```

A **set** is files that came from one source and belong together — a script's
output, or a raw original feeding several curated files. A set spans categories
by nature, since one logic gate is a PNG *and* an SVG *and* a row in a JSON, so
no folder can group it. `vdr sets` lists them, `vdr info` names the set on any
member and lists the outputs on a generator, and `MANIFEST.md` has a Sets table.

```bash
vdr sets                        # every set, and which categories it spans
vdr sets --members              # with every file
vdr get [logic-gates]           # the set as paths, via its shared tag
```

**An alias addresses exactly one file. A tag selects a group.** `neko-purple`
is one specific `.ico`; `[icon,purple]` is every purple icon. Short aliases
currently exist only for the `.ico` files — the PNG marks answer to their
filenames (`neko-purple-light.png`).

Read [`MANIFEST.md`](MANIFEST.md) for the full inventory with previews. Never
edit it by hand: it is generated from `manifest.json` by `tools/gen_manifest.py`.

## Using an asset in a project

Copy it in with `vdr cp` — that keeps the curated name, so the reference stays
greppable back to the store:

```bash
vdr cp neko-purple-light ./MyApp/assets/
```

A tag copies the whole set in one go, which is how a generated set is meant to
be pulled — the destination has to be a folder that already exists:

```bash
vdr cp [logic,sprite] ./PixieEngine/assets/    # every sprite in the set
vdr cp gates.json ./PixieEngine/assets/        # the data that goes with them
```

Check what a selector covers with `vdr get [tags]` before copying; it prints the
same list without writing anything.

### C++ / Win32 — window and executable icon

Put the `.ico` next to the project, reference it from a `.rc`, and compile that
into the binary:

```rc
// app.rc
#define IDI_APPICON 101
IDI_APPICON ICON "assets\\neko-purple-light.ico"
```

```xml
<!-- in the .vcxproj -->
<ItemGroup>
  <ResourceCompile Include="app.rc" />
</ItemGroup>
```

Explorer shows the **lowest-numbered** `ICON` resource as the executable icon.
For the window icon, load it into the window class — both slots, or the title
bar keeps the default:

```c
WNDCLASSEXW wc = { sizeof(wc) };
wc.hIcon   = LoadIconW(hInstance, MAKEINTRESOURCEW(IDI_APPICON));   // alt-tab, big
wc.hIconSm = LoadIconW(hInstance, MAKEINTRESOURCEW(IDI_APPICON));   // title bar, small
```

On an existing window instead: `SendMessageW(hwnd, WM_SETICON, ICON_BIG, (LPARAM)hIcon)`
and again with `ICON_SMALL`.

### C# — WPF / WinForms

```xml
<PropertyGroup>
  <ApplicationIcon>assets\neko-purple-light.ico</ApplicationIcon>
</PropertyGroup>
```

That sets the executable icon. For the WPF window icon, also include it as a
resource and point the window at it:

```xml
<ItemGroup>
  <Resource Include="assets\neko-purple-light.ico" />
</ItemGroup>
```

```xml
<Window ... Icon="assets/neko-purple-light.ico">
```

WinForms: `this.Icon = new Icon("assets/neko-purple-light.ico");` or set the
form's `Icon` property in the designer.

## Adding a new asset

```bash
vdr add ./thing.png image "[brand,ui]"        # copy in, curate, tag, register
vdr add ./thing.png ico --alias thing         # converts to .ico on the way in
```

`add` puts the untouched original in `raw/`, writes the curated copy into the
category its type maps to, registers the aliases, and rebuilds the manifests.
It refuses before copying anything if an alias is already taken. Afterwards,
replace the `TODO` description it leaves in `manifest.json` and re-run
`vdr sync`.

Never write into a category folder by hand without running `vdr sync` after —
the manifest is the index everything else relies on.

### A set of generated files

If a script produced the assets, register them as a set rather than one at a
time, and store the script too — the assets are only reproducible with it.

```bash
vdr add ./make_sprites.py script --name make_sprites \
    --category scripts/my-set --batch my-set
cp ./README.md scripts/my-set/README.md      # documents it; not a manifest item
vdr addset ./out sprite "[my-set]" --glob "*.png" --name-tags \
    --generated-by scripts/my-set/make_sprites.py \
    --description 'One description for the whole set.'
```

- **Category says what a file *is*, not where it came from.** PNGs go to
  `sprites/` or `images/`, SVGs to `vectors/`, a JSON of coordinates to `data/`.
  A set spanning three categories is normal — the shared tag holds it together,
  which is what tags are for. Do not invent a `generated/` category.
- `--generated-by` skips the `raw/` copies on purpose. `raw/` archives what
  arrived from outside; generated output's provenance is the script and the
  exact command, recorded in the script's entry.
- Keep a script's filename as its own README types it, `--name` if needed. For a
  script the filename is an interface, so the kebab-case rule yields to it.
- Record the exact command, the interpreter and library versions, and whether the
  outputs form one versioned set, in the script's `notes`.

**An add is not finished until it is committed and pushed.** The store is a git
repo, and an asset that only exists in this folder is an asset the other
machines do not have. So the full sequence is:

```bash
vdr add ./thing.png image "[brand,ui]"   # lands with description: TODO
#   ... write the real description in manifest.json ...
vdr sync
vdr commit --push                        # message written for you
```

`vdr commit` shows the paths and the message and asks before writing anything;
`--yes` skips the question. After a plain `vdr add` it composes the message
itself; for any other change it asks for `-m` rather than guessing. Check where
things stand at any time with `vdr status`, or `vdr status --check`, which exits
1 if anything is uncommitted or unpushed.

## Third-party assets and their licence

An asset from outside records `license` and, when the licence has to travel
with it, `license_file` pointing at the licence text inside the store. `vdr cp`
then copies that file alongside automatically:

```bash
vdr cp inter ./PixieEngine/assets/
#   fonts/inter-regular.ttf   -> ...
#   + fonts/inter-license.txt -> ...  (licence, copied with it)
```

This is not bookkeeping. The SIL OFL requires its text to accompany the font
wherever the font goes, so a game that ships `inter-regular.ttf` must ship the
licence too — the tool carries the obligation so nobody has to remember it.
`del` and `purge` refuse to remove a licence file anything still points at, and
a `license_file` naming a file that is not in the store is a validation error.

**Never strip a licence file out of a copy to tidy a folder.** If an asset's
terms are in your way, say so and ask — do not ship it without them.

## Packs: third-party bundles held whole

A pack is a bought or downloaded bundle of hundreds of sprites that nobody
curated one by one. It is **one entry**, not one per file — in the bundles here
`idle.png` appears nineteen times, so a global alias per sprite is impossible,
and 1410 rows would push `MANIFEST.md` past the size GitHub still renders.

```bash
vdr packs                       # every pack, with counts, formats and terms
vdr packs --sections            # and the section names
vdr packs --animated            # which sprites move, and in how many frames
vdr get megapack --abs          # the pack folder
```

Look inside with `vdr ls`. It reads the pack's own inventory, so it costs
nothing however big the pack is. Shell glob rules: `*` stays inside one
folder, `**` crosses any number of them; a path with no wildcard lists that
folder and everything beneath it.

```bash
vdr ls megapack:AnimalPack/Bear              # Bear and all its subfolders
vdr ls "megapack:AnimalPack/Bear/*.png"      # only PNGs directly in Bear
vdr ls "megapack:AnimalPack/Bear/**/*.png"   # PNGs in Bear at any depth
vdr ls "**/idle.png"                         # every idle.png in every pack
vdr ls megapack:AnimalPack --dirs            # counts per folder instead
vdr ls "megapack:**/*.gif" --abs             # absolute paths, for piping
```

Paths are shown relative to the pack's sections, without the vendor's wrapper
folder; typing the wrapper in works too.

**Every sprite in a pack is tagged**, and `vdr ls` filters on the tags:

```bash
vdr ls "[bear,idle]"                          # by tag, across every pack
vdr ls megapack:AnimalPack "[attack]"         # a folder, filtered by tag
vdr ls "[cat,die]" --show-tags                # see each sprite's tags
vdr ls --tags                                 # every tag in the packs, counted
vdr ls "[cat]" --tags                         # what else would narrow 323 cats
vdr ls "[bear,idle]" --copy-to ./assets/      # copy exactly what was listed
vdr cp megapack:AnimalPack/Bear/Polar ./assets/   # any folder or file, not only a section
```

**Look at the tags before filtering by them.** `--tags` counts the tags in any
selection, grouped into kind, view, motion, shape and subject. It is also how
to catch a word that means more than you think: `[cat]` holds cat beds and
cat rooms as well as cats -- `prop 28, terrain 15` in its summary -- so the
cats alone are `[cat,creature]`.

A sheet whose cut was checked says how to slice it — `strip, 6 frames of
384x128`, `grid 4x2, 8 frames of 64x64`. One that was not says **`sheet, cut not
verified`**, and means it: do not slice it by assuming square frames. That
assumption was tested and was wrong for 29 of 51 plain-looking strips — a
192x32 sheet of wolves is four frames of 48, and cutting it into six squares of
32 slices every wolf in half. Check the picture, then record a `layout`.

Tags come in three layers, and only the last is stored:

- **path** — the words in folders and filename, through `packs/vocabulary.json`.
  Every word must have a decision there; one without is a question.
- **measured** — `animated`, `spritesheet`, `size-16` … `size-large`, from
  dimensions and frame count. It says *whether* a sheet moves, never how to cut
  it. Recomputed from the inventory every time.
- **decided** — what a person added or removed, per folder, in
  `packs/<pack>/tags.json`. A folder's entry applies to everything beneath it,
  and the nearest one wins. This is also the only source of a cut:
  `"layout": "strip"`, `"strip:384"`, `"grid:64"`, `"grid:48x32"`, or `"single"`
  (not an animation).

**Ambiguity is never resolved by guessing.** A word whose meaning is unclear
is left off; a word that might merge with another is kept as the vendor wrote
it; a row of squares with no motion word is not called an animation. All of them are
listed by `vdr questions`, for the owner to decide:

```bash
vdr questions                 # every open question, grouped, with evidence
vdr questions --kind strip    # just one group
```

Answers go where they apply everywhere — a word into `vocabulary.json`, a
folder into its pack's `tags.json` — so nothing is asked twice. **Do not answer
a question yourself to make it go away**: it is open because the evidence did
not settle it.

Pull a section out with `pack:section` — the folders inside it come along,
which is not cosmetic: `idle.png` occurs nine times inside one section alone,
and those folders are the only thing keeping them apart.

```bash
vdr cp megapack:AnimalPack ./PixieEngine/assets/     # 461 sprites, tree intact
vdr cp "megapack:UI Bundle" ./assets/                # quote a name with spaces
vdr cp topdown-basic ./assets/                       # the whole pack
```

It asks before copying and names the count; `--yes` skips that, `--force`
replaces an existing destination folder. Naming a section that does not exist
lists the ones that do.

`--exclude PATTERN` (repeatable) drops any file or folder whose own name
matches, at any depth — the parts of a bundle worth leaving behind are rarely a
whole section:

```bash
vdr cp megapack:BONUS ./assets/ --exclude PixelChess --exclude IceChess --exclude WoodChess
vdr cp megapack:BONUS ./assets/ --exclude "*.gif" --exclude "*.aseprite"
```

**Look before you exclude.** A section's name is the vendor's and says little:
megapack's BONUS holds a complete playable character among its chess sets.
`vdr info <pack>` carries notes on what each pack actually contains.

Inside a pack, a sprite is reached **by section and path**, not by alias. The
pack's own `inventory.json` carries the per-sprite detail — path, format,
dimensions, frames, bytes, and both a byte hash and a pixel hash — and the
store reads that instead of walking the files, which is why a 1031-sprite pack
costs one row and no scan time.

To bring one in:

```bash
vdr pack <folder> <alias> "[tags]" --license "<terms>"
```

The folder must carry an `inventory.json`; that file is the only measurement
there is. **`--license` is required**, and `unknown` is an acceptable answer —
what is not acceptable is leaving it unsaid. A pack with no `license`, or with
no alias, fails validation.

**Do not record who bought it.** Vendor, product and date identify a purchase;
an e-mail address or account name is personal data that would then live in
every clone. Keep the receipt outside the repo.

**A receipt is not a licence.** It proves the purchase, not what the terms
permit. If the terms were not captured, say so in `license` rather than
guessing a grant.

## Materials: PBR texture sets

A PBR material is a set of maps that only mean something together, so it is
**one entry and one folder**: `materials/<collection>/<alias>/`, holding its
`material.json` and the one variant committed to git. Every other variant is
listed in that record and lives outside git: by sha256 in the local cache, or,
for Poly Haven, by the URL and md5 the provider publishes until `vdr fetch`
brings it in.

```bash
vdr materials                      # every material, its variants, what is cached here
vdr info floor-tile-1              # maps, colour spaces, normal convention, variants
vdr cp floor-tile-1 ./assets/      # the repo variant + material.json + licence text
vdr cp floor-tile-1 ./assets/ --res 4k --format png   # a cached variant
vdr cp "[scifi-vol3]" ./assets/    # a whole collection, one folder per material
vdr fetch floor-tile-1             # fill its local variants into the cache
```

`vdr cp` writes `./assets/<alias>/` with the maps at their relative paths, and
a `material.json` listing only what it copied, so a loader never goes looking
for a 4K map that stayed behind. **Read that record, not the filenames:**

- `color_space` per role. Basecolor is sRGB; normal, roughness, metallic, ao,
  height and edge are linear. Most of the scifi-vol3 PNGs are *tagged* sRGB
  anyway, normals included, so a loader that trusts the file's tag decodes
  them wrong.
- `normal.convention` is `opengl` (Y+, what Blender and glTF use) or `directx`
  (Y-: flip green). **One collection can mix them**: in scifi-vol3, four
  materials are DirectX and `floor-tile-1` is OpenGL.
- `normal.note` also flags vectors that are not unit length: `floor-tile-1`
  decodes to 0.53, so normalise after sampling.

The convention is **measured, never read off a name**: against the height map,
the green channel correlates with the vertical gradient positively for OpenGL
and negatively for DirectX, and red has to agree with the horizontal gradient
or the verdict means nothing. The numbers stay in `normal.measured`. Where
they do not settle it, the record says `unknown` and `vdr questions --kind
material` lists it. **Do not answer that by guessing.**

What goes in the repo is a size decision, made per import with `--repo`.
scifi-vol3 commits 2K JPG (about 9.6 MB a material); its 2K PNG would be 26 MB
and the 4K PNG 70 to 85 MB. Those JPGs are quality 100 but were exported apart
from the PNGs and differ from them (PSNR 28 to 50 dB), so the PNGs, which are
in the cache, are the lossless masters.

A packed `arm` map, the way Poly Haven ships one, is R = ambient occlusion,
G = roughness, B = metallic. That is glTF's order too, and was checked against
the separate maps of Poly Haven's `brick_wall_001`.

To bring materials in, register the archive they came from as a source, then
import from a staging folder carrying an `import.json`:

```bash
vdr source ./Pack.7z pack-archive "[pack,archive]" --license "..."
vdr material ./staging --collection pack --origin pack-archive \
    --repo jpg:2k --terms-file README.txt --license "..."
```

`import.json` is to a material what `inventory.json` is to a pack: for each
material, its alias, name, tags and folder, and every file by role, format,
resolution, size, sha256 and original name. The import checks every hash
before copying anything. Where `import.json` says `unknown` it measures the
convention, and it refuses if the two disagree. With `--origin`, `vdr fetch`
can rebuild the whole cache from the archive.

### From Poly Haven

Poly Haven publishes every texture under CC0, and its API lists each map's URL,
size and md5. So a Poly Haven material needs no staging folder:

```bash
vdr polyhaven brick_wall_001 --dry-run     # what it would import, and how big; downloads nothing
vdr polyhaven brick_wall_001               # 2K JPG downloaded and committed, 4K declared
vdr polyhaven rock_wall_08 --local 4k,png:8k
vdr fetch brick-wall-001 --res 4k --format jpg   # bring one declared variant in
```

The id is the end of the asset's page address, `polyhaven.com/a/<id>`. The
alias is that id in kebab-case, or `--alias`. The `--repo` variant (default
`jpg:2k`) is downloaded, checked against Poly Haven's md5, measured and
committed. Every `--local` variant (default `4k`, meaning the 4K JPG and the
4K PNG) is **declared, not downloaded**. Its files carry `url`, `md5` and
`bytes` and no sha256, and `vdr fetch` keeps a download only if it matches. A
4K material runs to about 20 MB as JPG and 115 MB or more as PNG. Ask for the
variant you need with `--res`/`--format`: a plain `vdr fetch <alias>`, or
`--all`, takes every declared one.

Poly Haven's keys map to roles in `tools/polyhaven.py`: Diffuse, nor_gl, Rough,
AO, arm, Displacement and Metal. Some are left out on purpose: `nor_dx` (the
same map with green flipped) and the blend, gltf and mtlx wrappers. **Every
other key is left out as an open question**: `Mask`, `Bump`, `spec`,
`spec_ior`, the anisotropy maps, colour variants such as `col_1`. It goes in
the record's `left_out`, and `vdr questions --kind material` lists it. The
owner answers by re-importing, `vdr polyhaven <id> --force --map Mask=opacity`,
or drops it for good with `--map Mask=-`; a re-import keeps the description,
notes and tags. A texture with no Diffuse is refused until `--map` says which
map is its colour.

The normal convention is still measured. Poly Haven's `nor_gl` label goes in
as a claim to check. If the height map says otherwise, the import refuses. If
the height map does not settle it, the convention stays `unknown`.

EXR is refused: it is linear float even for the basecolor, so one colour space
per role would be wrong for it. The record keeps the asset's authors, its
publication date and Poly Haven's `files_hash`. CC0 asks for no credit, but the
names are there for anyone who wants to give it.

**An import is not finished until it is committed and pushed**, the same as an
add. It lands with its description as `TODO`, so the full sequence is:

```bash
vdr polyhaven brick_wall_001 --dry-run   # check the maps, the open ones, the size
vdr polyhaven brick_wall_001             # lands with description: TODO
#   ... write the real description in manifest.json, from what the maps show,
#       and a note for anything a loader has to know ...
vdr sync
vdr questions --kind material            # anything left open for the owner
vdr commit -m "Add Poly Haven material brick-wall-001" --push
```

`vdr commit` writes its own message only after a single `vdr add`; after an
import it asks for `-m`. The same holds for `vdr material`.

A material folder holds exactly the files its record lists as `repo`. Anything
else in it is a validation error, so **never write into `materials/` by
hand**. To change what is committed, re-import with `--force`.

## Large files: sources

Some things never go in the repo — a portable binary, an installer, a big
archive. Git is append-only, so one 200 MB commit is 200 MB in every clone
forever. Those are tracked as **sources**: a row with a URL and a sha256 and no
file in the store.

```bash
vdr list                        # sources are listed at the end
vdr info vlc-portable           # url, version, license, hash, cache state
vdr fetch vlc-portable          # download it into .cache/ (git ignores it)
vdr get vlc-portable --abs      # where the fetched copy is
vdr cp vlc-portable ./tools/    # copy it out, once fetched
```

**If a task needs a large third-party binary, check `vdr list` for a source
before downloading anything yourself.** Fetching through `vdr` verifies the
hash; a hand-rolled download verifies nothing.

Read commands never hit the network: `vdr get` on an unfetched source tells you
to fetch it rather than quietly pulling hundreds of megabytes. If a fetch fails
on a hash mismatch, **do not work around it** — the remote file changed under
its URL, which is a thing to report, not to bypass.

To declare a new one:

```bash
vdr source <url> <alias> "[tag,tag]" --version 1.2.3 --license MIT
```

It downloads once to record the hash and size, writes the row, and leaves the
description as `TODO` for you to fill in — same as `vdr add`, and it wants the
same `vdr commit --push` afterwards. `vdr untrack <alias>` drops a declaration.

**Never commit a large binary into a category folder instead.** If something is
big enough that you hesitated, it is a source.

### Large files with no URL: local sources

A purchase, an export of your own, an archive whose download page is gone:
give `vdr source` a file instead of a URL and it holds the file in the cache,
declared by sha256 and size.

```bash
vdr source ./Pack.7z pack-archive "[tags]" --license "..."   # a path, not a URL
vdr fetch pack-archive                    # where it is missing: says so, exit 1
vdr fetch pack-archive --from E:\Pack.7z  # carried in by hand, checked first
```

The cache is `.cache/` in the store, which git ignores. Set `VDR_CACHE` to put
it on another drive. **A local source is not a backup**: git keeps its hash,
not its bytes. If a carried-in copy fails the hash, it is not the same file,
so do not work around it.

## What not to do

- Do not generate a replacement icon or logo. If the store has no fitting
  asset, say so and ask.
- Do not copy an asset into a project under a renamed file. Keep the curated
  name so it greps back here.
- Do not bring the same bytes into the store twice. Two curated files with one
  sha256 is a validation error, whatever they are named or wherever they sit —
  the second copy is the duplication this store exists to end, and it will
  drift from the first. Add an alias or a tag instead. (`raw/` is exempt: an
  original being byte-identical to the file it feeds is the normal case.)
- Do not edit `MANIFEST.md`; it is generated.
- Do not create a category folder by hand. The scanner treats any top-level
  folder as a category, so one made by hand becomes a second home for a kind
  of thing that already has one — an `imagens/` beside `images/`. `vdr sync`
  warns about any folder that `layout.categories` in `manifest.json` does not
  declare; `vdr add` declares one it creates itself, so a warning means a human
  made it. It is a warning, not a block: fix it, do not learn to scroll past it.
- Do not delete from `raw/` — it is the provenance archive. `vdr del` removes a
  curated file and keeps the original; `vdr purge` removes both and asks first.
- Do not delete a generator, and do not work around the refusal. `del` and
  `purge` stop while anything records the file as its source. For generated
  assets the script is the only route back to the files, so removing it turns a
  reproducible set into art nobody can redraw, carrying a provenance note that
  now lies. If a generator really must go, retire the assets it produced first.

## Notes on the neko mark

Same silhouette in every variant, so they are drop-in swaps.

| Alias | Color | Use |
|---|---|---|
| `neko-purple` | `#7D3E6E` | primary |
| `neko-purple-light` | `#A4779A` | lighter, better on dark |
| `neko-blue` | `#3A596B` | textured original, brush strokes |
| `neko-gray` | `#4B4B4B` | neutral, no brand color |
| `neko-white` | `#FFFFFF` + `#FF0094` eye | dark backgrounds only |

`neko` alone resolves to the primary purple icon. Every `.ico` carries
16/32/48/64/128/256 px frames. The mark is drawn with hairline strokes: it
reads well from 32px up, but thins out badly at 16px — for a tray icon prefer a
solid glyph over shrinking this one.

---

This file is the source of truth. Sessions in other projects reach it through
thin pointers at `%USERPROFILE%\dev\CLAUDE.md` and
`%USERPROFILE%\dev\AGENTS.md`, because agents discover instruction files by
walking *up* from the working directory and never descend into sibling folders.
