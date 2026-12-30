#!/usr/bin/env python3
"""Regenerate manifest.json and MANIFEST.md from what is on disk.

manifest.json is the source of truth for the fields a human writes (title,
description, tags, source, derivation, notes). Everything measurable -- size,
hash, dimensions, embedded icon sizes, dominant colors -- is recomputed from
the files on every run, so the manifest cannot drift from the tree.

Workflow: drop a file in, run this, fill in the "TODO" description it leaves.

Usage:
    python tools/gen_manifest.py [--check]

    --check  exit 1 if the manifest is out of date instead of rewriting it
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
from collections import Counter

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = "raw"
# A pack is a third-party bundle of hundreds or thousands of sprites that
# nobody curated one by one. Making an item of each would mean 1410 rows and
# 112 filename collisions -- `idle.png` appears nineteen times across one
# library -- so the scanner stops at the pack folder and reads the inventory
# the pack carries. Inside, a sprite is addressed by path and section.
PACKS_DIR = "packs"
PACKS_KEY = "packs"
# Large artifacts are declared, not stored: a source is a row with a URL and a
# hash and no file in the repo. `vdr fetch` materialises it into a cache that
# git never sees, which is why this block has to survive a rescan untouched.
SOURCES_KEY = "sources"
# A PBR material is a folder of maps that only mean something together, plus
# a record of how to read them. One row per material, like a pack, and its
# large variants are declared by hash and held in the cache, like a source.
# See tools/materials.py.
MATERIALS_DIR = "materials"
MATERIALS_KEY = "materials"
# The categories this store means to have. The scanner treats any top-level
# folder as one, which is how a second home for the same kind of thing appears
# without anyone deciding to create it -- an `images/` beside an `assets/images/`.
# Declaring them turns that from silent into noticed.
LAYOUT_KEY = "layout"
# Meta folders, not asset categories -- they must never reach the manifest.
SKIP_DIRS = {".git", "tools", "templates", "__pycache__", RAW_DIR, PACKS_DIR,
             MATERIALS_DIR}
SKIP_FILES = {"manifest.json", "MANIFEST.md", "README.md", "AGENTS.md", "CLAUDE.md"}
IMAGE_EXT = {".png", ".ico", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}

MANIFEST_JSON = os.path.join(ROOT, "manifest.json")
MANIFEST_MD = os.path.join(ROOT, "MANIFEST.md")

HUMAN_FIELDS = ("aliases", "title", "description", "tags", "source", "derivation",
                "notes", "license", "license_file")

# An alias addresses exactly one file: "use neko-blue" has to be unambiguous.
# Grouping is what tags are for. Every curated file always answers to its own
# filename; extra aliases are optional and hand-written in manifest.json.
ALIAS_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")


# --------------------------------------------------------------------------- #
# measuring
# --------------------------------------------------------------------------- #
def dominant_colors(im, limit=2, min_distance=90):
    """Top opaque colors as exact hex + coverage.

    Pixels are bucketed coarsely so antialiasing and brush texture collapse onto
    one entry, but the hex reported back is the exact modal color inside the
    bucket -- these values get pasted into XAML, so an approximation is worse
    than useless. A second color is only reported when it is genuinely a
    different color (the magenta eye on the white mark), not a neighboring shade.
    """
    im = im.convert("RGBA")
    if max(im.size) > 256:
        im = im.copy()
        im.thumbnail((256, 256))
    read = getattr(im, "get_flattened_data", None) or im.getdata
    px = [p[:3] for p in read() if p[3] > 200]
    if not px:
        return []

    buckets = {}
    for rgb in px:
        buckets.setdefault(tuple(c // 16 for c in rgb), Counter())[rgb] += 1

    out = []
    for _, members in sorted(buckets.items(), key=lambda kv: -sum(kv[1].values())):
        rgb, _ = members.most_common(1)[0]
        if any(sum((a - b) ** 2 for a, b in zip(rgb, prev)) < min_distance ** 2
               for prev in (c["rgb"] for c in out)):
            continue
        out.append({"hex": "#%02X%02X%02X" % rgb,
                    "rgb": list(rgb),
                    "coverage": round(100 * sum(members.values()) / len(px), 1)})
        if len(out) == limit:
            break
    return out


def sha256_file(abspath, chunk=1 << 20):
    """Hash a file a megabyte at a time -- a fetched source can be gigabytes."""
    h = hashlib.sha256()
    with open(abspath, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def measure(abspath, relpath):
    info = {
        "path": relpath,
        "bytes": os.path.getsize(abspath),
        "sha256": sha256_file(abspath),
    }
    ext = os.path.splitext(relpath)[1].lower()
    if ext == ".svg":
        # No raster to open, but the viewBox is the one thing worth reporting:
        # a vectors/ table whose Shape column is all em-dashes says nothing.
        info["format"] = "SVG"
        try:
            head = open(abspath, encoding="utf-8", errors="replace").read(2048)
            box = re.search(r'viewBox\s*=\s*"([^"]+)"', head)
            if box:
                nums = box.group(1).replace(",", " ").split()
                if len(nums) == 4:
                    info["dimensions"] = [float(nums[2]), float(nums[3])]
            elif re.search(r'\bwidth\s*=\s*"(\d+(?:\.\d+)?)', head):
                w = re.search(r'\bwidth\s*=\s*"(\d+(?:\.\d+)?)', head).group(1)
                h = re.search(r'\bheight\s*=\s*"(\d+(?:\.\d+)?)', head)
                if h:
                    info["dimensions"] = [float(w), float(h.group(1))]
        except OSError as exc:
            info["error"] = "%s: %s" % (type(exc).__name__, exc)
    if ext in (".ttf", ".otf"):
        # Which outline flavour a font carries decides whether a minimal
        # rasteriser can read it at all, so it belongs next to the size rather
        # than buried in prose. Read straight from the sfnt table directory --
        # no font library for four fields.
        try:
            with open(abspath, "rb") as fh:
                head = fh.read(12)
                tag, num = head[:4], int.from_bytes(head[4:6], "big")
                dirn = fh.read(16 * num)
            tags = {dirn[i * 16:i * 16 + 4].decode("latin-1").strip()
                    for i in range(num)}
            info["format"] = "OTF" if tag == b"OTTO" else "TTF"
            info["outlines"] = "CFF" if {"CFF", "CFF2"} & tags else "glyf"
            info["variable"] = "fvar" in tags
        except (OSError, ValueError, UnicodeDecodeError) as exc:
            info["error"] = "%s: %s" % (type(exc).__name__, exc)
    if ext in IMAGE_EXT:
        try:
            with Image.open(abspath) as im:
                info["format"] = im.format
                if im.format == "ICO":
                    info["icon_sizes"] = [w for w, h in sorted(im.ico.sizes())]
                else:
                    info["dimensions"] = list(im.size)
                    info["has_alpha"] = im.convert("RGBA").getextrema()[3][0] < 255
                info["colors"] = dominant_colors(im)
        except Exception as exc:  # noqa: BLE001 - a bad asset must not kill the run
            info["error"] = "%s: %s" % (type(exc).__name__, exc)
    return info


# --------------------------------------------------------------------------- #
# scanning
# --------------------------------------------------------------------------- #
def rel(path):
    return os.path.relpath(path, ROOT).replace("\\", "/")


def scan_categories():
    """Every top-level dir that is not raw/, tools/ or dotted is a category.

    A category is the top-level folder, and a subfolder inside it is grouping
    rather than a category of its own: `scripts/logic-gates/` holds a script and
    the README that explains it, and both belong to `scripts`. Items keep their
    full relative path, so only the grouping is flattened, never the address.
    Two files sharing a basename in different subfolders would both claim that
    filename as an alias, and validate_aliases refuses that loudly.
    """
    cats = {}
    for entry in sorted(os.listdir(ROOT)):
        full = os.path.join(ROOT, entry)
        if not os.path.isdir(full) or entry in SKIP_DIRS or entry.startswith("."):
            continue
        for dirpath, dirnames, filenames in os.walk(full):
            dirnames[:] = sorted(d for d in dirnames
                                 if d not in SKIP_DIRS and not d.startswith("."))
            files = [f for f in sorted(filenames)
                     if f not in SKIP_FILES and not f.startswith(".")]
            if files:
                cats.setdefault(entry, []).extend(
                    measure(os.path.join(dirpath, f), rel(os.path.join(dirpath, f)))
                    for f in files
                )
    return cats


INVENTORY = "inventory.json"


def scan_packs():
    """One entry per folder under packs/, measured from the inventory it carries.

    The inventory is the pack's own index -- per-sprite path, size, dimensions
    and two hashes -- written by whoever assembled the pack. Reading it instead
    of walking the files is what makes a 1031-sprite bundle cost one row and
    one stat call rather than 1031 of each.
    """
    out = []
    base = os.path.join(ROOT, PACKS_DIR)
    if not os.path.isdir(base):
        return out
    for entry in sorted(os.listdir(base)):
        folder = os.path.join(base, entry)
        if not os.path.isdir(folder) or entry.startswith("."):
            continue
        info = {"path": rel(folder), "inventory": None}
        inv_abs = os.path.join(folder, INVENTORY)
        if not os.path.exists(inv_abs):
            info["error"] = "no %s in this pack, so nothing measures it" % INVENTORY
            out.append(info)
            continue
        try:
            with open(inv_abs, encoding="utf-8") as fh:
                inv = json.load(fh)
        except (OSError, ValueError) as exc:
            info["error"] = "%s: %s" % (type(exc).__name__, exc)
            out.append(info)
            continue

        totals = inv.get("totals", {})
        info["inventory"] = rel(inv_abs)
        info["inventory_sha256"] = sha256_file(inv_abs)
        info["sprites"] = totals.get("sprites", len(inv.get("sprites", [])))
        info["by_format"] = totals.get("by_format", {})
        info["animated"] = totals.get("animated", 0)
        # Frame counts live per sprite in the inventory; the pack row carries
        # the two numbers worth seeing without opening it -- how much animation
        # is in here, and whether any of it is long.
        frames = [s.get("frames") or 1 for s in inv.get("sprites", [])]
        info["frames"] = sum(frames)
        info["max_frames"] = max(frames) if frames else 0
        info["bytes"] = totals.get("bytes", 0)
        info["folders"] = totals.get("folders", 0)
        paths = [s.get("path", "").replace("\\", "/") for s in inv.get("sprites", [])]
        root = common_dir(paths)
        info["section_root"] = root
        # Sections are the pack's own top level, the unit a project pulls --
        # but only after dropping the folder everything sits under, which is
        # packaging rather than structure: one bundle nests the lot under a
        # second copy of its own name, another under a bare `Sprites/`.
        cut = len(root) + 1 if root else 0
        sections, loose = {}, 0
        for p in paths:
            rest = p[cut:]
            if "/" in rest:
                head = rest.split("/")[0]
                sections[head] = sections.get(head, 0) + 1
            else:
                loose += 1
        info["sections"] = dict(sorted(sections.items()))
        info["loose"] = loose
        info.update(_pack_tag_summary(info))
        out.append(info)
    return out


def _pack_tag_summary(info):
    """Animation and tagging progress, from the tags engine rather than the inventory.

    The inventory counts only GIF and .aseprite frames, which made 579 animation
    strips in one pack invisible: it said 21 sprites move when 600 do. The count
    depends on packs/vocabulary.json -- a motion word is what turns a row of
    squares into an animation -- so it is recomputed on every scan.
    """
    import packtags                         # late: packtags imports this module
    if not os.path.exists(packtags.VOCAB_PATH) or not info.get("inventory"):
        return {}
    recs = packtags.records(info)
    covered, leaves, _ = packtags.coverage(info, recs)
    return {
        # Moving, by tag -- GIF frames, or a sheet named for a motion. Cut, only
        # where a `layout` was checked against the picture: a cut guessed from
        # dimensions was wrong for 29 of 51 plain-looking strips.
        "animated_total": sum(1 for r in recs if "animated" in r["tags"]),
        "cuts_checked": sum(1 for r in recs if r["layout"]),
        "sheet_doubts": sum(1 for r in recs if r["layout_doubt"]),
        "tagged_folders": covered,
        "leaf_folders": leaves,
    }


def common_dir(paths):
    """The directory every one of these paths sits under."""
    if not paths:
        return ""
    common = paths[0].split("/")[:-1]
    for p in paths[1:]:
        parts = p.split("/")[:-1]
        i = 0
        while i < len(common) and i < len(parts) and common[i] == parts[i]:
            i += 1
        common = common[:i]
        if not common:
            break
    return "/".join(common)


def scan_raw():
    out = []
    base = os.path.join(ROOT, RAW_DIR)
    if not os.path.isdir(base):
        return out
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
        for f in sorted(filenames):
            if not f.startswith("."):
                out.append(measure(os.path.join(dirpath, f),
                                   rel(os.path.join(dirpath, f))))
    return out


# --------------------------------------------------------------------------- #
# merging with what a human already wrote
# --------------------------------------------------------------------------- #
def load_previous():
    if not os.path.exists(MANIFEST_JSON):
        return {}, {}, {}, {}
    with open(MANIFEST_JSON, encoding="utf-8") as fh:
        prev = json.load(fh)
    by_path = {}
    for cat in prev.get("categories", {}).values():
        for item in cat.get("items", []):
            by_path[item["path"]] = item
    for item in prev.get("raw", {}).get("items", []):
        by_path[item["path"]] = item
    cat_desc = {k: v.get("description", "")
                for k, v in prev.get("categories", {}).items()}
    cat_desc[RAW_DIR] = prev.get("raw", {}).get("description", "")
    cat_desc[PACKS_DIR] = prev.get(PACKS_KEY, {}).get("description", "")
    # Sources and layout are the parts a rescan cannot recover: there is no
    # file on disk to measure, only the declaration. Carry them verbatim.
    for item in prev.get(PACKS_KEY, {}).get("items", []):
        by_path[item["path"]] = item
    cat_desc[MATERIALS_DIR] = prev.get(MATERIALS_KEY, {}).get("description", "")
    for item in prev.get(MATERIALS_KEY, {}).get("items", []):
        by_path[item["path"]] = item
    return by_path, cat_desc, prev.get(SOURCES_KEY, {}), prev.get(LAYOUT_KEY, {})


def merge(item, prev_by_path, aliased=True):
    """Keep the human fields, refresh everything measurable."""
    old = prev_by_path.get(item["path"], {})
    merged = {"path": item["path"]}
    for f in HUMAN_FIELDS:
        if f in old:
            merged[f] = old[f]

    if aliased is True:
        # The filename is always an alias, and always the first one. Raw files
        # get none: nothing addresses them by name, they exist for provenance.
        filename = os.path.basename(item["path"])
        extra = [a for a in merged.get("aliases", []) if a != filename]
        merged["aliases"] = [filename] + extra
    elif aliased is False:
        merged.pop("aliases", None)
    # aliased is None: keep whatever a human wrote. A pack is addressable but
    # its folder name is a vendor's, not a curated one -- `MegaPackPaid` is no
    # alias -- so the name is given by hand and there is nothing to fall back
    # on if it is dropped.

    merged.setdefault("title", os.path.splitext(os.path.basename(item["path"]))[0])
    merged.setdefault("description", "TODO")
    merged.setdefault("tags", [])
    for k, v in item.items():
        if k != "path":
            merged[k] = v
    return merged


def alias_index(doc):
    """alias -> path, for every curated file and every pack."""
    idx = {}
    for cat in doc["categories"].values():
        for item in cat["items"]:
            for a in item.get("aliases", []):
                idx.setdefault(a, []).append(item["path"])
    for item in pack_items_of(doc) + material_items_of(doc):
        for a in item.get("aliases", []):
            idx.setdefault(a, []).append(item["path"])
    return idx


def alias_or_name(item):
    """A pack's short alias, else its folder name."""
    aliases = item.get("aliases") or []
    return sorted(aliases, key=len)[0] if aliases else os.path.basename(item["path"])


