#!/usr/bin/env python3
"""vdr -- command line for this resource store.

Addressing an asset:

    vdr get neko-blue                 the curated file an alias points at
    vdr get neko-blue --src           the raw original it came from
    vdr get [icon,white]              every file carrying all of those tags
    vdr search neko                   aliases and tags containing "neko"
    vdr search "*.ico" --F            globs, --F also searches file paths
    vdr exists neko-blue              true/false, and an exit code to match
    vdr info neko-blue                everything known about one file

Changing the store:

    vdr add logo.png image [brand,logo]    copy in, curate, tag, register
    vdr add photo.png ico --alias dummy    same, converting to .ico on the way
    vdr reg neko-blue.ico app-icon         attach another alias to a file
    vdr rem app-icon                       detach it again
    vdr del <alias>                        delete the curated file (asks first)
    vdr purge <alias>                      delete curated file *and* its raw

Convenience:

    vdr list [category]               what is in the store
    vdr tags                          every tag, with counts
    vdr cp neko-purple ./MyApp        copy an asset into a project
    vdr sync [--check]                rebuild the manifests

Aliases address exactly one file; tags select groups. Every command that
mutates the store rewrites MANIFEST.md and manifest.json, and refuses to leave
either in a broken state.
"""
import argparse
import fnmatch
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_manifest as gen  # noqa: E402

# The manifest is UTF-8 and carries "×" and friends; a legacy Windows console
# is not, and would mangle them on the way out.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError):
        pass

ROOT = gen.ROOT
MANIFEST_JSON = gen.MANIFEST_JSON

# resource type -> category folder. A type says what a file *is*; the category
# is where that kind of thing lives. Pass --category to override.
TYPE_CATEGORY = {
    "ico": "windows_icons",
    "image": "images",
    "vector": "vectors",
    "sprite": "sprites",
    "spritesheet": "spritesheets",
    "sound": "sounds",
    "font": "fonts",
}

EXT_TYPE = {
    ".ico": "ico",
    ".png": "image", ".jpg": "image", ".jpeg": "image", ".webp": "image",
    ".gif": "image", ".bmp": "image", ".tif": "image", ".tiff": "image",
    ".svg": "vector",
    ".wav": "sound", ".mp3": "sound", ".ogg": "sound", ".flac": "sound",
    ".ttf": "font", ".otf": "font", ".woff": "font", ".woff2": "font",
}

# Types whose curated file has a fixed extension regardless of what came in.
TYPE_EXT = {"ico": ".ico"}


def _to_ico(src, dst):
    import png_to_ico
    png_to_ico.build_ico(src, dst)


# (what the file is, what you asked for) -> how to get there
CONVERTERS = {
    ("image", "ico"): _to_ico,
}


# --------------------------------------------------------------------------- #
# loading and addressing
# --------------------------------------------------------------------------- #
def load():
    if not os.path.exists(MANIFEST_JSON):
        die("no manifest.json -- run `vdr sync` first")
    with open(MANIFEST_JSON, encoding="utf-8") as fh:
        return json.load(fh)


def die(msg, code=1):
    print("vdr: " + msg, file=sys.stderr)
    sys.exit(code)


def curated(doc):
    for cat in doc["categories"].values():
        for item in cat["items"]:
            yield item


def raws(doc):
    return list(doc["raw"]["items"])


def by_alias(doc, alias):
    for item in curated(doc):
        if alias in item.get("aliases", []):
            return item
    return None


def resolve(doc, ref):
    """An alias, a filename, or a path -- all reach the same item."""
    item = by_alias(doc, ref)
    if item:
        return item
    norm = ref.replace("\\", "/").lstrip("./")
    for item in curated(doc):
        if item["path"] == norm or os.path.basename(item["path"]) == norm:
            return item
    return None


def require(doc, ref):
    item = resolve(doc, ref)
    if not item:
        hint = ""
        near = [a for a in gen.alias_index(doc) if ref.lower() in a.lower()]
        if near:
            hint = " -- did you mean: " + ", ".join(sorted(near)[:5])
        tagged = [t for t in all_tags(doc) if t == ref]
        if tagged:
            hint = " -- %r is a tag, not an alias: try `vdr get [%s]`" % (ref, ref)
        die("no alias or file %r%s" % (ref, hint))
    return item


