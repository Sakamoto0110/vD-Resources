# dev/

## Shared assets — read before hunting for an icon or logo

Icons, logos and other reusable assets for **every** project under this folder
live in one place: `C:\Users\Sakamoto\dev\.resources` (the private repo
`vD-Resources`). It has a CLI, `vdr`, that works from any directory.

```bash
vdr search neko                      # find by alias or tag
vdr get neko-purple-light --abs      # absolute path, for a project file
vdr info neko-purple-light           # colors, sizes, provenance, caveats
vdr cp neko-purple-light ./assets/   # copy it into the project
```

If `vdr` is not on `PATH` in this shell, call
`C:\Users\Sakamoto\dev\.resources\vdr.cmd` directly — same tool.

Do not search the project tree for an asset, generate a replacement, or copy one
in by hand under a new name. An alias addresses exactly one file; a tag selects a
group.

**Full contract, including how to wire an icon into a `.vcxproj` or `.csproj`:**
[`.resources/AGENTS.md`](.resources/AGENTS.md) — read it before adding, removing
or converting anything in the store.

@.resources/AGENTS.md
