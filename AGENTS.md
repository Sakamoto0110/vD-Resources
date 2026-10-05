# Shared asset store — instructions for agents

Reusable assets for every project under `C:\Users\Sakamoto\dev` live in one
place: **`C:\Users\Sakamoto\dev\.resources`** (the private repo `vD-Resources`).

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
C:\Users\Sakamoto\dev\.resources\vdr.cmd get neko-purple-light --abs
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

## What not to do

- Do not generate a replacement icon or logo. If the store has no fitting
  asset, say so and ask.
- Do not copy an asset into a project under a renamed file. Keep the curated
  name so it greps back here.
- Do not edit `MANIFEST.md`; it is generated.
- Do not delete from `raw/` — it is the provenance archive. `vdr del` removes a
  curated file and keeps the original; `vdr purge` removes both and asks first.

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
thin pointers at `C:\Users\Sakamoto\dev\CLAUDE.md` and
`C:\Users\Sakamoto\dev\AGENTS.md`, because agents discover instruction files by
walking *up* from the working directory and never descend into sibling folders.