def pack_items_of(doc):
    return list(doc.get(PACKS_KEY, {}).get("items", []))


def material_items_of(doc):
    return list(doc.get(MATERIALS_KEY, {}).get("items", []))


def source_items(doc):
    return list(doc.get(SOURCES_KEY, {}).get("items", []))


def source_index(doc):
    """alias -> the sources claiming it."""
    idx = {}
    for item in source_items(doc):
        for a in item.get("aliases", []):
            idx.setdefault(a, []).append(item)
    return idx


def source_name(item):
    """A source has no filename, so its shortest alias is its name."""
    aliases = item.get("aliases", [])
    return sorted(aliases, key=lambda a: (len(a), a))[0] if aliases else "(unnamed)"


def validate_aliases(doc):
    """An alias must be unique across the whole store, and well-formed."""
    errors = []
    files = alias_index(doc)
    srcs = source_index(doc)

    for alias, paths in sorted(files.items()):
        if len(paths) > 1:
            errors.append("alias %r is claimed by %d files: %s -- an alias must "
                          "address exactly one file, use tags to group"
                          % (alias, len(paths), ", ".join(sorted(paths))))
        if not ALIAS_RE.match(alias):
            errors.append("alias %r is not lowercase kebab-case (%s)"
                          % (alias, ", ".join(sorted(paths))))

    for alias, items in sorted(srcs.items()):
        if len(items) > 1:
            errors.append("alias %r is claimed by %d sources -- an alias must "
                          "address exactly one thing" % (alias, len(items)))
        if not ALIAS_RE.match(alias):
            errors.append("source alias %r is not lowercase kebab-case" % alias)
        if alias in files:
            errors.append("alias %r is claimed by both a source and %s -- one "
                          "name, one thing" % (alias, ", ".join(files[alias])))

    # A file always answers to its own filename. A source has no file, so an
    # alias is the only way to reach it at all.
    for item in source_items(doc):
        if not item.get("aliases"):
            errors.append("a source with url %r has no alias, so nothing can "
                          "address it" % item.get("fetch", {}).get("url", "?"))
        # A local source has no URL by definition: its bytes exist only where
        # they were added, or wherever someone carried them with --from. Any
        # other source without one is a recipe with no ingredients.
        f = item.get("fetch", {})
        if not f.get("url") and not f.get("local"):
            errors.append("source %r has no fetch.url and is not marked local"
                          % source_name(item))
        if f.get("local") and not f.get("sha256"):
            errors.append("local source %r has no sha256 -- with no URL to fetch "
                          "from, the hash is the only thing that identifies it"
                          % source_name(item))
    return errors


