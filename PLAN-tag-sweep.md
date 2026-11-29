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

## Rule: ambiguity is recorded, never guessed

Decided by the owner: **when a tag is ambiguous, the sweep records the question
and the owner decides.** Nothing ambiguous is resolved by guessing, at any
phase.

What counts as ambiguous:

- **Normalisation**: a token that could map more than one way. `collor` is
  probably *color*; `pochi` and `mochi` are character names, not words; a
  plural might be a proper noun.
- **Strips**: `width = k·height` but no animation verb in the name, or a frame
  taller than 64 — could be animation, could be a tileset or a row of props.
- **Semantics**: the contact sheet does not settle it — top-down or side-view,
  enemy or neutral animal, prop or tile.
- **Vocabulary**: a term with no entry in `vocabulary.json` that is close to
  one that has (`death` next to `die`).

How it is recorded:

- In the folder's entry in `tags.json`, as `questions`: what is uncertain, the
  candidates, and the evidence (the token, the dimensions, the folder).
- The tag in question is **left off** until decided — never written
  provisionally, because a provisional tag gets copied out and used.
- A folder with an open question **does not count as covered** in the coverage
  report, so a resumed sweep comes back to it.
- `vdr` prints every open question across all packs in one place, grouped by
  kind, so the owner answers them in a batch rather than one per run.

**A decision is written back where it applies everywhere** — into the
normalisation table or `vocabulary.json`, not only into the one folder that
raised it. `collor → color` answered once is answered for every pack, present
and future. The same question is never asked twice.

```json
"AnimalPack/Bear/Grizzly": {
  "tags": ["animal", "bear", "grizzly", "character"],
  "questions": [
    {"kind": "semantic", "ask": "top-down or side-view?",
     "candidates": ["top-down", "side-view"], "evidence": "contact sheet, frame 1"}
  ]
}
```

## Progress

- **Phases 1, 2, 4 (tooling) and 5: done.** Every word in the 1410 paths has a
  decision or is an open question; 7 vocabulary questions are open.
- **Deviation from the sketch above, and why:** `tags.json` stores only the
  *decided* layer. Path and measured tags are recomputed from the inventory and
  the vocabulary on every read, so they cannot go stale and a vocabulary answer
  reaches every pack at once without rewriting a file.
- **Correction to part 1 -- cutting by dimensions does not work.** Part 1
  relaxed the strip rule and claimed it was safe; the contact sheets showed it
  was not (Bat_Attack, 256x128, is a 4x2 grid of 64, not two frames of 128).
  Restoring `height <= 64` was not enough either: cross-checked against the
  picture, **29 of 51** plain-looking square-frame strips in sprites-free were
  cut wrong -- wolves of 48, old boars of 96, Dino Tri of 384x128. The measured
  layer now says only *whether* a sheet moves; a cut comes only from a `layout`
  checked against the picture.
- **The slicer** (review aid, not stored): proposes a cut as the smallest cell
  whose every cut line crosses only transparency, every row of cells holding
  something, and no empty frame before a full one in a row. It matched every
  body animation checked by eye, and was wrong on overlays -- effects start
  after a wind-up, a beard is invisible from behind -- so an `_FX` sheet takes
  its body's cell instead of its own guess.
- **Kinds added:** `background` and `preview`. The data held parallax layers and
  vendor thumbnails that fit no kind; not ambiguous, just missing from the list.
- **Phase 3 done for all three packs: 214 of 221 folders fully tagged.**
  topdown-basic 2/3, sprites-free 53/58, megapack 159/160. Every uncovered
  folder is uncovered because of an open question, not missing work.
- **Four vocabulary questions settled by looking**, not guessed, and recorded
  under `decided` in vocabulary.json with the evidence: `collor` is *collar*
  (the BlackCollor and BlueCollar cats are the same cat, only the collar
  changes), `dasb` is *dash*, `liking` is *licking* (a tongue in frames 3-5),
  `lightning` is the tree's *lights*. Answering those resolved 21 open
  animation questions at once -- the never-ask-twice property doing its job.
- **Views added:** `isometric` (the Mochi and CatItems rooms). View is left off
  wherever the art does not show it -- trees, crates, front-facing chibi cats,
  chess sets.