def all_tags(doc):
    out = {}
    for item in curated(doc):
        for t in item.get("tags", []):
            out[t] = out.get(t, 0) + 1
    return out


def parse_tag_list(text):
    """[a,b] / a,b / a b -- all mean the same set of tags."""
    text = text.strip()
    if text.startswith("[") and text.endswith("]"):
        text = text[1:-1]
    return [t.strip() for t in text.replace(",", " ").split() if t.strip()]


def looks_like_tags(text):
    return text.strip().startswith("[") or "," in text


def rel(path):
    return path.replace("\\", "/")


def out_path(item_path, absolute):
    return os.path.join(ROOT, item_path.replace("/", os.sep)) if absolute else item_path


# --------------------------------------------------------------------------- #
# search
# --------------------------------------------------------------------------- #
def matches(needle, hay):
    if any(c in needle for c in "*?"):
        return fnmatch.fnmatch(hay.lower(), needle.lower())
    return needle.lower() in hay.lower()


def search(doc, needle, filenames=False):
    """Aliases and tags always; file paths only with --F.

    Curated filenames are already aliases, so what --F really buys is reaching
    raw originals, which carry no aliases at all.
    """
    hits = []
    for item in curated(doc):
        why = []
        why += ["alias:" + a for a in item.get("aliases", []) if matches(needle, a)]
        why += ["tag:" + t for t in item.get("tags", []) if matches(needle, t)]
        if filenames and matches(needle, item["path"]):
            why.append("path:" + item["path"])
        if why:
            hits.append((item, why))
    if filenames:
        for item in raws(doc):
            if matches(needle, item["path"]):
                hits.append((item, ["path:" + item["path"]]))
    return hits


def by_tags(doc, tags, any_of=False):
    want = {t.lower() for t in tags}
    out = []
    for item in curated(doc):
        have = {t.lower() for t in item.get("tags", [])}
        if (want & have) if any_of else want.issubset(have):
            out.append(item)
    return out


# --------------------------------------------------------------------------- #
# inference for `add`
# --------------------------------------------------------------------------- #
def kebab(name):
    out = []
    prev_dash = False
    for ch in name:
        if ch.isalnum():
            out.append(ch.lower())
            prev_dash = False
        elif not prev_dash:
            out.append("-")
            prev_dash = True
    return "".join(out).strip("-")


def infer_type(path):
    return EXT_TYPE.get(os.path.splitext(path)[1].lower())


def color_name(rgb):
    r, g, b = (c / 255.0 for c in rgb)
    mx, mn = max(r, g, b), min(r, g, b)
    v, d = mx, mx - mn
    s = 0 if mx == 0 else d / mx
    if v < 0.15:
        return "black"
    if s < 0.12:
        return "white" if v > 0.85 else "gray"
    if d == 0:
        h = 0
    elif mx == r:
        h = (60 * ((g - b) / d) + 360) % 360
    elif mx == g:
        h = 60 * ((b - r) / d) + 120
    else:
        h = 60 * ((r - g) / d) + 240
    for lo, hi, name in [(0, 15, "red"), (15, 45, "orange"), (45, 70, "yellow"),
                         (70, 165, "green"), (165, 200, "cyan"), (200, 255, "blue"),
                         (255, 290, "purple"), (290, 335, "magenta"), (335, 361, "red")]:
        if lo <= h < hi:
            return name
    return "red"


def infer_tags(measured, rtype, stem):
    tags = [rtype]
    if rtype == "ico":
        tags += ["icon", "windows"]
    family = stem.split("-")[0]
    if family and family != stem:
        tags.append(family)
    for c in (measured.get("colors") or [])[:2]:
        name = color_name(c["rgb"])
        if name not in tags:
            tags.append(name)
    if measured.get("has_alpha"):
        tags.append("transparent")
    seen, out = set(), []
    for t in tags:
        if t and t not in seen:
            seen.add(t)
            out.append(t)
    return out


