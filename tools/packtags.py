"""Tags for the sprites inside packs.

A sprite's tags come in three layers, and only one of them is stored:

    path      the words in its folders and filename, through packs/vocabulary.json
    measured  what its dimensions and frame count say: animated, strip, size class
    decided   what a person (or a reviewed vision pass) added or removed, kept in
              packs/<alias>/tags.json

The first two are recomputed every time from the pack's inventory, so they can
never go stale: change a vocabulary decision and every pack follows. Only the
third is stored, because nothing could recompute it.

Ambiguity is never resolved by guessing. A word with no decision, a word whose
decision is pending, and a horizontal strip with no motion word in its name are
all open questions -- `vdr questions` lists them, and a folder with one open
does not count as covered.
"""
import json
import os
import re

import gen_manifest as gen

VOCAB_PATH = os.path.join(gen.ROOT, gen.PACKS_DIR, "vocabulary.json")
TAGS_FILE = "tags.json"
SIZES = ((16, "size-16"), (32, "size-32"), (48, "size-48"), (64, "size-64"), (128, "size-128"))

_vocab = None


def vocab():
    global _vocab
    if _vocab is None:
        with open(VOCAB_PATH, encoding="utf-8") as fh:
            _vocab = json.load(fh)
    return _vocab


def tokenize(text):
    """`BearAttack`, `bear_attack`, `Bear Attack` -> bear, attack."""
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    text = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", text)
    return [t for t in re.split(r"[^A-Za-z]+", text.lower()) if t]


def held_tokens():
    """Words whose meaning is the open question -- in `questions`, not in `tokens`."""
    v = vocab()
    return {q["token"] for q in v.get("questions", [])} - set(v["tokens"])


def allowed():
    """Every tag a tags.json may add: canonical, measured, semantic."""
    v = vocab()
    out = {c for lst in v["tokens"].values() for c in lst}
    out |= set(v.get("measured", []))
    for lst in v.get("semantic", {}).values():
        out |= set(lst)
    return out


def size_class(px):
    for limit, tag in SIZES:
        if px <= limit:
            return tag
    return "size-large"


def mechanical(rel):
    """(tags, unknown words, held words) from a sprite's path below its section root."""
    v, held = vocab(), held_tokens()
    tags, unknown, waiting = set(), set(), set()
    for t in tokenize(rel.rsplit(".", 1)[0]):
        if t in v["tokens"]:
            tags.update(v["tokens"][t])
        elif t in held:
            waiting.add(t)
        else:
            unknown.add(t)
    return tags, unknown, waiting


SINGLE_FRAME_MAX = 64


def measured(sprite, path_tags):
    """(tags, layout, doubtful) from dimensions and frame count.

    This says *whether* a sheet moves, never *how to cut it*. Cutting by
    dimensions was tried and was wrong more often than right: of 51 sheets in
    sprites-free that looked like plain strips of square frames, 29 were not --
    Canine_Black_Idle.png is 192x32, which reads as six frames of 32 and is
    four wolves of 48, every one of them sliced in half by the square cut.
    Dino Tri's frames are 384x128; the old boar's 96x64; Bat_Attack is a 4x2
    grid of 64. A wrong cut handed to an engine is worse than none, so the cut
    comes only from a `layout` someone checked against the picture.

    - A GIF or .aseprite with frames moves, and its frames are its cut.
    - A sheet named for a motion, bigger than one small frame, moves.
    - A row of equal squares *not* named for a motion could as easily be props
      or icons side by side: that is a question, not a tag.
    """
    w, h = sprite.get("width") or 0, sprite.get("height") or 0
    frames = sprite.get("frames") or 1
    moving = bool(path_tags & set(vocab()["motion"]))
    if frames > 1:
        return {"animated", size_class(max(w, h))}, None, False
    if moving and (w != h or w > SINGLE_FRAME_MAX):
        return {"animated", "spritesheet", size_class(min(w, h))}, None, False
    if not moving and h and w > h and w % h == 0:
        return {size_class(h)}, None, True
    return {size_class(max(w, h))}, None, False


def parse_layout(answer, w, h):
    """`layout` -> (cell width, cell height), or None if it does not fit.

    `strip`      one row of square frames, as wide as the sheet is high
    `strip:W`    one row of frames W wide -- dino_tri_idle is six of 384x128
    `grid:N`     square cells N pixels a side, row by row
    `grid:WxH`   cells W by H
    """
    if not isinstance(answer, str):
        return None
    kind, _, size = answer.partition(":")
    try:
        if kind == "strip" and not size:
            cw, ch = h, h
        elif kind == "strip":
            cw, ch = int(size), h
        elif kind == "grid" and "x" in size:
            cw, ch = (int(n) for n in size.split("x", 1))
        elif kind == "grid":
            cw = ch = int(size)
        else:
            return None
    except ValueError:
        return None
    if cw <= 0 or ch <= 0 or w % cw or h % ch:
        return None
    return cw, ch