def sets_index(doc):
    """source -> the curated files that came from it, where more than one did.

    A set spans categories by nature: a logic gate is a PNG and an SVG and a
    row in a JSON, so no folder tree can group it without splitting it on some
    other axis. The manifest can, because every member already names the same
    source -- this just reads that back out.
    """
    by_src = {}
    for cat in doc["categories"].values():
        for item in cat["items"]:
            src = item.get("source")
            if src:
                by_src.setdefault(src, []).append(item["path"])
    return {s: sorted(v) for s, v in sorted(by_src.items()) if len(v) > 1}


def set_name(doc, source):
    """What to call a set: its generator's short alias, else the filename."""
    for cat in doc["categories"].values():
        for item in cat["items"]:
            if item["path"] == source:
                bare = [a for a in item.get("aliases", []) if "." not in a]
                if bare:
                    return sorted(bare, key=len)[0]
    return os.path.splitext(os.path.basename(source))[0]


def category_dirs():
    """Top-level folders the scanner would treat as categories, with file counts.

    Deliberately cheap -- no hashing, no PIL -- so checking the layout costs
    nothing next to a full rescan.
    """
    out = {}
    for entry in sorted(os.listdir(ROOT)):
        full = os.path.join(ROOT, entry)
        if not os.path.isdir(full) or entry in SKIP_DIRS or entry.startswith("."):
            continue
        n = 0
        for dirpath, dirnames, filenames in os.walk(full):
            dirnames[:] = [d for d in dirnames
                           if d not in SKIP_DIRS and not d.startswith(".")]
            n += len([f for f in filenames
                      if f not in SKIP_FILES and not f.startswith(".")])
        if n:
            out[entry] = n
    return out


