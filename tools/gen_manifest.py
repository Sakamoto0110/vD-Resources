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
# Meta folders, not asset categories -- they must never reach the manifest.
SKIP_DIRS = {".git", "tools", "templates", "__pycache__", RAW_DIR}
SKIP_FILES = {"manifest.json", "MANIFEST.md", "README.md", "AGENTS.md", "CLAUDE.md"}
IMAGE_EXT = {".png", ".ico", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}

MANIFEST_JSON = os.path.join(ROOT, "manifest.json")
MANIFEST_MD = os.path.join(ROOT, "MANIFEST.md")

HUMAN_FIELDS = ("aliases", "title", "description", "tags", "source", "derivation", "notes")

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


def measure(abspath, relpath):
    data = open(abspath, "rb").read()
    info = {
        "path": relpath,
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }
    ext = os.path.splitext(relpath)[1].lower()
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
    """Every top-level dir that is not raw/, tools/ or dotted is a category."""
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
                key = rel(dirpath)
                cats.setdefault(key, []).extend(
                    measure(os.path.join(dirpath, f), rel(os.path.join(dirpath, f)))
                    for f in files
                )
    return cats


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
        return {}, {}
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
    return by_path, cat_desc


def merge(item, prev_by_path, aliased=True):
    """Keep the human fields, refresh everything measurable."""
    old = prev_by_path.get(item["path"], {})
    merged = {"path": item["path"]}
    for f in HUMAN_FIELDS:
        if f in old:
            merged[f] = old[f]

    if aliased:
        # The filename is always an alias, and always the first one. Raw files
        # get none: nothing addresses them by name, they exist for provenance.
        filename = os.path.basename(item["path"])
        extra = [a for a in merged.get("aliases", []) if a != filename]
        merged["aliases"] = [filename] + extra
    else:
        merged.pop("aliases", None)

    merged.setdefault("title", os.path.splitext(os.path.basename(item["path"]))[0])
    merged.setdefault("description", "TODO")
    merged.setdefault("tags", [])
    for k, v in item.items():
        if k != "path":
            merged[k] = v
    return merged


def alias_index(doc):
    """alias -> path, for every curated file."""
    idx = {}
    for cat in doc["categories"].values():
        for item in cat["items"]:
            for a in item.get("aliases", []):
                idx.setdefault(a, []).append(item["path"])
    return idx


def validate_aliases(doc):
    """An alias must be unique across the whole store, and well-formed."""
    errors = []
    for alias, paths in sorted(alias_index(doc).items()):
        if len(paths) > 1:
            errors.append("alias %r is claimed by %d files: %s -- an alias must "
                          "address exactly one file, use tags to group"
                          % (alias, len(paths), ", ".join(sorted(paths))))
        if not ALIAS_RE.match(alias):
            errors.append("alias %r is not lowercase kebab-case (%s)"
                          % (alias, ", ".join(sorted(paths))))
    return errors


# --------------------------------------------------------------------------- #
# rendering MANIFEST.md
# --------------------------------------------------------------------------- #
def fmt_bytes(n):
    return "%.0f KB" % (n / 1024) if n < 1024 * 1024 else "%.1f MB" % (n / 1048576)


def fmt_shape(item):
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
    L.append("Inventory of this repository: **%d curated files** across **%d categories**, "
             "plus **%d raw originals**." % (total, len(doc["categories"]), len(raw_items)))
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
        L.append("| [`%s/`](%s) | %d files | %s |"
                 % (name, name, len(cat["items"]), cat.get("description", "")))
    L.append("| [`%s/`](%s) | %d files | originals, listed at the end |"
             % (RAW_DIR, RAW_DIR, len(raw_items)))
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
    return "\n".join(L)


# --------------------------------------------------------------------------- #
def build():
    prev_by_path, prev_cat_desc = load_previous()

    categories = {}
    scanned = scan_categories()
    for name in sorted(scanned):
        categories[name] = {
            "description": prev_cat_desc.get(name, ""),
            "items": [merge(i, prev_by_path) for i in scanned[name]],
        }
    raw_items = [merge(i, prev_by_path, aliased=False) for i in scan_raw()]

    doc = {
        "schema_version": 1,
        "generated": dt.date.today().isoformat(),
        "categories": categories,
        "raw": {
            "description": prev_cat_desc.get(RAW_DIR, ""),
            "items": raw_items,
        },
    }

    seen = ({i["path"] for c in categories.values() for i in c["items"]}
            | {i["path"] for i in raw_items})
    gone = sorted(set(prev_by_path) - seen)
    return doc, gone


def _strip_date(text):
    return "\n".join(l for l in text.splitlines()
                     if '"generated"' not in l and "Generated `" not in l)


def regenerate():
    """Rescan and rewrite both manifests. Returns (doc, gone, errors).

    Nothing is written when there are errors, so a broken alias table can
    never land on disk. vdr calls this after every mutation.
    """
    doc, gone = build()
    errors = validate_aliases(doc)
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

    errors = validate_aliases(doc)
    if errors:
        for e in errors:
            print("error: " + e, file=sys.stderr)
        print("nothing written -- fix the aliases in manifest.json first", file=sys.stderr)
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