def apply_layout(sprite, answer):
    """(tags, layout) from a `layout` answer, or None if it does not fit this sheet.

    `single` means not an animation: one image, or separate pieces side by side.
    """
    w, h = sprite.get("width") or 0, sprite.get("height") or 0
    if answer == "single":
        return set(), None
    cell = parse_layout(answer, w, h)
    if cell is None:
        return None
    cw, ch = cell
    cols, rows = w // cw, h // ch
    kind = "strip" if rows == 1 else "grid"
    tags = {"animated", "strip" if rows == 1 else "spritesheet", size_class(max(cw, ch))}
    lay = {"kind": kind, "frames": cols * rows, "frame": [cw, ch]}
    if rows > 1:
        lay["grid"] = [cols, rows]
    return tags, lay


LAYOUT_RE = re.compile(r"^(single|strip|strip:[1-9]\d*|grid:[1-9]\d*|grid:[1-9]\d*x[1-9]\d*)$")


def valid_layout(answer):
    """Syntax only. Whether it divides a particular sheet is checked when applied."""
    return isinstance(answer, str) and bool(LAYOUT_RE.match(answer))


def parent(rel):
    return rel.rsplit("/", 1)[0] if "/" in rel else ""


def chain(rel):
    """'A/B/x.png' -> ['', 'A', 'A/B']: every folder a decision could sit on."""
    parts = rel.split("/")[:-1]
    return [""] + ["/".join(parts[:i]) for i in range(1, len(parts) + 1)]


def tags_path(pack):
    return os.path.join(gen.ROOT, pack["path"].replace("/", os.sep), TAGS_FILE)


def load_tags(pack):
    p = tags_path(pack)
    if not os.path.exists(p):
        return {"schema": "pack-tags/1", "folders": {}, "files": {}}
    with open(p, encoding="utf-8") as fh:
        data = json.load(fh)
    data.setdefault("folders", {})
    data.setdefault("files", {})
    return data


def save_tags(pack, data):
    data["folders"] = dict(sorted(data.get("folders", {}).items()))
    data["files"] = dict(sorted(data.get("files", {}).items()))
    with open(tags_path(pack), "w", encoding="utf-8") as fh:
        fh.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def inventory(pack):
    with open(os.path.join(gen.ROOT, pack["inventory"].replace("/", os.sep)),
              encoding="utf-8") as fh:
        return json.load(fh)


def records(pack):
    """Every sprite in a pack, with its tags by layer and whatever is still open."""
    decided = load_tags(pack)
    root = pack.get("section_root") or ""
    cut = len(root) + 1 if root else 0
    out = []
    for s in inventory(pack).get("sprites", []):
        full = s.get("path", "").replace("\\", "/")
        rel = full[cut:] if cut and full.startswith(root + "/") else full
        path_tags, unknown, waiting = mechanical(rel)
        meas, layout, doubt = measured(s, path_tags)

        add, remove, answer, asked = set(), set(), None, []
        entries = [decided["folders"].get(f) for f in chain(rel)] + [decided["files"].get(rel)]
        for e in entries:
            if not e:
                continue
            add |= set(e.get("add", []))
            remove |= set(e.get("remove", []))
            answer = e.get("layout", answer)       # the nearest folder's answer wins
            asked += e.get("questions", [])
        # A decided layout beats a measured one: it was looked at.
        if answer and (s.get("frames") or 1) == 1:
            applied = apply_layout(s, answer)
            if applied is not None:
                extra, layout = applied
                meas = meas - {"animated", "strip", "spritesheet"}
                if layout is not None:
                    meas = {t for t in meas if not t.startswith("size-")}
                meas |= extra
                doubt = False

        out.append({
            "rel": rel, "full": full, "sprite": s,
            "tags": (path_tags | meas | add) - remove,
            "layers": {"path": path_tags, "measured": meas, "decided": add - remove},
            "layout": layout, "layout_doubt": doubt,
            "unknown": unknown, "held": waiting, "asked": asked,
        })
    return out


def is_open(r):
    return bool(r["layout_doubt"] or r["unknown"] or r["held"] or r["asked"])