def validate_layout(doc):
    """Top-level folders holding files that the layout does not declare.

    A warning, never an error. The scanner treats any such folder as a
    category, so this is the drift that happens without anyone choosing it;
    but a bulk import should not be stopped dead by it, and an undeclared
    folder is a question, not corruption. `vdr add` declares a category it
    creates itself, so what reaches here was made by hand.
    """
    declared = set(doc.get(LAYOUT_KEY, {}).get("categories", []))
    if not declared:
        return []                 # nothing declared yet -- nothing to judge against
    return ["%s/ holds %s and is not a declared category, so the scanner is "
            "treating it as one. Add it to layout.categories in manifest.json "
            "if it belongs, or move those files into a category that exists"
            % (name, plural(n, "file"))
            for name, n in sorted(category_dirs().items()) if name not in declared]


def validate_packs(doc):
    """A pack must be measurable and addressable.

    Its inventory is the only measurement there is -- nothing walks a thousand
    files to check -- so a pack without one is a folder the store cannot
    describe. And a pack's folder name is the vendor's, never an alias, so
    without a hand-given one there is no way to ask for it at all.
    """
    errors = []
    for item in pack_items_of(doc):
        if item.get("error"):
            errors.append("%s: %s" % (item["path"], item["error"]))
            continue
        if not item.get("aliases"):
            errors.append("%s has no alias -- a pack folder name is the "
                          "vendor's, so nothing can address it until you give "
                          "it one in manifest.json" % item["path"])
        if not item.get("license"):
            errors.append("%s records no license. A third-party pack without "
                          "its terms written down is one nobody can tell is "
                          "safe to ship -- put them in `license`, and the text "
                          "in `license_file` when there is one" % item["path"])
    return errors