- **Left for the owner -- five decisions:** `dead` vs `die`; `rabbit` vs
  `bunny`; what `mc` means and what kind the MC blocks are; and one question
  asked in seven places -- what kind a layer drawn over another sprite is
  (shadow sheets, paper-doll equipment, a horse's leash, Christmas lights).
- **Left as work:** cuts for megapack. 677 animated sheets, 25 with a checked
  cut; the slicer finds no clean gutter in 181 because ToffeeCraft draws to the
  cell edge, and the 205 (folder, cut) groups it does propose each need a look.
  Until then they read `sheet, cut not verified`, which is true. A frame-
  similarity cut (consecutive frames of one animation look alike) would cover
  the edge-to-edge sheets the gutter test cannot.
- Phase 3 (semantic) and the owner's answers are what remain.

## Phases

### Phase 1 — Mechanical tags (code; deterministic; re-runnable)

- [x] Tokens from folder segments and filename, CamelCase split, digits dropped.
- [x] Normalisation table, in the repo (`packs/vocabulary.json`):
  - plurals: `cats→cat`, `trees→tree`, `birds→bird`, …
  - vendor typos: `catt→cat` (from `attackcatt`), `collor→color`
  - stopwords and packaging noise: `bundle set pack paid free bonus sprites sprite pixel little individual example tx with of and`
- [x] Animation-state vocabulary recognised in names (`motion` in the vocabulary): `idle walk run attack hurt die jump fly dash` (extend from what the sweep finds).
- Done when: every sprite has its mechanical tags, and the vocabulary after
  normalisation is listed with counts for review.

### Phase 2 — Measured tags (code)

- [x] **Strip detection**: `width = k·height`, `height ≤ 64`, `k ≥ 2`, and an
      animation verb in the name → `strip` with frame count and frame size.
      Store it per file in `tags.json`. Fixes the 68 in `vdr packs`.
- [x] Size class from frame height: 16 / 32 / 48 / 64 / 128 / larger.
- [ ] Shape class: `tileset`, `sheet`, `single`.
- Done when: `vdr packs` reports GIF animation and strip animation separately,
  and the false positives (tilesets) are listed for review.

### Phase 3 — Semantic tags (needs eyes; the only expensive phase)

What paths do not say: **what the thing is** — character, enemy, NPC, animal,
tile, prop, UI, icon, effect, background — and **perspective**, top-down or
side-view.

- [x] One contact sheet per section: one representative frame per leaf folder,
      labelled with the folder path. A single vision call judges 20–40 folders.
      Roughly 10–15 calls for all three packs, not 1410.
- [x] Output is a *proposed* `tags.json` diff, never written straight in.
- [x] Done when: every leaf folder has a semantic tag proposed and reviewed.

### Phase 4 — Controlled vocabulary and review

- [x] `packs/vocabulary.json`: allowed tags with their synonyms, so `die`,
      `death` and `dead` cannot all appear.
- [x] Validation refuses a tag outside the vocabulary.
- [ ] Review is **answering the open questions**, not re-reading every tag:
      the unambiguous ones went in on evidence, the rest are waiting as
      questions. Each answer goes into the normalisation table or the
      vocabulary, so it holds for every pack.

### Phase 5 — Wire into vdr

- [x] `vdr ls "[tag,tag]"` inside packs, combinable with a glob:
      `vdr ls "megapack:AnimalPack/**" "[idle]"` or similar.
- [x] `vdr cp` by tag (`vdr ls … --copy-to`), and **by path inside a pack** —
      `vdr cp megapack:AnimalPack/Bear/Polar ./assets/`. Today `cp` takes only
      a whole section; `vdr ls` shows folders that cannot be copied alone.
- [x] Pack tags are listable -- as `vdr ls --tags` rather than in `vdr tags`,
      which stays the curated files' as `vdr list` is their listing, and says
      where the pack tags are. Done late: part 1 called phase 5 complete with
      this item still open.
- [x] Validation: every path in a `tags.json` exists in that pack's inventory;
      every tag is in the vocabulary.
- [x] Coverage report: leaf folders with no semantic tag yet, or with an open
      question. This is what a resumed sweep starts from.
- [x] `vdr questions` (or a flag on an existing command): every open question
      across all packs, grouped by kind, for answering in one sitting.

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

## Decisions

- [x] **Tag language: English.** Decided by the owner, 2026-11-29. Matches the
      vendors' names and every tag already in the store.
- [x] **Ambiguity: recorded, owner decides.** Decided by the owner, 2026-11-29.
      See "Rule: ambiguity is recorded, never guessed" above.
- [x] **Strip false positives** — settled by the ambiguity rule rather than
      decided separately: a strip without an animation verb, or with tall
      frames, is a question, not a tag. *(Inferred from the rule above; the
      owner can overrule.)*
- [ ] **Semantic depth.** Only *what it is* and *perspective*, or also style and
      palette? Still open.

## Out of scope here

The 90 curated items are already tagged. Bringing their tags onto the same
vocabulary is worth doing once Phase 4 exists, as its own small change.