def coverage(pack, recs=None):
    """(covered leaf folders, all leaf folders, the uncovered ones with why)."""
    recs = recs if recs is not None else records(pack)
    kinds = set(vocab()["semantic"]["kind"])
    leaves = {}
    for r in recs:
        # Every sprite needs a kind, not just one: with decisions made per file,
        # a folder of twelve where one is tagged is not a tagged folder.
        d = leaves.setdefault(parent(r["rel"]), {"kind": True, "why": set()})
        if not r["tags"] & kinds:
            d["kind"] = False
        if r["layout_doubt"]:
            d["why"].add("layout")
        if r["unknown"]:
            d["why"].add("unknown word")
        if r["held"]:
            d["why"].add("word pending")
        if r["asked"]:
            d["why"].add("question")
    gaps = {}
    for leaf, d in leaves.items():
        why = set(d["why"])
        if not d["kind"]:
            why.add("no kind")
        if why:
            gaps[leaf] = sorted(why)
    return len(leaves) - len(gaps), len(leaves), dict(sorted(gaps.items()))


def questions(doc):
    """Every open question across the vocabulary and all packs, grouped by kind."""
    v = vocab()
    out = {"vocabulary": [], "unknown": [], "layout": [], "decided": []}
    for q in v.get("questions", []):
        out["vocabulary"].append(q)

    unknown = {}
    for pack in gen.pack_items_of(doc):
        name = gen.alias_or_name(pack)
        recs = records(pack)
        doubts = {}
        for r in recs:
            for t in r["unknown"]:
                unknown.setdefault(t, []).append("%s:%s" % (name, r["rel"]))
            if r["layout_doubt"]:
                doubts.setdefault(parent(r["rel"]), []).append(r)
        for folder, rs in sorted(doubts.items()):
            out["layout"].append({
                "pack": name, "folder": folder or "(top)", "count": len(rs),
                "ask": "%s in `%s:%s`: is it an animation, and if so how is it cut?"
                       % (gen.plural(len(rs), "sheet"), name, folder or ""),
                "candidates": ["strip", "grid:N (cells N px a side)", "single"],
                "evidence": "; ".join(_layout_evidence(r) for r in rs[:3]),
                "answer_with": '"layout": "strip" | "grid:64" | "single" on the folder',
            })
        decided = load_tags(pack)
        for scope in ("folders", "files"):
            for key, e in decided[scope].items():
                for q in e.get("questions", []):
                    out["decided"].append(dict(q, pack=name, at=key or "(top)"))

    for t, where in sorted(unknown.items()):
        out["unknown"].append({
            "token": t, "count": len(where),
            "ask": "`%s` has no decision in vocabulary.json." % t,
            "evidence": ", ".join(where[:3]),
        })
    return out


def _layout_evidence(r):
    """What the dimensions allow, so the person answering need not work it out."""
    s = r["sprite"]
    w, h = s.get("width") or 0, s.get("height") or 0
    name = r["rel"].rsplit("/", 1)[-1]
    reads = []
    if h and w % h == 0 and w > h:
        reads.append("a strip of %d frames %dx%d" % (w // h, h, h))
    for n in (16, 32, 48, 64, 128):
        if n < max(w, h) and w % n == 0 and h % n == 0 and (w // n) * (h // n) > 1:
            if not (h == n and w > h):            # that one is the strip above
                reads.append("a %dx%d grid of %d" % (w // n, h // n, n))
    motion = "named for a motion" if r["layers"]["path"] & set(vocab()["motion"])         else "no motion word in the name"
    return "%s %dx%d (%s): could be %s" % (name, w, h, motion,
                                          " or ".join(reads[:3]) or "a single image")


def validate(doc):
    """tags.json may only point at things the pack has, with tags the vocabulary knows."""
    errors = []
    ok = allowed()
    for pack in gen.pack_items_of(doc):
        p = tags_path(pack)
        if not os.path.exists(p):
            continue
        name = gen.alias_or_name(pack)
        try:
            decided = load_tags(pack)
        except (OSError, ValueError) as exc:
            errors.append("%s: cannot read tags.json: %s" % (name, exc))
            continue
        root = pack.get("section_root") or ""
        cut = len(root) + 1 if root else 0
        files, folders = set(), {""}
        for s in inventory(pack).get("sprites", []):
            full = s.get("path", "").replace("\\", "/")
            rel = full[cut:] if cut and full.startswith(root + "/") else full
            files.add(rel)
            folders.update(chain(rel))
        for scope, known in (("folders", folders), ("files", files)):
            for key, e in decided[scope].items():
                if key not in known:
                    errors.append("%s tags.json names %s `%s`, which the pack does not have"
                                  % (name, scope[:-1], key))
                bad = sorted(set(e.get("add", [])) - ok)
                if bad:
                    errors.append("%s tags.json adds %s on `%s`, not in vocabulary.json"
                                  % (name, ", ".join(bad), key or "(top)"))
                if "layout" in e and not valid_layout(e["layout"]):
                    errors.append("%s tags.json: `layout` on `%s` is %r -- use strip, "
                                  "single, or grid:N" % (name, key or "(top)", e["layout"]))
    return errors