def validate_unique_content(doc):
    """The same bytes must not be curated twice.

    This is the duplication the store exists to end, and it is the one kind a
    folder layout cannot prevent: nothing stops a copy landing beside the
    original under another name. sha256 is already recorded for every file, so
    the check is free. raw/ is exempt -- a raw original being byte-identical to
    the curated copy it feeds is the normal case, not a mistake.
    """
    seen = {}
    for cat in doc["categories"].values():
        for item in cat["items"]:
            seen.setdefault(item["sha256"], []).append(item["path"])
    return ["%s and %s are byte-identical (sha256 %s) -- curate one and let "
            "the other go, or they will drift apart under two names"
            % (paths[0], ", ".join(paths[1:]), digest[:12])
            for digest, paths in sorted(seen.items()) if len(paths) > 1]


def validate_refs(doc):
    """Every store path an item points at must still be here.

    `source` is provenance: naming a file nobody kept is worse than none at
    all, since for a generated asset it is the only route back to the files.
    `license_file` is an obligation: a licence that points at nothing cannot
    travel with the asset, which for the OFL is the whole requirement.

    Grouped by the missing file, because one script can be the source of
    seventy-three items and seventy-three copies of the same line help no one.
    """
    missing = {}
    for cat in doc["categories"].values():
        for item in cat["items"]:
            for field in ("source", "license_file"):
                ref = item.get(field)
                if ref and not os.path.exists(
                        os.path.join(ROOT, ref.replace("/", os.sep))):
                    missing.setdefault((field, ref), []).append(item["path"])
    errors = []
    for (field, ref), users in sorted(missing.items()):
        errors.append("%s is recorded as the %s of %s but is not in the "
                      "store: %s%s"
                      % (ref, field.replace("_", " "), plural(len(users), "item"),
                         ", ".join(sorted(users)[:3]),
                         ", ..." if len(users) > 3 else ""))
    return errors


def validate(doc):
    """Everything that must hold before either manifest is written."""
    import packtags                         # late: packtags imports this module
    import materials
    return (validate_aliases(doc) + validate_refs(doc)
            + validate_unique_content(doc) + validate_packs(doc)
            + packtags.validate(doc) + materials.validate(doc))


# --------------------------------------------------------------------------- #
# rendering MANIFEST.md
# --------------------------------------------------------------------------- #
def fmt_bytes(n):
    return "%.0f KB" % (n / 1024) if n < 1024 * 1024 else "%.1f MB" % (n / 1048576)


def plural(n, word, many=None):
    """A store with one icon in it should not read "1 curated files"."""
    return "%d %s" % (n, word if n == 1 else (many or word + "s"))


def fmt_shape(item):
    if "outlines" in item:
        return "%s %s%s" % (item.get("format", "?"), item["outlines"],
                            ", variable" if item.get("variable") else ", static")
    if "icon_sizes" in item:
        return "ICO " + "/".join(str(s) for s in item["icon_sizes"])
    if "dimensions" in item:
        w, h = item["dimensions"]
        return "%s %d×%d" % (item.get("format", "?"), w, h)
    return item.get("format", "—")


def fmt_colors(item):
    cols = item.get("colors") or []
    return " ".join("`%s`" % c["hex"] for c in cols) or "—"