# --------------------------------------------------------------------------- #
# writing
# --------------------------------------------------------------------------- #
def commit(mutate, quiet=False):
    """Apply a change to manifest.json, then rebuild -- rolling back on error."""
    before = open(MANIFEST_JSON, encoding="utf-8").read()
    doc = json.loads(before)
    mutate(doc)
    with open(MANIFEST_JSON, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")

    _, _, errors = gen.regenerate()
    if errors:
        with open(MANIFEST_JSON, "w", encoding="utf-8") as fh:
            fh.write(before)
        gen.regenerate()
        for e in errors:
            print("vdr: " + e, file=sys.stderr)
        die("rolled back, nothing changed")
    if not quiet:
        print("manifest rebuilt")


def normalize_alias(alias, suffix=""):
    """Aliases are lowercase by rule -- fold case rather than refuse over it."""
    folded = alias.lower()
    if folded != alias:
        print("vdr: aliases are lowercase, registering %r as %r" % (alias, folded),
              file=sys.stderr)
    if not gen.ALIAS_RE.match(folded):
        die("%r is not a valid alias -- lowercase letters, digits, . _ -%s"
            % (alias, suffix))
    return folded


def confirm(question, assume_yes):
    if assume_yes:
        return True
    try:
        return input(question + " [y/N] ").strip().lower() in ("y", "yes")
    except (EOFError, KeyboardInterrupt):
        # No one there to answer -- for a delete, silence means no.
        print()
        return False


def prune_empty(path):
    """Drop directories a delete emptied, up to the store root."""
    path = os.path.dirname(path)
    while os.path.isdir(path) and path != ROOT and not os.listdir(path):
        os.rmdir(path)
        path = os.path.dirname(path)


# --------------------------------------------------------------------------- #
# commands
# --------------------------------------------------------------------------- #
def cmd_get(args):
    doc = load()
    if looks_like_tags(args.query):
        items = by_tags(doc, parse_tag_list(args.query), args.any)
        if not items:
            die("no file carries %s %s"
                % ("any of" if args.any else "all of", parse_tag_list(args.query)))
    else:
        items = [require(doc, args.query)]

    for item in items:
        if args.src:
            src = item.get("source")
            if not src:
                print("%s: no raw source recorded" % item["path"], file=sys.stderr)
                continue
            print(out_path(src, args.abs))
        else:
            print(out_path(item["path"], args.abs))
    return 0


def cmd_search(args):
    doc = load()
    hits = search(doc, args.query, args.F)
    if args.json:
        print(json.dumps([{"path": i["path"], "aliases": i.get("aliases", []),
                           "tags": i.get("tags", []), "matched": w}
                          for i, w in hits], indent=2))
        return 0 if hits else 1
    if not hits:
        print("no match for %r%s" % (args.query, "" if args.F else " (try --F for paths)"))
        return 1
    width = max(len(i["path"]) for i, _ in hits)
    for item, why in hits:
        print("%-*s  %s" % (width, item["path"], " ".join(why)))
    return 0


def cmd_exists(args):
    doc = load()
    found = bool(search(doc, args.query, args.F))
    print("true" if found else "false")
    return 0 if found else 1


def cmd_info(args):
    doc = load()
    item = require(doc, args.alias)
    if args.json:
        print(json.dumps(item, indent=2, ensure_ascii=False))
        return 0

    fn = os.path.basename(item["path"])
    extra = [a for a in item.get("aliases", []) if a != fn]
    rows = [
        ("file", item["path"]),
        ("title", item.get("title", "")),
        ("aliases", "  ".join(item.get("aliases", []))),
        ("tags", "  ".join(item.get("tags", [])) or "-"),
        ("shape", gen.fmt_shape(item)),
        ("colors", "  ".join(c["hex"] for c in item.get("colors", [])) or "-"),
        ("size", gen.fmt_bytes(item["bytes"])),
        ("sha256", item["sha256"]),
        ("source", item.get("source", "-")),
        ("derivation", item.get("derivation", "-")),
    ]
    width = max(len(k) for k, _ in rows)
    for k, v in rows:
        print("%-*s  %s" % (width, k, v))
    print()
    print(item.get("description", ""))
    if item.get("notes"):
        print()
        print("note: " + item["notes"])
    if not extra:
        print()
        print("(only addressable by its filename -- `vdr reg %s <alias>` to add one)" % fn)
    return 0


def cmd_list(args):
    doc = load()
    for name, cat in doc["categories"].items():
        if args.category and name != args.category:
            continue
        print("%s/  (%d)" % (name, len(cat["items"])))
        for item in cat["items"]:
            fn = os.path.basename(item["path"])
            extra = [a for a in item.get("aliases", []) if a != fn]
            print("  %-28s %-22s %s" % (fn, " ".join(extra) or "-",
                                        " ".join(item.get("tags", []))))
        print()
    return 0


def cmd_tags(args):
    doc = load()
    counts = all_tags(doc)
    if not counts:
        print("no tags yet")
        return 0
    width = max(len(t) for t in counts)
    for tag in sorted(counts, key=lambda t: (-counts[t], t)):
        print("%-*s  %d" % (width, tag, counts[tag]))
    return 0


def cmd_reg(args):
    doc = load()
    item = require(doc, args.file)
    alias = normalize_alias(args.alias)
    owner = by_alias(doc, alias)
    if owner and owner["path"] != item["path"]:
        die("alias %r already points at %s" % (alias, owner["path"]))
    if alias in item.get("aliases", []):
        print("%s already answers to %r" % (item["path"], alias))
        return 0

    target = item["path"]

    def mutate(d):
        for it in curated(d):
            if it["path"] == target:
                it.setdefault("aliases", []).append(alias)

    commit(mutate, quiet=True)
    print("%s  ->  %s" % (alias, target))
    return 0


def cmd_rem(args):
    doc = load()
    item = by_alias(doc, args.alias)
    if not item:
        die("no alias %r" % args.alias)
    if args.alias == os.path.basename(item["path"]):
        die("%r is the filename alias of %s -- it is automatic and cannot be "
            "removed (rename the file instead)" % (args.alias, item["path"]))

    target = item["path"]

    def mutate(d):
        for it in curated(d):
            if it["path"] == target:
                it["aliases"] = [a for a in it.get("aliases", []) if a != args.alias]

    commit(mutate, quiet=True)
    print("removed %r from %s" % (args.alias, target))
    return 0


def cmd_add(args):
    if not os.path.isfile(args.resource):
        die("no such file: " + args.resource)
    doc = load()

    # ---- work out the intent first; nothing touches disk in this half ----
    rtype = args.type
    if not rtype:
        if args.no_autos:
            die("resource type not given and inference disabled by --no-autos")
        rtype = infer_type(args.resource)
        if not rtype:
            die("cannot infer a type for %s -- pass one explicitly"
                % os.path.basename(args.resource))

    category = args.category or TYPE_CATEGORY.get(rtype)
    if not category:
        die("no category known for type %r -- pass --category" % rtype)

    src_kind = infer_type(args.resource)
    convert = None
    if src_kind != rtype:
        convert = CONVERTERS.get((src_kind, rtype))
        if convert is None:
            die("no way to turn %s into %s -- add a converter, or pass the "
                "matching type" % (src_kind or "that file", rtype))

    ext = TYPE_EXT.get(rtype) or os.path.splitext(args.resource)[1].lower()
    stem = args.name or kebab(os.path.splitext(os.path.basename(args.resource))[0])
    batch = args.batch or stem.split("-")[0] or "misc"

    raw_dst = os.path.join(ROOT, gen.RAW_DIR, batch, os.path.basename(args.resource))
    cur_dst = os.path.join(ROOT, category, stem + ext)
    raw_rel = rel(os.path.relpath(raw_dst, ROOT))
    cur_rel = rel(os.path.relpath(cur_dst, ROOT))

    # ---- preflight: an alias that is taken must cost nothing ----
    aliases = [os.path.basename(cur_rel)] + [
        normalize_alias(a, " (nothing copied)") for a in (args.alias or [])]
    seen = set()
    for a in aliases:
        if a in seen:
            die("alias %r given twice (nothing copied)" % a)
        seen.add(a)
        owner = by_alias(doc, a)
        if owner and owner["path"] != cur_rel:
            die("alias %r already points at %s (nothing copied)" % (a, owner["path"]))
    if os.path.exists(cur_dst) and not args.force:
        die("%s already exists -- pass --force to replace (nothing copied)" % cur_rel)

    # ---- from here on we create files, so undo them if anything fails ----
    created = []
    try:
        os.makedirs(os.path.dirname(raw_dst), exist_ok=True)
        os.makedirs(os.path.dirname(cur_dst), exist_ok=True)

        if not os.path.exists(raw_dst):
            created.append(raw_dst)
        shutil.copy2(args.resource, raw_dst)

        if not os.path.exists(cur_dst):
            created.append(cur_dst)
        if convert:
            convert(raw_dst, cur_dst)
        else:
            shutil.copy2(args.resource, cur_dst)

        tags = parse_tag_list(args.tags) if args.tags else []
        if not tags and not args.no_auto_tags:
            tags = infer_tags(gen.measure(cur_dst, cur_rel), rtype, stem)

        def mutate(d):
            cat = d["categories"].setdefault(category, {"description": "", "items": []})
            cat["items"] = [i for i in cat["items"] if i["path"] != cur_rel]
            cat["items"].append({
                "path": cur_rel, "aliases": aliases, "title": stem,
                "description": "TODO", "tags": tags,
                "source": raw_rel,
                "derivation": "converted" if convert else "copy",
            })

        commit(mutate, quiet=True)
    except BaseException:
        for path in reversed(created):
            if os.path.exists(path):
                os.remove(path)
                prune_empty(path)
        if created:
            gen.regenerate()
            print("vdr: undid %d copied file(s)" % len(created), file=sys.stderr)
        raise

    print("added %s" % cur_rel)
    print("  raw     %s" % raw_rel)
    print("  type    %s%s" % (rtype, "" if args.type else " (inferred)"))
    if convert:
        print("  built   converted from %s by png_to_ico" % src_kind)
    print("  tags    %s%s" % (" ".join(tags) or "-",
                              "" if args.tags or not tags else " (inferred)"))
    print("  aliases %s" % " ".join(aliases))
    print("\nnow write its description in manifest.json (currently TODO)")
    return 0


def _delete(args, also_source):
    doc = load()
    item = require(doc, args.alias)
    curated_abs = os.path.join(ROOT, item["path"].replace("/", os.sep))
    source = item.get("source") if also_source else None

    if source:
        # A raw file can feed several curated files -- never orphan the others.
        others = [i["path"] for i in curated(doc)
                  if i.get("source") == source and i["path"] != item["path"]]
        if others:
            print("vdr: %s is also the source of %s -- keeping it"
                  % (source, ", ".join(others)), file=sys.stderr)
            source = None

    targets = [item["path"]] + ([source] if source else [])
    print("about to delete:")
    for t in targets:
        print("  " + t)
    if not confirm("delete %d file(s)?" % len(targets), args.yes):
        print("cancelled")
        return 1

    os.remove(curated_abs)
    prune_empty(curated_abs)
    if source:
        src_abs = os.path.join(ROOT, source.replace("/", os.sep))
        if os.path.exists(src_abs):
            os.remove(src_abs)
            prune_empty(src_abs)

    _, _, errors = gen.regenerate()
    for e in errors:
        print("vdr: " + e, file=sys.stderr)
    for t in targets:
        print("deleted " + t)
    return 0


def cmd_del(args):
    return _delete(args, also_source=False)


def cmd_purge(args):
    return _delete(args, also_source=True)


def cmd_cp(args):
    doc = load()
    item = require(doc, args.alias)
    path = item.get("source") if args.src else item["path"]
    if not path:
        die("no raw source recorded for " + item["path"])
    src = os.path.join(ROOT, path.replace("/", os.sep))
    dst = args.dest
    if os.path.isdir(dst):
        dst = os.path.join(dst, os.path.basename(path))
    shutil.copy2(src, dst)
    print("%s  ->  %s" % (path, dst))
    return 0


def cmd_sync(args):
    if args.check:
        return _sync_check()
    doc, gone, errors = gen.regenerate()
    for e in errors:
        print("vdr: " + e, file=sys.stderr)
    if errors:
        return 1
    curated_n = sum(len(c["items"]) for c in doc["categories"].values())
    print("%d curated, %d raw, %d aliases"
          % (curated_n, len(doc["raw"]["items"]), len(gen.alias_index(doc))))
    for c in doc["categories"].values():
        for i in c["items"]:
            if i.get("description") == "TODO":
                print("  needs a description: " + i["path"])
    for p in gone:
        print("  removed since last run: " + p)
    return 0


def _sync_check():
    sys.argv = ["gen_manifest.py", "--check"]
    return gen.main()


# --------------------------------------------------------------------------- #
def build_parser():
    ap = argparse.ArgumentParser(
        prog="vdr", description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("get", help="path of an alias, or of everything with some tags")
    p.add_argument("query", help="an alias, or [tag1,tag2]")
    p.add_argument("--src", action="store_true", help="the raw original instead")
    p.add_argument("--abs", action="store_true", help="absolute path")
    p.add_argument("--any", action="store_true", help="match any tag, not all")
    p.set_defaults(fn=cmd_get)

    p = sub.add_parser("search", help="find by alias or tag")
    p.add_argument("query", help="substring, or a glob like *.ico")
    p.add_argument("--F", action="store_true", help="also search file paths, raw included")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_search)

    p = sub.add_parser("exists", help="true/false, plus a matching exit code")
    p.add_argument("query")
    p.add_argument("--F", action="store_true", help="also search file paths, raw included")
    p.set_defaults(fn=cmd_exists)

    p = sub.add_parser("info", help="everything known about one file")
    p.add_argument("alias")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_info)

    p = sub.add_parser("list", help="what is in the store")
    p.add_argument("category", nargs="?")
    p.set_defaults(fn=cmd_list)

    p = sub.add_parser("tags", help="every tag, with counts")
    p.set_defaults(fn=cmd_tags)

    p = sub.add_parser("reg", help="attach an alias to a file")
    p.add_argument("file", help="filename, path, or an alias it already has")
    p.add_argument("alias")
    p.set_defaults(fn=cmd_reg)

    p = sub.add_parser("rem", help="detach an alias (the file stays)")
    p.add_argument("alias")
    p.set_defaults(fn=cmd_rem)

    p = sub.add_parser("add", help="copy a file into the store and register it")
    p.add_argument("resource")
    p.add_argument("type", nargs="?", choices=sorted(TYPE_CATEGORY), default=None)
    p.add_argument("tags", nargs="?", help="[tag1,tag2]")
    p.add_argument("--name", help="curated stem (default: kebab-case of the filename)")
    p.add_argument("--category", help="override the folder the type maps to")
    p.add_argument("--batch", help="raw/<batch>/ subfolder (default: the name's family)")
    p.add_argument("--alias", action="append", help="extra alias, repeatable")
    p.add_argument("--no-autos", action="store_true", help="do not infer the type")
    p.add_argument("--no-auto-tags", action="store_true", help="do not infer tags")
    p.add_argument("--force", action="store_true", help="replace an existing curated file")
    p.set_defaults(fn=cmd_add)

    p = sub.add_parser("del", help="delete the curated file, keep its raw original")
    p.add_argument("alias")
    p.add_argument("--yes", action="store_true")
    p.set_defaults(fn=cmd_del)

    p = sub.add_parser("purge", help="delete the curated file and its raw original")
    p.add_argument("alias")
    p.add_argument("--yes", action="store_true")
    p.set_defaults(fn=cmd_purge)

    p = sub.add_parser("cp", help="copy an asset out into a project")
    p.add_argument("alias")
    p.add_argument("dest")
    p.add_argument("--src", action="store_true", help="copy the raw original instead")
    p.set_defaults(fn=cmd_cp)

    p = sub.add_parser("sync", help="rebuild the manifests")
    p.add_argument("--check", action="store_true", help="verify without writing")
    p.set_defaults(fn=cmd_sync)

    return ap


def main():
    args = build_parser().parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
