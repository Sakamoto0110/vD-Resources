# Plan: tag sweep over the packs

Working document, not part of the store's contract. **Delete it when the sweep
is done** — by then the result lives in the code, the `tags.json` files and
`AGENTS.md`, and a finished plan left lying around reads as a promise.

Goal: make every sprite inside `packs/` findable and pullable by what it is —
`vdr ls "[bear,idle]"`, `vdr cp "[enemy,side-view]" ./assets/` — without making
a manifest row per sprite.

## Baseline, measured 2026-11-29

Re-measure before starting; if the numbers moved, the packs changed.

| | |
|---|---|
| sprites across the three packs | 1410 |
| leaf folders holding sprites | **221** (median 5 sprites, largest 30) |
| sprites getting ≥2 tags from path + filename alone | 98% |
| sprites getting ≥3 | **92%** |
| raw vocabulary from paths | 469 terms, noisy (see Phase 1) |
| PNGs that are horizontal strips, `frames=1` in the inventory | **763** |

How: tokenise each sprite's path below the pack's `section_root` plus its
filename without extension, splitting CamelCase and dropping digits; count leaf
folders as the parent directory of each sprite; a strip is `width > height and
width % height == 0`.

### Correction this plan depends on

`vdr packs` reports 68 animated sprites. That is wrong as a measure of
animation. The inventories count only GIF and .aseprite frames, and 763 PNGs
are animation strips stored as one image — `AnimalPack/Bear/Grizzly/BearDie.png`
is 384×32, twelve frames of 32×32, recorded as `frames: 1`. More than half the
packs is animation. 763 is an upper bound: a 512×256 tileset passes the same
test.

## Decision: where tags live

**`packs/<alias>/tags.json`, keyed by folder**, with per-file overrides only
where a file differs from its folder. About 221 entries, not 1410.

Not in `manifest.json`: per-sprite rows are exactly what holding a pack whole
avoids, and they would take `MANIFEST.md` back towards 0.8 MB, past GitHub's
512 KB render limit.

Not in `inventory.json`: that file is measured and regenerable. `tags.json` is
human-curated and never overwritten by a rescan — the same split as
`merge()`'s contract for the rest of the store.

Sketch:

```json
{
  "schema": "pack-tags/1",
  "folders": {
    "AnimalPack/Bear/Grizzly": {
      "tags": ["animal", "bear", "grizzly", "character", "side-view"],
      "source": {"mechanical": ["animal","bear","grizzly"], "semantic": ["character","side-view"]}
    }
  },
  "files": {
    "AnimalPack/Bear/Grizzly/BearDie.png": {"tags": ["die"], "strip": {"frames": 12, "frame": [32, 32]}}
  }
}
```

Recording which layer produced each tag lets Phase 1 and 2 be re-run without
touching what a human decided in Phase 3.

## Phases

### Phase 1 — Mechanical tags (code; deterministic; re-runnable)

- [ ] Tokens from folder segments and filename, CamelCase split, digits dropped.
- [ ] Normalisation table, in the repo:
  - plurals: `cats→cat`, `trees→tree`, `birds→bird`, …
  - vendor typos: `catt→cat` (from `attackcatt`), `collor→color`
  - stopwords and packaging noise: `bundle set pack paid free bonus sprites sprite pixel little individual example tx with of and`
- [ ] Animation-state vocabulary recognised in names: `idle walk run attack hurt die jump fly dash` (extend from what the sweep finds).
- Done when: every sprite has its mechanical tags, and the vocabulary after
  normalisation is listed with counts for review.

### Phase 2 — Measured tags (code)

- [ ] **Strip detection**: `width = k·height`, `height ≤ 64`, `k ≥ 2`, and an
      animation verb in the name → `strip` with frame count and frame size.
      Store it per file in `tags.json`. Fixes the 68 in `vdr packs`.
- [ ] Size class from frame height: 16 / 32 / 48 / 64 / larger.
- [ ] Shape class: `tileset`, `sheet`, `single`.
- Done when: `vdr packs` reports GIF animation and strip animation separately,
  and the false positives (tilesets) are listed for review.

### Phase 3 — Semantic tags (needs eyes; the only expensive phase)

What paths do not say: **what the thing is** — character, enemy, NPC, animal,
tile, prop, UI, icon, effect, background — and **perspective**, top-down or
side-view.

- [ ] One contact sheet per section: one representative frame per leaf folder,
      labelled with the folder path. A single vision call judges 20–40 folders.
      Roughly 10–15 calls for all three packs, not 1410.
- [ ] Output is a *proposed* `tags.json` diff, never written straight in.
- Done when: every leaf folder has a semantic tag proposed and reviewed.

### Phase 4 — Controlled vocabulary and review

- [ ] `packs/vocabulary.json`: allowed tags with their synonyms, so `die`,
      `death` and `dead` cannot all appear.
- [ ] Validation refuses a tag outside the vocabulary.
- [ ] Human review of each pack's semantic layer before it is committed.

### Phase 5 — Wire into vdr

- [ ] `vdr ls "[tag,tag]"` inside packs, combinable with a glob:
      `vdr ls "megapack:AnimalPack/**" "[idle]"` or similar.
- [ ] `vdr cp` by tag, and **by path inside a pack** —
      `vdr cp megapack:AnimalPack/Bear/Polar ./assets/`. Today `cp` takes only
      a whole section; `vdr ls` shows folders that cannot be copied alone.
- [ ] `vdr tags` includes pack tags, marked as such.
- [ ] Validation: every path in a `tags.json` exists in that pack's inventory;
      every tag is in the vocabulary.
- [ ] Coverage report: leaf folders with no semantic tag yet. This is what a
      resumed sweep starts from.

## Execution

In chunks that each end in a commit, because the sweep will not fit one round:
one pack, or one section of `megapack`, per chunk — tag, review, commit.

Idempotent by construction: Phases 1 and 2 are regenerated from scratch each
run; Phase 3's layer is only ever added to. A chunk interrupted half-way is
resumed from the coverage report, not redone.

Order:

1. `topdown-basic` — 12 sprites, one section. Proves the pipeline end to end.
2. `sprites-free` — 367 sprites, 26 sections from many authors; the messiest
   naming, so it stresses Phase 1's normalisation.
3. `megapack` section by section, `AnimalPack` (461) last.

Phases 1, 2 and 5 are code and fit one round. Phase 3 is the vision calls.
Phase 4 is the owner's review time.

## Open decisions

- [ ] **Tag language.** Recommendation: English — the vendors' names and every
      tag already in the store are English.
- [ ] **Strip false positives.** The detector will flag some tilesets; review
      catches them. Acceptable?
- [ ] **Semantic depth.** Only *what it is* and *perspective*, or also style and
      palette?

## Out of scope here

The 90 curated items are already tagged. Bringing their tags onto the same
vocabulary is worth doing once Phase 4 exists, as its own small change.