def render_md(doc):
    total = sum(len(c["items"]) for c in doc["categories"].values())
    raw_items = doc["raw"]["items"]
    L = []
    L.append("# Manifest")
    L.append("")
    L.append("Inventory of this repository: **%s** across **%s**, plus **%s**%s."
             % (plural(total, "curated file"),
                plural(len(doc["categories"]), "category", "categories"),
                plural(len(raw_items), "raw original"),
                " and **%s**" % plural(len(source_items(doc)), "declared source")
                if source_items(doc) else ""))
    L.append("")
    L.append("Generated `%s` by [`tools/gen_manifest.py`](tools/gen_manifest.py). "
             "Do not edit the tables by hand -- edit [`manifest.json`](manifest.json) "
             "and re-run the script." % doc["generated"])
    L.append("")
    L.append("Curated names follow `<family>-<variant>[-<modifier>].<ext>`, lowercase "
             "kebab-case. See the [README](README.md#naming) for the rules.")
    L.append("")

    L.append("## Categories")
    L.append("")
    L.append("| Category | Count | Contents |")
    L.append("|---|---|---|")
    for name, cat in doc["categories"].items():
        L.append("| [`%s/`](%s) | %s | %s |"
                 % (name, name, plural(len(cat["items"]), "file"),
                    cat.get("description", "")))
    L.append("| [`%s/`](%s) | %s | originals, listed at the end |"
             % (RAW_DIR, RAW_DIR, plural(len(raw_items), "file")))
    L.append("")
    if source_items(doc):
        L.append("Plus **%s** — large artifacts that are declared rather than "
                 "stored, listed at the end. They are not in this repo: "
                 "`vdr fetch <alias>` downloads one into a local cache git never "
                 "sees." % plural(len(source_items(doc)), "source"))
        L.append("")

    sets = sets_index(doc)
    if sets:
        L.append("## Sets")
        L.append("")
        L.append("Files that came from one source and belong together. A set spans categories "
                 "by nature -- a logic gate is a PNG and an SVG and a row in a JSON -- so the "
                 "folders cannot show it and this table does. `vdr sets` prints the same thing, "
                 "and `vdr info` on any member names its set.")
        L.append("")
        L.append("| Set | From | Members | Spread across |")
        L.append("|---|---|---|---|")
        for src, members in sets.items():
            spread = {}
            for p in members:
                spread[p.split("/")[0]] = spread.get(p.split("/")[0], 0) + 1
            where = " · ".join("`%s/` %d" % (k, v) for k, v in sorted(spread.items()))
            L.append("| `%s` | [`%s`](%s) | %d | %s |"
                     % (set_name(doc, src), os.path.basename(src), src, len(members), where))
        L.append("")

    packs = pack_items_of(doc)
    if packs:
        L.append("## Packs")
        L.append("")
        L.append("Third-party bundles, held whole. Nobody curated these file by file -- one "
                 "library alone repeats `idle.png` nineteen times -- so a pack is one row here "
                 "and its own `inventory.json` carries the per-sprite detail. Inside, a sprite "
                 "is addressed by section and path, not by a global alias.")
        L.append("")
        L.append("| Pack | Sprites | Animated | Tagged | Formats | Sections | Size | Licence |")
        L.append("|---|---|---|---|---|---|---|---|")
        for p_ in packs:
            fmt = " · ".join("%s %d" % (k, v)
                             for k, v in sorted((p_.get("by_format") or {}).items()))
            secs = len(p_.get("sections") or [])
            lic = p_.get("license") or "**not recorded**"
            if p_.get("license_file"):
                lic += " ([text](%s))" % p_["license_file"]
            moving = p_.get("animated_total") or 0
            cell = "—" if not moving else "%d (%d with a checked cut%s)" % (
                moving, p_.get("cuts_checked") or 0,
                ", %d undecided" % p_["sheet_doubts"] if p_.get("sheet_doubts") else "")
            tagged = ("%d of %d folders" % (p_["tagged_folders"], p_["leaf_folders"])
                      if p_.get("leaf_folders") else "—")
            L.append("| [`%s`](%s) | %s | %s | %s | %s | %s | %s | %s |"
                     % (alias_or_name(p_), p_["path"], p_.get("sprites", "?"), cell, tagged,
                        fmt or "—", secs or "—", fmt_bytes(p_.get("bytes", 0)), lic))
        L.append("")
        for p_ in packs:
            if p_.get("description"):
                L.append("- **%s** -- %s" % (alias_or_name(p_), p_["description"]))
        L.append("")

    mats = material_items_of(doc)
    if mats:
        L.append("## Materials")
        L.append("")
        L.append("PBR materials, one row each. A material is a folder of maps plus its own "
                 "`material.json`, which says what each map is, its colour space, and which way "
                 "the normal map's green channel points -- the facts that break a material "
                 "silently when guessed. Only the variant in the *repo* column is committed; "
                 "the rest are declared by sha256 and held in the local cache: `vdr fetch "
                 "<alias>` fills it, `vdr cp <alias> <dir> --res 4k` copies one out.")
        L.append("")
        L.append("| | Material | Maps | In the repo | Local only | Normal | Licence |")
        L.append("|---|---|---|---|---|---|---|")
        for m in mats:
            repo = [v for v in m.get("variants", []) if v["tier"] == "repo"]
            local = [v for v in m.get("variants", []) if v["tier"] == "local"]
            fmt_v = lambda vs: " · ".join("%s %s" % (v["resolution"], v["format"].upper())
                                          for v in vs) or "—"
            lic = m.get("license") or "**not recorded**"
            if m.get("license_file"):
                lic += " ([text](%s))" % m["license_file"]
            thumb = ('<img src="%s" width="48">' % m["thumbnail"]
                     if m.get("thumbnail") else "")
            L.append("| %s | [`%s`](%s) | %s | %s, %s | %s, %s | %s | %s |"
                     % (thumb, alias_or_name(m), m["path"], " ".join(m.get("maps", [])),
                        fmt_v(repo), fmt_bytes(m.get("repo_bytes", 0)),
                        fmt_v(local), fmt_bytes(m.get("local_bytes", 0)),
                        m.get("normal", "—"), lic))
        L.append("")
        for m in mats:
            line = m.get("description") or ""
            if m.get("notes"):
                line += (" " if line else "") + "_%s_" % m["notes"]
            if line:
                L.append("- **%s** -- %s" % (alias_or_name(m), line))
        L.append("")

    idx = alias_index(doc)
    L.append("## Aliases")
    L.append("")
    L.append("What to call a file when asking for it. Each one addresses exactly "
             "one file — to reach a *group*, use tags instead. Every file answers "
             "to its own filename; the short names below are the convenient ones.")
    L.append("")
    L.append("| Alias | File |")
    L.append("|---|---|")
    for alias in sorted(idx):
        for path in idx[alias]:
            L.append("| `%s` | [`%s`](%s) |" % (alias, path, path))
    L.append("")

    for name, cat in doc["categories"].items():
        L.append("## [`%s/`](%s)" % (name, name))
        L.append("")
        if cat.get("description"):
            L.append(cat["description"])
            L.append("")
        previewable = any(i["path"].lower().endswith(".png") for i in cat["items"])
        head = "| File | Also known as | Description | Shape | Color | Size | Source |"
        sep = "|---|---|---|---|---|---|---|"
        if previewable:
            head = "| |" + head[1:]
            sep = "|---" + sep
        L.append(head)
        L.append(sep)
        for i in cat["items"]:
            fn = os.path.basename(i["path"])
            if i.get("source"):
                src = "[`%s`](%s)" % (os.path.basename(i["source"]), i["source"])
                if i.get("derivation") == "converted":
                    src += " ⚙"
            else:
                src = "—"
            extra = [a for a in i.get("aliases", []) if a != fn]
            row = ("| [`%s`](%s) | %s | %s | %s | %s | %s | %s |"
                   % (fn, i["path"], " ".join("`%s`" % a for a in extra) or "—",
                      i.get("description", ""), fmt_shape(i),
                      fmt_colors(i), fmt_bytes(i["bytes"]), src))
            if previewable:
                thumb = ('<img src="%s" width="26">' % i["path"]
                         if i["path"].lower().endswith(".png") else "")
                row = "| %s%s" % (thumb, row)
            L.append(row)
        L.append("")
        if any(i.get("derivation") == "converted" for i in cat["items"]):
            L.append("⚙ = produced by conversion from the raw source, "
                     "not an original file.")
            L.append("")
        licensed = [i for i in cat["items"] if i.get("license")]
        if licensed:
            for i in licensed:
                lic = i["license"]
                if i.get("license_file"):
                    lic += (", and the licence text travels with it in "
                            "[`%s`](%s) -- `vdr cp` copies it alongside"
                            % (i["license_file"], i["license_file"]))
                L.append("- **%s** -- %s." % (os.path.basename(i["path"]), lic))
            L.append("")
        notes = [i for i in cat["items"] if i.get("notes")]
        if notes:
            for i in notes:
                L.append("- **%s** -- %s" % (os.path.basename(i["path"]), i["notes"]))
            L.append("")

    L.append("---")
    L.append("")
    L.append("## [`%s/`](%s) -- originals" % (RAW_DIR, RAW_DIR))
    L.append("")
    if doc["raw"].get("description"):
        L.append(doc["raw"]["description"])
        L.append("")
    L.append("| File | Shape | Size | sha256 | Feeds |")
    L.append("|---|---|---|---|---|")
    consumers = {}
    for cat in doc["categories"].values():
        for i in cat["items"]:
            if i.get("source"):
                consumers.setdefault(i["source"], []).append(i["path"])
    for i in raw_items:
        used = consumers.get(i["path"], [])
        feeds = ", ".join("[`%s`](%s)" % (os.path.basename(p), p) for p in used) or "_unused_"
        L.append("| [`%s`](%s) | %s | %s | `%s` | %s |"
                 % (os.path.basename(i["path"]), i["path"], fmt_shape(i),
                    fmt_bytes(i["bytes"]), i["sha256"][:12], feeds))
    L.append("")

    srcs = source_items(doc)
    if srcs:
        L.append("---")
        L.append("")
        L.append("## Sources -- declared, not stored")
        L.append("")
        if doc[SOURCES_KEY].get("description"):
            L.append(doc[SOURCES_KEY]["description"])
            L.append("")
        L.append("None of these files are in the repo. Each row is the recipe for "
                 "getting one: `vdr fetch <alias>` downloads it, checks it against "
                 "the sha256 below, and keeps it in a cache git ignores. That is "
                 "what keeps a 200 MB portable binary out of everyone's clone "
                 "forever. A *local only* source has no URL: its bytes exist on the "
                 "machines it was added on, and reach another one only when someone "
                 "carries them there -- `vdr fetch <alias> --from <file>` checks the "
                 "copy against the hash.")
        L.append("")
        L.append("| Alias | Also known as | What it is | Version | Size | License | From |")
        L.append("|---|---|---|---|---|---|---|")
        for i in srcs:
            name = source_name(i)
            extra = [a for a in i.get("aliases", []) if a != name]
            f = i.get("fetch", {})
            size = fmt_bytes(f["bytes"]) if f.get("bytes") else "—"
            if f.get("local"):
                where = "local only"
            else:
                host = f.get("url", "").split("/")[2] if "//" in f.get("url", "") else "?"
                where = "[%s](%s)" % (host, f.get("url", ""))
            L.append("| `%s` | %s | %s | %s | %s | %s | %s |"
                     % (name, " ".join("`%s`" % a for a in extra) or "—",
                        i.get("description", ""), f.get("version") or "—", size,
                        f.get("license") or "—", where))
        L.append("")
        L.append("| Alias | sha256 | Archive layout |")
        L.append("|---|---|---|")
        for i in srcs:
            f = i.get("fetch", {})
            sha = "`%s`" % f["sha256"][:12] if f.get("sha256") else "_not recorded_"
            L.append("| `%s` | %s | %s |"
                     % (source_name(i), sha, "`%s`" % f["extract"]
                        if f.get("extract") else "—"))
        L.append("")
        notes = [i for i in srcs if i.get("notes")]
        for i in notes:
            L.append("- **%s** -- %s" % (source_name(i), i["notes"]))
        if notes:
            L.append("")
    return "\n".join(L)


# --------------------------------------------------------------------------- #
def build():
    prev_by_path, prev_cat_desc, prev_sources, prev_layout = load_previous()

    categories = {}
    scanned = scan_categories()
    for name in sorted(scanned):
        categories[name] = {
            "description": prev_cat_desc.get(name, ""),
            "items": [merge(i, prev_by_path) for i in scanned[name]],
        }
    raw_items = [merge(i, prev_by_path, aliased=False) for i in scan_raw()]
    # A pack answers to an alias like any addressable thing, but its alias
    # is hand-given: there is no single filename to fall back on.
    pack_items = [merge(i, prev_by_path, aliased=None) for i in scan_packs()]
    # A material's alias is hand-given too: its folder name is one, but a
    # human decides that when importing, and merge() must not invent another.
    import materials as _materials          # late: materials imports this module
    material_items = [merge(i, prev_by_path, aliased=None) for i in _materials.scan()]

    doc = {
        "schema_version": 1,
        "generated": dt.date.today().isoformat(),
        "categories": categories,
        "raw": {
            "description": prev_cat_desc.get(RAW_DIR, ""),
            "items": raw_items,
        },
        SOURCES_KEY: {
            "description": prev_sources.get("description", ""),
            "items": prev_sources.get("items", []),
        },
        LAYOUT_KEY: {
            "categories": sorted(prev_layout.get("categories", [])),
        },
        PACKS_KEY: {
            "description": prev_cat_desc.get(PACKS_DIR, ""),
            "items": pack_items,
        },
    }
    if material_items or prev_cat_desc.get(MATERIALS_DIR):
        doc[MATERIALS_KEY] = {
            "description": prev_cat_desc.get(MATERIALS_DIR, ""),
            "items": material_items,
        }

    seen = ({i["path"] for c in categories.values() for i in c["items"]}
            | {i["path"] for i in raw_items}
            | {i["path"] for i in pack_items}
            | {i["path"] for i in material_items})
    gone = sorted(set(prev_by_path) - seen)
    return doc, gone


def _strip_date(text):
    return "\n".join(l for l in text.splitlines()
                     if '"generated"' not in l and "Generated `" not in l)


def regenerate():
    """Rescan and rewrite both manifests. Returns (doc, gone, errors).

    Nothing is written when there are errors, so neither a broken alias table
    nor a provenance pointing at nothing can land on disk. vdr calls this after
    every mutation.
    """
    doc, gone = build()
    errors = validate(doc)
    if errors:
        return doc, gone, errors
    with open(MANIFEST_JSON, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")
    with open(MANIFEST_MD, "w", encoding="utf-8") as fh:
        fh.write(render_md(doc) + "\n")
    return doc, gone, []


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="verify instead of rewriting")
    args = ap.parse_args()

    doc, gone = build()

    errors = validate(doc)
    if errors:
        for e in errors:
            print("error: " + e, file=sys.stderr)
        print("nothing written -- fix manifest.json first", file=sys.stderr)
        return 1

    js = json.dumps(doc, indent=2, ensure_ascii=False) + "\n"
    md = render_md(doc) + "\n"

    if args.check:
        stale = []
        for path, new in ((MANIFEST_JSON, js), (MANIFEST_MD, md)):
            old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
            # the date stamp alone must not fail the check
            if old is None or _strip_date(old) != _strip_date(new):
                stale.append(os.path.basename(path))
        if stale:
            print("out of date: " + ", ".join(stale), file=sys.stderr)
            return 1
        print("manifest up to date")
        return 0

    with open(MANIFEST_JSON, "w", encoding="utf-8") as fh:
        fh.write(js)
    with open(MANIFEST_MD, "w", encoding="utf-8") as fh:
        fh.write(md)

    curated = sum(len(c["items"]) for c in doc["categories"].values())
    print("wrote manifest.json + MANIFEST.md (%d curated, %d raw, %d aliases)"
          % (curated, len(doc["raw"]["items"]), len(alias_index(doc))))
    for c in doc["categories"].values():
        for i in c["items"]:
            if i.get("description") == "TODO":
                print("  needs a description: " + i["path"])
    for p in gone:
        print("  removed since last run: " + p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
