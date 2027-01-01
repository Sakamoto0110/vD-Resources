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

Large files -- declared by URL and hash, never committed:

    vdr source <url> vlc-portable [portable]   track it without storing it
    vdr fetch vlc-portable                     download it into the cache
    vdr fetch --all --verify                   provision a machine, check hashes
    vdr get vlc-portable --abs                 where the fetched copy is
    vdr untrack vlc-portable                   stop declaring it
    vdr source ./Pack.7z pack-archive          no URL: held in the cache by hash
    vdr fetch pack-archive --from E:/Pack.7z   carry it to another machine, checked

PBR materials -- one folder each, one variant in git, the rest in the cache:

    vdr materials                              every material, what is cached here
    vdr info floor-tile-1                      maps, colour spaces, normal convention
    vdr cp floor-tile-1 ./assets               repo variant + material.json + licence
    vdr cp floor-tile-1 ./assets --res 4k --format png
    vdr fetch floor-tile-1                     rebuild its cache (or --from <dir|archive>)
    vdr material ./staging --collection x      import from an import.json
    vdr polyhaven brick_wall_001               from Poly Haven: 2K in git, 4K by URL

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

Versioning -- the store is a git repo, and an asset nobody pushed is an asset
nobody else has:

    vdr status                        branch, pending changes, unpushed commits
    vdr status --check                exit 1 if anything is uncommitted or unpushed
    vdr commit --push                 stage, commit, push -- message written for you
    vdr add logo.png --commit --push  add and close the loop in one command

Aliases address exactly one file; tags select groups. Every command that
mutates the store rewrites MANIFEST.md and manifest.json, and refuses to leave
either in a broken state. Nothing writes git history behind your back: `vdr
commit` is the only command that does, and only after showing what it will say.
"""
import argparse
import fnmatch
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_manifest as gen  # noqa: E402
import materials as mats  # noqa: E402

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
    "script": "scripts",
    "data": "data",
}

EXT_TYPE = {
    ".ico": "ico",
    ".png": "image", ".jpg": "image", ".jpeg": "image", ".webp": "image",
    ".gif": "image", ".bmp": "image", ".tif": "image", ".tiff": "image",
    ".svg": "vector",
    ".wav": "sound", ".mp3": "sound", ".ogg": "sound", ".flac": "sound",
    ".ttf": "font", ".otf": "font", ".woff": "font", ".woff2": "font",
    ".py": "script", ".ps1": "script", ".sh": "script",
    ".cmd": "script", ".bat": "script",
    ".json": "data", ".csv": "data", ".tsv": "data", ".txt": "data",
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


def by_path(doc, path):
    """The curated item at a store-relative path -- git speaks in paths."""
    for item in curated(doc):
        if item["path"] == path:
            return item
    return None


def resolve(doc, ref):
    """An alias, a filename, a path, or a filename without its extension.

    Aliases win outright, so an explicit short name still beats any filename
    that happens to share its stem. The extension-less form exists so a set of
    sixty generated sprites does not need sixty hand-written aliases to be
    reachable as `gate-and-64`; it refuses when two files share a stem, since
    an address that means two things is worse than one that fails.
    """
    item = by_alias(doc, ref)
    if item:
        return item
    norm = ref.replace("\\", "/").lstrip("./")
    for item in curated(doc):
        if item["path"] == norm or os.path.basename(item["path"]) == norm:
            return item
    stem_hits = [i for i in curated(doc)
                 if os.path.splitext(os.path.basename(i["path"]))[0] == norm]
    if len(stem_hits) > 1:
        die("%r names %d files -- say which: %s"
            % (ref, len(stem_hits),
               ", ".join(os.path.basename(i["path"]) for i in stem_hits)))
    return stem_hits[0] if stem_hits else None


def require(doc, ref):
    """A curated file, for the commands that can only act on one."""
    item = resolve(doc, ref)
    if not item:
        hint = ""
        if resolve_source(doc, ref) is not None:
            hint = " -- %r is a source, which has no file in the store" % ref
        else:
            near = [a for a in gen.alias_index(doc) if ref.lower() in a.lower()]
            if near:
                hint = " -- did you mean: " + ", ".join(sorted(near)[:5])
            tagged = [t for t in all_tags(doc) if t == ref]
            if tagged:
                hint = " -- %r is a tag, not an alias: try `vdr get [%s]`" % (ref, ref)
        die("no alias or file %r%s" % (ref, hint))
    return item


def is_pack(item):
    """Packs are the rows that carry an inventory instead of being one file."""
    return "inventory" in item


def resolve_pack(doc, ref):
    for p in gen.pack_items_of(doc):
        if ref in (p.get("aliases") or []) or ref == os.path.basename(p["path"]):
            return p
    return None


def require_any(doc, ref):
    """A curated file, a source or a pack -- for the commands that serve all three.

    Packs were missing here, which made `vdr get megapack` answer "no alias
    'megapack' -- did you mean: megapack", since the alias index knew them.
    """
    item = resolve(doc, ref)
    if item is None:
        item = resolve_source(doc, ref)
    if item is None:
        item = resolve_pack(doc, ref)
    if item is None:
        item = resolve_material(doc, ref)
    if item is None:
        hint = ""
        known = set(gen.alias_index(doc)) | set(gen.source_index(doc))
        near = sorted(a for a in known if ref.lower() in a.lower())
        if near:
            hint = " -- did you mean: " + ", ".join(near[:5])
        elif ref in all_tags(doc):
            hint = " -- %r is a tag, not an alias: try `vdr get [%s]`" % (ref, ref)
        die("no alias, file or source %r%s" % (ref, hint))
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
    # Sources answer to aliases and tags like anything else; --F reaches the
    # filename they land under and the URL they come from.
    for item in sources(doc):
        why = []
        why += ["alias:" + a for a in item.get("aliases", []) if matches(needle, a)]
        why += ["tag:" + t for t in item.get("tags", []) if matches(needle, t)]
        if filenames:
            if matches(needle, source_filename(item)):
                why.append("file:" + source_filename(item))
            if matches(needle, item["fetch"].get("url", "")):
                why.append("url:" + item["fetch"]["url"])
        if why:
            hits.append((item, why))
    for item in material_items(doc):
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
    for item in list(curated(doc)) + sources(doc) + material_items(doc):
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
def layout_warnings(doc):
    """Print undeclared-category warnings. They never block: see validate_layout."""
    warns = gen.validate_layout(doc)
    for w in warns:
        print("vdr: warning: " + w, file=sys.stderr)
    return warns


def declare_category(d, category):
    """Register a category vdr is creating, so only hand-made folders warn."""
    block = d.setdefault(gen.LAYOUT_KEY, {"categories": []})
    top = category.split("/")[0]
    if top not in block["categories"]:
        block["categories"] = sorted(block["categories"] + [top])


def write_manifest(mutate, quiet=False):
    """Apply a change to manifest.json, then rebuild -- rolling back on error.

    Nothing to do with git: this writes the index, `vdr commit` writes history.
    """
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
# sources -- the files this repo refuses to carry
#
# A source is a manifest row with a URL and a hash and no file in the store.
# Git is append-only: a 200 MB binary committed once is 200 MB in every clone
# forever, even after a later delete, and the raw/ provenance rule would make
# it 400. A recipe is a few hundred bytes. `vdr fetch` materialises one into a
# cache git ignores, which is also where the sha256 stops being a decorative
# field and starts being a check.
# --------------------------------------------------------------------------- #
CACHE_DIR = os.environ.get("VDR_CACHE") or os.path.join(ROOT, ".cache")


def is_source(item):
    """Sources are the rows with no file behind them."""
    return "fetch" in item


def sources(doc):
    return gen.source_items(doc)


def source_by_alias(doc, alias):
    hits = gen.source_index(doc).get(alias)
    return hits[0] if hits else None


def url_filename(url):
    name = url.split("?")[0].split("#")[0].rstrip("/").split("/")[-1]
    return name or "download"


def source_filename(item):
    return item.get("fetch", {}).get("filename") or url_filename(
        item.get("fetch", {}).get("url", ""))


def cache_path(item):
    """One folder per source, so two versions of the same filename cannot
    overwrite each other in the cache."""
    return os.path.join(CACHE_DIR, gen.source_name(item), source_filename(item))


def resolve_source(doc, ref):
    item = source_by_alias(doc, ref)
    if item is not None:
        return item
    for item in sources(doc):
        if source_filename(item) == ref:
            return item
    return None


def item_label(item):
    """What to print for an item that may have no path."""
    return item.get("path") or "(source) " + gen.source_name(item)


def _drop(path):
    if os.path.exists(path):
        try:
            os.remove(path)
        except OSError:
            pass


def _progress(done, total):
    if total:
        sys.stderr.write("\r  %s / %s  %d%%    "
                         % (gen.fmt_bytes(done), gen.fmt_bytes(total),
                            done * 100 // total))
    else:
        sys.stderr.write("\r  %s    " % gen.fmt_bytes(done))


def download(url, dst, expect_sha=None, expect_md5=None, expect_bytes=None):
    """Stream a URL to dst, hashing as it goes. Returns (sha256, bytes).

    Writes to <dst>.part and renames on success, so an interrupted fetch can
    never be mistaken for a complete one, and keeps nothing at all when the
    bytes do not match what was promised. That is the sha256 the manifest
    holds, or, for a file declared by its provider and never downloaded here,
    the md5 and size the provider published.
    """
    import hashlib
    import urllib.error
    import urllib.request

    # Progress goes to stderr and the caller's header to stdout; without this
    # the two interleave backwards as soon as stdout is a pipe.
    sys.stdout.flush()
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    part = dst + ".part"
    # urllib's default agent is refused outright by some hosts.
    req = urllib.request.Request(url, headers={"User-Agent": "vdr (resource store)"})
    h = hashlib.sha256()
    m5 = hashlib.md5() if expect_md5 else None
    total = 0
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            declared = int(resp.headers.get("Content-Length") or 0)
            with open(part, "wb") as fh:
                for block in iter(lambda: resp.read(1 << 20), b""):
                    fh.write(block)
                    h.update(block)
                    if m5:
                        m5.update(block)
                    total += len(block)
                    _progress(total, declared)
        sys.stderr.write("\n")
    except urllib.error.HTTPError as exc:
        _drop(part)
        die("%s returned HTTP %s %s" % (url, exc.code, exc.reason))
    except urllib.error.URLError as exc:
        _drop(part)
        die("could not reach %s: %s" % (url, exc.reason))
    except BaseException:
        _drop(part)
        raise

    got = h.hexdigest()
    if expect_sha and got != expect_sha:
        _drop(part)
        die("sha256 mismatch for %s\n  manifest says %s\n  download is   %s\n"
            "the remote file changed under its URL, or the transfer was "
            "tampered with -- nothing kept" % (url, expect_sha, got))
    if (m5 and m5.hexdigest() != expect_md5) or (expect_bytes and total != expect_bytes):
        _drop(part)
        die("%s is not the file its record declares\n  declared  md5 %s, %s\n"
            "  download  md5 %s, %s\nthe remote file changed under its URL, or the "
            "transfer was tampered with -- nothing kept"
            % (url, expect_md5 or "-", expect_bytes or "-",
               m5.hexdigest() if m5 else "-", total))
    os.replace(part, dst)
    return got, total


def fetch_one(item, force=False, verify=False):
    """Make one source present in the cache. Returns an exit code."""
    name = gen.source_name(item)
    f = item.get("fetch", {})
    dst = cache_path(item)

    if os.path.exists(dst) and not force:
        if not verify:
            print("%-18s cached   %s" % (name, dst))
            return 0
        got = gen.sha256_file(dst)
        if f.get("sha256") and got != f["sha256"]:
            print("%-18s BAD      %s\n  manifest says %s, cache has %s -- "
                  "`vdr fetch %s --force` to replace it"
                  % (name, dst, f["sha256"][:12], got[:12], name), file=sys.stderr)
            return 1
        print("%-18s verified %s" % (name, dst))
        return 0

    if f.get("local"):
        # No URL to go back to: the bytes are wherever someone kept them.
        print("%-18s missing  local only -- it has no URL, so it reaches this "
              "machine only by hand: copy %s (sha256 %s, %s) here and run `vdr "
              "fetch %s --from <file>`"
              % (name, source_filename(item), (f.get("sha256") or "?")[:12],
                 gen.fmt_bytes(f.get("bytes") or 0), name), file=sys.stderr)
        return 1

    print("%s  <-  %s" % (name, f.get("url", "?")))
    got, total = download(f["url"], dst, f.get("sha256"))
    if not f.get("sha256"):
        # Registered with --no-fetch: this download defines the hash rather
        # than being checked by it, and the output should not pretend otherwise.
        def mutate(d):
            for row in d[gen.SOURCES_KEY]["items"]:
                if gen.source_name(row) == name:
                    row.setdefault("fetch", {})["sha256"] = got
                    row["fetch"]["bytes"] = total
        write_manifest(mutate, quiet=True)
        print("  recorded sha256 %s -- first download, so nothing verified it"
              % got[:12])
    print("  %s  %s" % (gen.fmt_bytes(total), dst))
    return 0


def copy_verified(src, dst, expect_sha=None):
    """Copy src to dst through <dst>.part, hashing on the way. Returns (ok, sha).

    With expect_sha, a copy that does not match is dropped and nothing lands:
    a file carried by hand from another machine is exactly the one whose bytes
    nobody has checked.
    """
    import hashlib
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    part = dst + ".part"
    h = hashlib.sha256()
    try:
        with open(src, "rb") as fi, open(part, "wb") as fo:
            for block in iter(lambda: fi.read(1 << 20), b""):
                fo.write(block)
                h.update(block)
    except BaseException:
        _drop(part)
        raise
    got = h.hexdigest()
    if expect_sha and got != expect_sha:
        _drop(part)
        return False, got
    os.replace(part, dst)
    return True, got


def fetch_from(item, src, force=False):
    """Fill a source's cache slot from a file someone carried here."""
    name = gen.source_name(item)
    f = item.get("fetch", {})
    dst = cache_path(item)
    if not os.path.isfile(src):
        die("not a file: " + src)
    if not f.get("sha256"):
        die("%s has no sha256 recorded, so there is nothing to check %s against "
            "-- fetch it from its URL first" % (name, src))
    if os.path.exists(dst) and not force:
        if gen.sha256_file(dst) == f["sha256"]:
            print("%-18s cached   %s (already, and it matches)" % (name, dst))
            return 0
        die("%s is cached but does not match its hash -- pass --force to replace it"
            % name)
    print("%s  <-  %s" % (name, src))
    sys.stdout.flush()
    ok, got = copy_verified(src, dst, f["sha256"])
    if not ok:
        die("sha256 mismatch: %s is not the %s this store declares\n"
            "  manifest says %s\n  that file is   %s\nnothing kept"
            % (src, name, f["sha256"], got))
    print("  %s  verified  %s" % (gen.fmt_bytes(os.path.getsize(dst)), dst))
    return 0


# --------------------------------------------------------------------------- #
# materials -- PBR texture sets, see tools/materials.py
#
# A material is one row and one folder. Its record lists every file with a
# tier: `repo` files are committed in the folder, `local` ones are declared by
# sha256 and held in the cache under the same relative path. Nothing about the
# local tier reaches the manifest, because whether this machine has it is a
# fact about this machine.
# --------------------------------------------------------------------------- #
def is_material(item):
    return "record" in item


def material_items(doc):
    return gen.material_items_of(doc)


def resolve_material(doc, ref):
    for m in material_items(doc):
        if ref in (m.get("aliases") or []) or ref == os.path.basename(m["path"]):
            return m
    return None


def material_dir(item):
    return os.path.join(ROOT, *item["path"].split("/"))


def material_cache_dir(item):
    return os.path.join(CACHE_DIR, *item["path"].split("/"))


def material_record(item):
    return mats.load_record(material_dir(item))


def material_file(item, f):
    base = material_dir(item) if f.get("tier") == "repo" else material_cache_dir(item)
    return os.path.join(base, *f["file"].split("/"))


def pick_variant(item, rec, res=None, fmt=None):
    """The one variant asked for; with no filter, the one in the repo."""
    vs = mats.variants(rec)
    if not res and not fmt:
        hit = [v for v in vs if v[2] == "repo"][:1]
    else:
        hit = [v for v in vs
               if (not res or v[1].lower() == res.lower())
               and (not fmt or v[0].lower() == fmt.lower())]
    if len(hit) != 1:
        have = ", ".join("%s %s (%s)" % (v[1], v[0], v[2]) for v in vs)
        die("%s: %s -- it has %s"
            % (gen.alias_or_name(item),
               "no variant matches" if not hit else
               "%d variants match, narrow it with --res and --format" % len(hit), have))
    return hit[0]


def tar_exe():
    """A tar that reads 7z: Windows ships bsdtar in System32, git's is GNU and does not."""
    sysdir = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "tar.exe")
    if os.path.exists(sysdir):
        return sysdir
    return shutil.which("bsdtar") or shutil.which("tar")


def _hashes(path, md5=False):
    """(sha256, md5 or None) of a file, in one read."""
    import hashlib
    sh = hashlib.sha256()
    m5 = hashlib.md5() if md5 else None
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            sh.update(block)
            if m5:
                m5.update(block)
    return sh.hexdigest(), (m5.hexdigest() if m5 else None)


def file_key(f):
    """What a material file is matched on: its sha256, or, for one declared by
    its provider and never downloaded here, the md5 the provider published."""
    return f["sha256"] if f.get("sha256") else "md5:%s" % f.get("md5")


def file_matches(path, f):
    if f.get("bytes") and os.path.getsize(path) != f["bytes"]:
        return False
    sha, md5 = _hashes(path, md5=not f.get("sha256"))
    return sha == f["sha256"] if f.get("sha256") else md5 == f.get("md5")


def _hash_index(folder, sizes, md5=False):
    """file_key -> path for the files under folder whose size is one we want."""
    out = {}
    for dirpath, _, filenames in os.walk(folder):
        for fn in filenames:
            p = os.path.join(dirpath, fn)
            try:
                if os.path.getsize(p) in sizes:
                    sha, m5 = _hashes(p, md5)
                    out.setdefault(sha, p)
                    if m5:
                        out.setdefault("md5:" + m5, p)
            except OSError:
                continue
    return out


def _extract(archive, members, into):
    tool = tar_exe()
    if not tool:
        die("no tar on this machine to open %s with" % archive)
    os.makedirs(into, exist_ok=True)
    print("  extracting %s from %s ..." % (gen.plural(len(members), "file"), os.path.basename(archive)))
    sys.stdout.flush()
    p = subprocess.run([tool, "-xf", archive, "-C", into] + members,
                       capture_output=True, text=True)
    if p.returncode != 0:
        die("could not extract from %s: %s" % (archive, (p.stderr or "").strip()[:300]))


def _material_by_url(item, name, files):
    """Download files declared by URL, each checked on arrival. Returns the count."""
    total = sum(f.get("bytes") or 0 for f in files)
    print("%-18s downloading %s, %s, from %s"
          % (name, gen.plural(len(files), "file"), gen.fmt_bytes(total),
             files[0]["url"].split("/")[2]))
    for f in files:
        print("  %s" % f["file"])
        download(f["url"], material_file(item, f), f.get("sha256"), f.get("md5"),
                 f.get("bytes"))
    return len(files)


def _material_by_hash(doc, item, rec, name, files, from_path):
    """Find files by hash in a folder or an archive. Returns (got, lost), or None
    when there is nothing to look in -- having said why."""
    tmp = None
    try:
        sizes = {f["bytes"] for f in files}
        md5 = any(not f.get("sha256") for f in files)
        if from_path and os.path.isdir(from_path):
            index = _hash_index(from_path, sizes, md5)
        else:
            archive = from_path
            if not archive:
                src_alias = (rec.get("origin") or {}).get("source")
                src = resolve_source(doc, src_alias) if src_alias else None
                if src is None or not os.path.exists(cache_path(src)):
                    print("%-18s %s missing, and nowhere to take them from"
                          % (name, gen.plural(len(files), "local file")), file=sys.stderr)
                    if src is not None:
                        print("  they come out of %s, which is not in this cache: carry "
                              "the archive here and `vdr fetch %s --from <file>`, then "
                              "fetch this again" % (src_alias, src_alias), file=sys.stderr)
                    else:
                        print("  pass --from <folder or archive> holding them",
                              file=sys.stderr)
                    return None
                archive = cache_path(src)
            if not os.path.isfile(archive):
                die("not a folder or a file: " + archive)
            tmp = os.path.join(CACHE_DIR, ".extract-%d" % os.getpid())
            members = [f["original"] for f in files if f.get("original")]
            _extract(archive, members if len(members) == len(files) else [], tmp)
            index = _hash_index(tmp, sizes, md5)

        got, lost = 0, []
        for f in files:
            src = index.get(file_key(f))
            if not src:
                lost.append(f["file"])
                continue
            ok, _ = copy_verified(src, material_file(item, f), f.get("sha256"))
            if ok:
                got += 1
            else:
                lost.append(f["file"])
        return got, lost
    finally:
        if tmp and os.path.isdir(tmp):
            shutil.rmtree(tmp, ignore_errors=True)


def fetch_material(doc, item, from_path=None, force=False, verify=False, res=None, fmt=None,
                   lenient=False):
    """Fill a material's local tier in the cache. Returns an exit code.

    A file declared by URL is downloaded from it and checked against the md5
    and size its provider published. Any other file is found by hash in a
    folder or archive given with --from, or in the archive the material was
    extracted from, when that is a source already in the cache. Matching is by
    hash, not by name -- the files were renamed on the way in, and a hash is
    the only name that survives that.
    """
    name = gen.alias_or_name(item)
    rec = material_record(item)
    want = [f for f in rec.get("files", []) if f.get("tier") == "local"]
    if res or fmt:
        if lenient and not [v for v in mats.variants(rec)
                            if (not res or v[1].lower() == res.lower())
                            and (not fmt or v[0].lower() == fmt.lower())]:
            # --all with a filter: a material without that variant is not an error.
            print("%-18s no %s variant, skipped"
                  % (name, " ".join(x for x in (res, fmt and fmt.upper()) if x)))
            return 0
        _, _, _, files = pick_variant(item, rec, res, fmt)
        keep = {f["file"] for f in files}
        want = [f for f in want if f["file"] in keep]
    if not want:
        print("%-18s nothing local -- everything it has is in the repo" % name)
        return 0
    missing, bad = [], []
    for f in want:
        dst = material_file(item, f)
        if os.path.exists(dst) and not force:
            if verify and not file_matches(dst, f):
                bad.append(f)
        else:
            missing.append(f)
    if bad:
        print("%-18s %s in the cache failed the hash check, replacing"
              % (name, gen.plural(len(bad), "file")), file=sys.stderr)
    todo = missing + bad
    if not todo:
        print("%-18s %s in the cache%s" % (name, gen.plural(len(want), "local file"),
                                           ", verified" if verify else ""))
        return 0

    # --from is a promise that the bytes are there; otherwise a URL wins.
    by_url = [] if from_path else [f for f in todo if f.get("url")]
    rest = [f for f in todo if f not in by_url]
    got, lost = 0, []
    if by_url:
        got += _material_by_url(item, name, by_url)
    if rest:
        found = _material_by_hash(doc, item, rec, name, rest, from_path)
        if found is None:
            return 1
        got += found[0]
        lost = found[1]
    print("%-18s %s into %s" % (name, gen.plural(got, "file") + " verified and cached",
                                 material_cache_dir(item)))
    if lost:
        print("  %s not found with the right hash: %s%s"
              % (gen.plural(len(lost), "file"), ", ".join(lost[:3]),
                 ", ..." if len(lost) > 3 else ""), file=sys.stderr)
        return 1
    return 0


def copy_material(doc, item, dest, res=None, fmt=None, force=False):
    """One variant of a material, with its record and licence, into dest/<alias>/.

    The record written alongside lists only what was copied: a loader reading
    it must not go looking for a 4K map that stayed behind.
    """
    if not os.path.isdir(dest):
        die("the destination has to be a folder that exists: " + dest)
    name = gen.alias_or_name(item)
    rec = material_record(item)
    vfmt, vres, tier, files = pick_variant(item, rec, res, fmt)
    absent = [f["file"] for f in files if not os.path.exists(material_file(item, f))]
    if absent:
        miss = [f for f in files if f["file"] in absent]
        size = gen.fmt_bytes(sum(f.get("bytes") or 0 for f in miss))
        how = (", %s from %s" % (size, miss[0]["url"].split("/")[2])
               if all(f.get("url") for f in miss) else ", %s" % size)
        die("%s %s %s is not in this machine's cache (%s missing%s) -- `vdr fetch %s "
            "--res %s --format %s` first"
            % (name, vres, vfmt, gen.plural(len(absent), "file"), how, name, vres, vfmt))
    target = os.path.join(dest, name)
    if os.path.exists(target) and not force:
        die("%s already exists -- pass --force to replace it" % target)
    if os.path.isdir(target):
        # Replaced, not overlaid: a 2K map left beside a 4K record is a map
        # the record says is not there.
        shutil.rmtree(target)
    for f in files:
        dst = os.path.join(target, *f["file"].split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(material_file(item, f), dst)
    out = {k: v for k, v in rec.items() if k != "files"}
    out["variant"] = {"format": vfmt, "resolution": vres}
    out["from"] = "vD-Resources %s (%s)" % (item["path"], name)
    out["files"] = [{k: v for k, v in f.items() if k != "tier"} for f in files]
    with open(os.path.join(target, mats.RECORD), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    print("%s %s %s  ->  %s  (%s + %s)"
          % (name, vres, vfmt.upper(), target, gen.plural(len(files), "map"), mats.RECORD))
    if item.get("license_file"):
        lic = os.path.join(ROOT, *item["license_file"].split("/"))
        shutil.copy2(lic, os.path.join(target, os.path.basename(lic)))
        print("  + %s  (licence, copied with it)" % item["license_file"])
    return 0


def material_presence(item, files):
    """How many of these files this machine has."""
    return sum(1 for f in files if os.path.exists(material_file(item, f)))


# --------------------------------------------------------------------------- #
# git
#
# An asset that reached the store but not the remote is an asset the other
# machines do not have. These wrap the three questions worth asking -- what
# changed, is it committed, is it pushed -- and nothing more.
# --------------------------------------------------------------------------- #
def git(*argv):
    """Run git in the store root. Returns (code, stdout, stderr).

    stdout keeps its leading whitespace -- `status --porcelain` carries the
    staged/unstaged distinction in column one, and stripping it loses a
    character of the first path.
    """
    try:
        p = subprocess.run(("git",) + argv, cwd=ROOT, capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
    except FileNotFoundError:
        die("git is not on PATH -- cannot version the store")
    return p.returncode, (p.stdout or "").rstrip(), (p.stderr or "").strip()


def require_repo():
    code, out, _ = git("rev-parse", "--is-inside-work-tree")
    if code or out != "true":
        die("the store is not a git repository -- nothing to version")


def git_branch():
    _, branch, _ = git("rev-parse", "--abbrev-ref", "HEAD")
    return branch


def git_pending():
    """Everything git sees as changed, as (status, path) in porcelain order.

    -uall spells out untracked files instead of collapsing a wholly new folder
    into `images/`, which is what the first asset of a fresh category looks
    like -- and a folder is not a path the manifest can be matched against.
    """
    _, out, _ = git("status", "--porcelain", "-uall")
    rows = []
    for line in out.splitlines():
        if not line.strip():
            continue
        status, path = line[:2].strip(), line[3:].strip()
        # A rename reads "old -> new"; the new name is the one worth reporting.
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        rows.append((status, path.strip('"')))
    return rows


def git_drift():
    """(ahead, behind, upstream) against the tracking branch, or Nones if none."""
    code, up, _ = git("rev-parse", "--abbrev-ref",
                      "--symbolic-full-name", "@{upstream}")
    if code:
        return None, None, None
    _, counts, _ = git("rev-list", "--left-right", "--count", "%s...HEAD" % up)
    parts = counts.split() + ["0", "0"]
    return int(parts[1]), int(parts[0]), up      # left is upstream, right is us


def primary_alias(item):
    """The name a human would use for this one file.

    The alias matching the curated stem, when there is one: a file can also
    carry a family shortcut -- `neko` lives on neko-purple.ico -- and picking
    the shortest would name the family instead of the item. Failing that, the
    shortest bare alias, then the shortest of any.
    """
    if not item.get("path"):
        return gen.source_name(item)          # a source has no file to be named after
    stem = os.path.splitext(os.path.basename(item["path"]))[0]
    aliases = item.get("aliases", [])
    if not aliases:
        return stem
    if stem in aliases:
        return stem
    bare = [a for a in aliases if "." not in a]
    return sorted(bare or aliases, key=lambda a: (len(a), a))[0]


def asset_message(pending):
    """The commit message for an added asset, or None if that is not the change.

    Only a plain `vdr add` gets written for you. Anything else -- edited code,
    a deletion, several assets at once -- is a judgement call, so it wants -m.
    """
    doc = load()
    added, other = [], []
    for status, path in pending:
        if path in ("manifest.json", "MANIFEST.md"):
            continue                              # always travels with a change
        if path.startswith(gen.RAW_DIR + "/"):
            continue                              # the raw original follows its file
        item = by_path(doc, path)
        if item is not None and status in ("??", "A", "AM"):
            added.append(item)
        else:
            other.append(path)
    if other:
        return None
    if not added:
        # Nothing was copied in. A declared source looks exactly like this.
        return source_message(doc)
    if len(added) != 1:
        return None

    item = added[0]
    stem = item.get("title") or os.path.splitext(os.path.basename(item["path"]))[0]
    ext = os.path.splitext(item["path"])[1]
    lines = [
        "Add item: %s (%s) — alias `%s`" % (stem, ext, primary_alias(item)),
        "",
        "New asset in the store, registered with `vdr add`:",
        "",
        "- item:     %s" % stem,
        "- file:     %s" % item["path"],
        "- aliases:  %s" % (", ".join(item.get("aliases", [])) or "-"),
        "- tags:     %s" % (", ".join(item.get("tags", [])) or "-"),
    ]
    if item.get("source"):
        lines.append("- raw:      %s" % item["source"])
    if item.get("derivation") == "converted":
        lines.append("- built:    converted on the way in, not an original")
    if item.get("description") == "TODO":
        lines += ["", "Its description in manifest.json is still TODO."]
    return "\n".join(lines) + "\n"


def source_message(doc):
    """The commit message for a newly declared source, or None.

    A source add moves no files -- only the manifest grows a row -- so the only
    way to see what is new is against the sources HEAD already declared.
    """
    code, out, _ = git("show", "HEAD:manifest.json")
    if code:
        return None
    try:
        prev = json.loads(out)
    except ValueError:
        return None
    was = {a for i in prev.get(gen.SOURCES_KEY, {}).get("items", [])
           for a in i.get("aliases", [])}
    new = [i for i in sources(doc) if not (set(i.get("aliases", [])) & was)]
    if len(new) != 1:
        return None

    item = new[0]
    f = item.get("fetch", {})
    lines = [
        "Track source: %s — declared, not stored" % gen.source_name(item),
        "",
        "A large artifact the repo deliberately does not carry. `vdr fetch %s`"
        % gen.source_name(item),
        "downloads it into the local cache and checks it against the hash below.",
        "",
        "- source:   %s" % gen.source_name(item),
        "- aliases:  %s" % (", ".join(item.get("aliases", [])) or "-"),
        "- url:      %s" % f.get("url", "-"),
        "- filename: %s" % source_filename(item),
        "- tags:     %s" % (", ".join(item.get("tags", [])) or "-"),
    ]
    for label, key in (("version", "version"), ("license", "license"),
                       ("extract", "extract")):
        if f.get(key):
            lines.append("- %-9s %s" % (label + ":", f[key]))
    if f.get("bytes"):
        lines.append("- size:     %s" % gen.fmt_bytes(f["bytes"]))
    lines.append("- sha256:   %s" % (f.get("sha256") or "not recorded yet"))
    if item.get("description") == "TODO":
        lines += ["", "Its description in manifest.json is still TODO."]
    return "\n".join(lines) + "\n"


def git_push():
    """Push the current branch, setting an upstream the first time."""
    ahead, _, up = git_drift()
    if up is None:
        branch = git_branch()
        print("no upstream for %s -- setting origin/%s" % (branch, branch))
        code, out, err = git("push", "--set-upstream", "origin", branch)
    else:
        code, out, err = git("push")
    if code:
        die("push failed:\n" + (err or out or "git said nothing"))
    print("pushed %s" % (("%d commit(s)" % ahead) if ahead else "(already current)"))
    return 0


def do_commit(message=None, yes=False, push=False):
    """Stage the store, commit, and optionally push. Returns an exit code."""
    require_repo()
    pending = git_pending()

    if not pending:
        ahead, _, _ = git_drift()
        if push and ahead:
            return git_push()
        print("nothing to commit" + (", nothing to push" if push else ""))
        return 0

    message = message or asset_message(pending)
    if message is None:
        die("this change is not a single `vdr add` -- write the message with -m")

    print("about to commit:")
    for status, path in pending:
        print("  %-2s %s" % (status, path))
    print()
    for line in message.rstrip("\n").splitlines():
        print("  | " + line)
    print()
    action = "commit %d path(s) and push?" if push else "commit %d path(s)?"
    if not confirm(action % len(pending), yes):
        print("cancelled")
        return 1

    code, out, err = git("add", "-A", "--", ".")
    if code:
        die("could not stage:\n" + (err or out))
    # -F - keeps the message off the command line, where Windows would have to
    # guess an encoding for the em dash.
    try:
        p = subprocess.run(("git", "commit", "-F", "-"), cwd=ROOT, input=message,
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
    except FileNotFoundError:
        die("git is not on PATH -- cannot version the store")
    if p.returncode:
        die("commit failed:\n" + ((p.stderr or p.stdout or "").strip()))
    _, head, _ = git("log", "--oneline", "-1")
    print("committed %s" % head)
    return git_push() if push else 0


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
        items = [require_any(doc, args.query)]

    rc = 0
    for item in items:
        if is_pack(item) or is_material(item):
            print(out_path(item["path"], args.abs))
            continue
        if is_source(item):
            # A read command must not reach for the network: say where it would
            # be and what to run, rather than quietly downloading 200 MB.
            dst = cache_path(item)
            if not os.path.exists(dst):
                print("%s: not fetched -- run `vdr fetch %s`"
                      % (gen.source_name(item), gen.source_name(item)),
                      file=sys.stderr)
                rc = 1
                continue
            print(dst if args.abs else rel(os.path.relpath(dst, ROOT)))
        elif args.src:
            src = item.get("source")
            if not src:
                print("%s: no raw source recorded" % item["path"], file=sys.stderr)
                continue
            print(out_path(src, args.abs))
        else:
            print(out_path(item["path"], args.abs))
    return rc


def cmd_search(args):
    doc = load()
    hits = search(doc, args.query, args.F)
    if args.json:
        print(json.dumps([{"path": i.get("path"), "source": is_source(i),
                           "aliases": i.get("aliases", []),
                           "tags": i.get("tags", []), "matched": w}
                          for i, w in hits], indent=2))
        return 0 if hits else 1
    if not hits:
        print("no match for %r%s" % (args.query, "" if args.F else " (try --F for paths)"))
        return 1
    width = max(len(item_label(i)) for i, _ in hits)
    for item, why in hits:
        print("%-*s  %s" % (width, item_label(item), " ".join(why)))
    return 0


def cmd_exists(args):
    doc = load()
    found = bool(search(doc, args.query, args.F))
    print("true" if found else "false")
    return 0 if found else 1


def cmd_info(args):
    doc = load()
    item = require_any(doc, args.alias)
    if args.json:
        print(json.dumps(item, indent=2, ensure_ascii=False))
        return 0
    if is_source(item):
        return _info_source(item)
    if is_pack(item):
        return _info_pack(item)
    if is_material(item):
        return _info_material(doc, item)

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
        ("license", item.get("license", "-")),
        ("license file", item.get("license_file", "-")),
    ]
    width = max(len(k) for k, _ in rows)
    for k, v in rows:
        print("%-*s  %s" % (width, k, v))

    # Which set this belongs to, or which it produced -- the relationship the
    # folders cannot show, since a set spans categories.
    sets = gen.sets_index(doc)
    mine = sets.get(item.get("source"))
    if mine and len(mine) > 1:
        print("%-*s  %s, %s"
              % (width, "set", gen.set_name(doc, item["source"]),
                 gen.plural(len(mine), "member")))
    made = sets.get(item["path"])
    if made:
        spread = {}
        for p in made:
            spread[p.split("/")[0]] = spread.get(p.split("/")[0], 0) + 1
        print("%-*s  %s across %s"
              % (width, "produced", gen.plural(len(made), "file"),
                 "  ".join("%s/ %d" % (k, v) for k, v in sorted(spread.items()))))

    print()
    print(item.get("description", ""))
    if item.get("notes"):
        print()
        print("note: " + item["notes"])
    if not extra:
        print()
        print("(only addressable by its filename -- `vdr reg %s <alias>` to add one)" % fn)
    return 0


def _info_source(item):
    f = item.get("fetch", {})
    dst = cache_path(item)
    cached = os.path.exists(dst)
    state = "cached at %s" % dst if cached else "not fetched"
    rows = [
        ("kind", "source -- declared, no file in the store"
                 + (" (local only: no URL)" if f.get("local") else "")),
        ("name", gen.source_name(item)),
        ("aliases", "  ".join(item.get("aliases", []))),
        ("tags", "  ".join(item.get("tags", [])) or "-"),
        ("url", f.get("url") or "- (exists where it was added; carried with --from)"),
        ("filename", source_filename(item)),
        ("version", f.get("version") or "-"),
        ("license", f.get("license") or "-"),
        ("size", gen.fmt_bytes(f["bytes"]) if f.get("bytes") else "-"),
        ("sha256", f.get("sha256") or "- (not recorded yet)"),
        ("extract", f.get("extract") or "-"),
        ("cache", state),
    ]
    width = max(len(k) for k, _ in rows)
    for k, v in rows:
        print("%-*s  %s" % (width, k, v))
    print()
    print(item.get("description", ""))
    if item.get("notes"):
        print()
        print("note: " + item["notes"])
    if not cached:
        print()
        if f.get("local"):
            print("not on this machine: copy it from one that has it, then `vdr "
                  "fetch %s --from <file>` checks it against the hash"
                  % gen.source_name(item))
        else:
            print("`vdr fetch %s` downloads it; `vdr cp %s <dir>` needs it fetched "
                  "first" % (gen.source_name(item), gen.source_name(item)))
    return 0


def _info_material(doc, item):
    rec = material_record(item)
    name = gen.alias_or_name(item)
    normal = rec.get("normal") or {}
    spaces = {}
    for role, space in (rec.get("color_space") or {}).items():
        spaces.setdefault(space, []).append(role)
    origin = rec.get("origin") or {}
    src_alias = origin.get("source")
    src_state = "-"
    if src_alias:
        src = resolve_source(doc, src_alias)
        src_state = "%s (%s)" % (src_alias, "in the cache" if src is not None and
                                 os.path.exists(cache_path(src)) else "not on this machine")
    elif origin.get("provider"):
        src_state = "%s, %s%s" % (origin["provider"], origin.get("page") or origin.get("id"),
                                  ", published %s" % origin["published"]
                                  if origin.get("published") else "")
    left = rec.get("left_out") or []
    rows = [
        ("kind", "material -- PBR maps, one folder, one record"),
        ("name", "%s  (%s)" % (name, rec.get("name") or item.get("title", ""))),
        ("aliases", "  ".join(item.get("aliases") or []) or "-"),
        ("folder", item["path"]),
        ("tags", "  ".join(item.get("tags", [])) or "-"),
        ("maps", "  ".join(item.get("maps", []))),
        ("workflow", rec.get("workflow") or "-"),
        ("normal", normal.get("note") or normal.get("convention") or "-"),
        ("colour", "   ".join("%s: %s" % (k, " ".join(sorted(v)))
                              for k, v in sorted(spaces.items()))),
        ("scale", "%s mm" % " x ".join(str(x) for x in rec["scale_mm"])
                  if rec.get("scale_mm") else "not recorded"),
        ("license", item.get("license") or "NOT RECORDED"),
        ("license file", item.get("license_file") or "-"),
        ("from", src_state),
    ]
    if origin.get("authors"):
        rows.append(("authors", ", ".join("%s (%s)" % (k, v) if v else k
                                          for k, v in origin["authors"].items())))
    if left:
        rows.append(("left out", "  ".join(lo["key"] + ("?" if lo.get("open") else "")
                                           for lo in left)
                     + ("   (? = meaning not settled, see `vdr questions`)"
                        if any(lo.get("open") for lo in left) else "")))
    width = max(len(k) for k, _ in rows)
    for k, v in rows:
        print("%-*s  %s" % (width, k, v))
    print()
    print("variants:")
    for fmt, res, tier, files in mats.variants(rec):
        have = material_presence(item, files)
        state = ("in the repo" if tier == "repo" else
                 "cached" if have == len(files) else
                 "not cached" if have == 0 else "%d of %d cached" % (have, len(files)))
        if tier == "local" and have < len(files) and all(f.get("url") for f in files):
            state += ", by URL"
        print("  %-4s %-4s %-6s %-8s %9s  %s"
              % (res, fmt.upper(), tier, gen.plural(len(files), "map"),
                 gen.fmt_bytes(sum(f.get("bytes", 0) for f in files)), state))
    previews = [f for f in rec.get("files", []) if f.get("role") == "preview"]
    if previews:
        print("  %d preview%s, %s, %s" % (len(previews), "" if len(previews) == 1 else "s",
                                         previews[0].get("tier"),
                                         "cached" if material_presence(item, previews)
                                         == len(previews) else "not cached"))
    print()
    print(item.get("description", ""))
    for key in ("notes",):
        if item.get(key):
            print()
            print("note: " + item[key])
    if rec.get("review"):
        print()
        print("review: " + rec["review"])
    print()
    print("copy with `vdr cp %s <dir>` (the repo variant) or add --res/--format; "
          "`vdr fetch %s` fills the local ones" % (name, name))
    return 0


def _info_pack(item):
    anim = item.get("animated") or 0
    rows = [
        ("kind", "pack -- a third-party bundle held whole"),
        ("name", gen.alias_or_name(item)),
        ("aliases", "  ".join(item.get("aliases") or []) or "-"),
        ("folder", item["path"]),
        ("tags", "  ".join(item.get("tags", [])) or "-"),
        ("sprites", str(item.get("sprites", "?"))),
        ("formats", "  ".join("%s %d" % kv for kv in
                              sorted((item.get("by_format") or {}).items())) or "-"),
        ("animated", "%d, %s frames, longest %d"
                     % (anim, item.get("frames", "?"), item.get("max_frames", 0))
                     if anim else "none"),
        ("size", gen.fmt_bytes(item.get("bytes", 0))),
        ("inventory", item.get("inventory") or "-"),
        ("license", item.get("license") or "NOT RECORDED"),
    ]
    width = max(len(k) for k, _ in rows)
    for k, v in rows:
        print("%-*s  %s" % (width, k, v))
    secs = item.get("sections") or {}
    if secs:
        print()
        root = item.get("section_root")
        print("sections%s:" % (" (under %s/)" % root if root else ""))
        for name, n in secs.items():
            print("  %-34s %d" % (name, n))
        if item.get("loose"):
            print("  %-34s %d" % ("(loose, at the top)", item["loose"]))
    print()
    print(item.get("description", ""))
    if item.get("notes"):
        print()
        print("note: " + item["notes"])
    print()
    print("browse with `vdr ls %s:<path or glob>`, copy with `vdr cp %s:<section>`"
          % (gen.alias_or_name(item), gen.alias_or_name(item)))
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
    srcs = sources(doc)
    if srcs and args.category in (None, gen.SOURCES_KEY):
        print("sources  (%d, not in the repo)" % len(srcs))
        for item in srcs:
            name = gen.source_name(item)
            mark = "cached" if os.path.exists(cache_path(item)) else "-"
            if item.get("fetch", {}).get("local"):
                mark += " (local only)"
            print("  %-28s %-22s %s" % (name, mark,
                                        " ".join(item.get("tags", []))))
        print()
    ms = material_items(doc)
    if ms and args.category in (None, gen.MATERIALS_KEY):
        print("materials  (%d)" % len(ms))
        for m in ms:
            repo = [v for v in m.get("variants", []) if v["tier"] == "repo"]
            print("  %-28s %-22s %s" % (gen.alias_or_name(m),
                                        " ".join("%s %s" % (v["resolution"], v["format"])
                                                 for v in repo) or "-",
                                        " ".join(m.get("tags", []))))
        print()
    return 0


def cmd_sets(args):
    doc = load()
    sets = gen.sets_index(doc)
    if not sets:
        print("no sets -- nothing here shares a source with anything else")
        return 0
    for src, members in sets.items():
        spread = {}
        for p in members:
            spread[p.split("/")[0]] = spread.get(p.split("/")[0], 0) + 1
        print("%s  (%s)" % (gen.set_name(doc, src), gen.plural(len(members), "member")))
        print("  from    %s" % src)
        print("  across  %s" % "  ".join("%s/ %d" % (k, v)
                                         for k, v in sorted(spread.items())))
        if args.members:
            for p in members:
                print("    " + p)
        print()
    return 0


def cmd_tags(args):
    doc = load()
    counts = all_tags(doc)
    if not counts:
        print("no tags yet")
    else:
        width = max(len(t) for t in counts)
        for tag in sorted(counts, key=lambda t: (-counts[t], t)):
            print("%-*s  %d" % (width, tag, counts[tag]))
    # These are the curated files' tags, as `vdr list` is their listing. The
    # sprites inside packs carry their own, and `vdr ls` is theirs.
    packs = gen.pack_items_of(doc)
    if packs:
        n = sum(p.get("sprites") or 0 for p in packs)
        print()
        print("%s inside packs carry their own tags: `vdr ls --tags`, or scoped,"
              " `vdr ls megapack:AnimalPack --tags`" % gen.plural(n, "sprite"))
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

    write_manifest(mutate, quiet=True)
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

    write_manifest(mutate, quiet=True)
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
            declare_category(d, category)
            cat = d["categories"].setdefault(category, {"description": "", "items": []})
            # Replacing a file in place must not throw away what a human wrote
            # about it. "Keep the human fields, refresh everything measurable"
            # is merge()'s contract on every other path through this store, and
            # a --force that silently resets a description to TODO is the one
            # place it did not hold.
            prev = next((i for i in cat["items"] if i["path"] == cur_rel), {})
            cat["items"] = [i for i in cat["items"] if i["path"] != cur_rel]
            kept = [a for a in prev.get("aliases", [])
                    if a not in aliases and a != os.path.basename(cur_rel)]
            item = {
                "path": cur_rel, "aliases": aliases + kept,
                "title": prev.get("title") or stem,
                "description": prev.get("description", "TODO"),
                "tags": sorted(set(tags) | set(prev.get("tags", []))),
                "source": raw_rel,
                "derivation": "converted" if convert else "copy",
            }
            if prev.get("notes"):
                item["notes"] = prev["notes"]
            cat["items"].append(item)

        write_manifest(mutate, quiet=True)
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

    if args.commit or args.push:
        # Committing here bakes the TODO into history. It is the shortcut, not
        # the good path: describe the asset first, then `vdr commit --push`.
        print("committing with the description still TODO")
        return do_commit(None, args.yes, args.push)
    print("then `vdr commit --push`")
    return 0


def cmd_addset(args):
    """Register a whole generated set in one go.

    A script that draws sixty sprites produces one asset conceptually and sixty
    files practically. Adding them one at a time would mean sixty preflights,
    sixty raw/ duplicates and sixty descriptions for twelve drawings at five
    sizes -- so this takes the set's description once, and lets each row's own
    filename and shape carry the specifics.
    """
    if not os.path.isdir(args.folder):
        die("not a folder: " + args.folder)
    doc = load()

    category = args.category or TYPE_CATEGORY.get(args.type)
    if not category:
        die("no category known for type %r -- pass --category" % args.type)

    globs = args.glob or ["*"]
    names = sorted(f for f in os.listdir(args.folder)
                   if os.path.isfile(os.path.join(args.folder, f))
                   and any(fnmatch.fnmatch(f.lower(), g.lower()) for g in globs))
    if not names:
        die("nothing in %s matches %s" % (args.folder, " or ".join(globs)))

    if args.generated_by and not os.path.exists(
            os.path.join(ROOT, args.generated_by.replace("/", os.sep))):
        die("--generated-by %r is not in the store -- add the script first, so "
            "the provenance points at something that exists" % args.generated_by)

    tags = parse_tag_list(args.tags) if args.tags else []

    # ---- preflight every alias before a single file is copied ----
    plan, claimed = [], {}
    for name in names:
        cur_rel = rel("%s/%s" % (category, name))
        alias = name
        owner = by_alias(doc, alias)
        if owner and owner["path"] != cur_rel:
            die("alias %r already points at %s (nothing copied)"
                % (alias, owner["path"]))
        if source_by_alias(doc, alias):
            die("alias %r is already a source (nothing copied)" % alias)
        if alias in claimed:
            die("alias %r would be claimed twice (nothing copied)" % alias)
        claimed[alias] = cur_rel
        dst = os.path.join(ROOT, category, name)
        if os.path.exists(dst) and not args.force:
            die("%s already exists -- pass --force to replace (nothing copied)"
                % cur_rel)
        plan.append((os.path.join(args.folder, name), dst, cur_rel, alias))

    print("about to add %s to %s/" % (gen.plural(len(plan), "file"), category))
    for _, _, cur_rel, _ in plan[:4]:
        print("  " + cur_rel)
    if len(plan) > 4:
        print("  ... and %d more" % (len(plan) - 4))
    if not confirm("add %s?" % gen.plural(len(plan), "file"), args.yes):
        print("cancelled")
        return 1

    created = []
    try:
        os.makedirs(os.path.join(ROOT, category), exist_ok=True)
        for src, dst, _, _ in plan:
            if not os.path.exists(dst):
                created.append(dst)
            shutil.copy2(src, dst)

        def mutate(d):
            declare_category(d, category)
            cat = d["categories"].setdefault(category, {"description": "", "items": []})
            keep = {cur_rel for _, _, cur_rel, _ in plan}
            # Snapshot before dropping them: a re-run over the same paths still
            # has to carry forward the aliases and notes a human added.
            before = {i["path"]: i for i in cat["items"] if i["path"] in keep}
            cat["items"] = [i for i in cat["items"] if i["path"] not in keep]
            for _, dst, cur_rel, alias in plan:
                stem = os.path.splitext(os.path.basename(cur_rel))[0]
                own = set()
                if args.name_tags:
                    # `gate-xor-64` is a xor; the 64 is a size, not a kind.
                    own = {s for s in stem.split("-") if s and not s.isdigit()}
                prev = before.get(cur_rel, {})
                item = {
                    "path": cur_rel,
                    # The description is given per run and meant to replace;
                    # extra aliases and notes a human added are not.
                    "aliases": [alias] + [a for a in prev.get("aliases", [])
                                          if a != alias],
                    "title": stem,
                    "description": args.description,
                    "tags": sorted(set(tags) | own | set(
                        [] if args.no_auto_tags
                        else infer_tags(gen.measure(dst, cur_rel), args.type, stem))),
                }
                if prev.get("notes"):
                    item["notes"] = prev["notes"]
                if args.generated_by:
                    # Generated output has no raw original worth keeping: the
                    # script and the command are the provenance, and sixty byte
                    # copies in raw/ would prove nothing git does not.
                    item["source"] = args.generated_by
                    item["derivation"] = "generated"
                cat["items"].append(item)
            cat["items"].sort(key=lambda i: i["path"])

        write_manifest(mutate, quiet=True)
    except BaseException:
        for path in reversed(created):
            if os.path.exists(path):
                os.remove(path)
                prune_empty(path)
        if created:
            gen.regenerate()
            print("vdr: undid %d copied file(s)" % len(created), file=sys.stderr)
        raise

    print("added %s to %s/" % (gen.plural(len(plan), "file"), category))
    print("  tags        %s%s" % (" ".join(tags) or "-",
                                  "" if args.no_auto_tags else " + inferred"))
    if args.generated_by:
        print("  generated   from %s" % args.generated_by)
    print("  description shared across the set")
    return 0


def dependents(doc, path):
    """Curated items that point at this file: as their source, or their licence.

    Both are references validate_refs() refuses to leave dangling, so deleting
    the target has to be refused for either -- a licence file is the one an
    obligation hangs on, and the OFL does not care that it was an accident.
    """
    out = []
    for item in curated(doc):
        if item["path"] == path:
            continue
        for field in ("source", "license_file"):
            if item.get(field) == path:
                out.append((field, item["path"]))
    return sorted(out)


def _delete(args, also_source):
    doc = load()
    item = require(doc, args.alias)

    # Catching this after the fact would mean deleting the file and only then
    # finding the manifest unwritable, which leaves the store worse than it
    # started. A generator is the extreme case: for generated assets the script
    # is the only thing that makes them reproducible.
    users = dependents(doc, item["path"])
    if users:
        by_field = {}
        for field, path in users:
            by_field.setdefault(field, []).append(path)
        lines = []
        for field, paths in sorted(by_field.items()):
            why = ("would be left claiming a provenance that is gone"
                   if field == "source" else
                   "could then be copied out without the licence they require")
            lines.append("%s of %s, which %s:"
                         % ("the recorded source" if field == "source"
                            else "the licence file", gen.plural(len(paths), "item"), why))
            lines += ["  " + p for p in sorted(paths)[:3]]
            if len(paths) > 3:
                lines.append("  ... and %d more" % (len(paths) - 3))
        die("%s is %s\nDelete those first, or rewrite the field in manifest.json."
            % (item["path"], "\n".join(lines)))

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


def _copy_out(item, dest, want_src):
    """Copy one item out of the store. Returns (what it was, where it went)."""
    if is_source(item):
        src = cache_path(item)
        if not os.path.exists(src):
            die("%s is not fetched -- run `vdr fetch %s` first"
                % (gen.source_name(item), gen.source_name(item)))
        label = source_filename(item)
    else:
        path = item.get("source") if want_src else item["path"]
        if not path:
            die("no raw source recorded for " + item["path"])
        src = os.path.join(ROOT, path.replace("/", os.sep))
        label = path
    dst = dest
    if os.path.isdir(dst):
        dst = os.path.join(dst, os.path.basename(src))
    shutil.copy2(src, dst)
    return label, dst


def _carry_licences(doc, items, dest, already):
    """Copy the licence of anything that has one, alongside it.

    The OFL does not ask that a licence be filed somewhere, it asks that the
    text accompany the font wherever it goes -- so a project that copies a font
    out and ships it has to get the licence with it. Leaving that to whoever
    remembers is how a game gets exported out of compliance; the tool is the
    right place to hold the obligation. Returns the paths it wrote.
    """
    written = []
    for item in items:
        ref = item.get("license_file")
        if not ref or ref in already:
            continue
        already.add(ref)
        lic = by_path(doc, ref)
        if lic is None:
            # validate_refs refuses to write a manifest naming a file that is
            # not here, so this only happens to a store already broken.
            print("vdr: %s names %s as its licence and it is not in the store"
                  % (item["path"], ref), file=sys.stderr)
            continue
        _, dst = _copy_out(lic, dest, False)
        written.append((ref, dst))
    return written


def cmd_cp(args):
    doc = load()
    # A pack is addressed whole or by section, never by a per-sprite alias --
    # there are none, by design.
    pack, section = pack_ref(doc, args.alias)
    if pack is not None:
        return copy_pack(doc, pack, section, args.dest, args.yes,
                         args.force, args.exclude)
    # Tags are how the store groups things, and a set is exactly what a project
    # wants to pull: `get` took tags from the start, so `cp` taking them is the
    # half that was missing rather than a new idea.
    if looks_like_tags(args.alias):
        tags = parse_tag_list(args.alias)
        items = by_tags(doc, tags, args.any)
        if not items:
            die("no file carries %s %s" % ("any of" if args.any else "all of", tags))
        if not os.path.isdir(args.dest):
            die("%s match, so the destination has to be a folder that exists: %s"
                % (gen.plural(len(items), "file"), args.dest))
        # A material is a folder of maps, not a file: each gets its own folder.
        for m in [i for i in items if is_material(i)]:
            copy_material(doc, m, args.dest, args.res, args.format, args.force)
        items = [i for i in items if not is_material(i)]
        if not items:
            return 0
        for item in items:
            label, dst = _copy_out(item, args.dest, args.src)
            if len(items) <= 10:
                print("%s  ->  %s" % (label, dst))
        print("copied %s into %s" % (gen.plural(len(items), "file"), args.dest))
        # A selector wide enough to match the font usually matches its licence
        # too; seeding the seen-set with what was just copied keeps it from
        # being written twice and announced as if it had been missing.
        done = {i["path"] for i in items}
        for ref, dst in _carry_licences(doc, items, args.dest, done):
            print("  + %s  ->  %s  (licence, copied with it)" % (ref, dst))
        return 0

    item = require_any(doc, args.alias)
    if is_material(item):
        return copy_material(doc, item, args.dest, args.res, args.format, args.force)
    label, dst = _copy_out(item, args.dest, args.src)
    print("%s  ->  %s" % (label, dst))
    if not is_source(item) and item.get("license_file"):
        target = args.dest if os.path.isdir(args.dest) else os.path.dirname(dst) or "."
        for ref, lic_dst in _carry_licences(doc, [item], target, set()):
            print("  + %s  ->  %s  (licence, copied with it)" % (ref, lic_dst))
    return 0


def cmd_sync(args):
    if args.check:
        rc = _sync_check()
        warns = layout_warnings(load())
        return 1 if (rc or (args.strict and warns)) else 0
    doc, gone, errors = gen.regenerate()
    for e in errors:
        print("vdr: " + e, file=sys.stderr)
    if errors:
        return 1
    curated_n = sum(len(c["items"]) for c in doc["categories"].values())
    print("%d curated, %d raw, %d aliases%s%s"
          % (curated_n, len(doc["raw"]["items"]), len(gen.alias_index(doc)),
             ", " + gen.plural(len(sources(doc)), "source") if sources(doc) else "",
             ", " + gen.plural(len(material_items(doc)), "material")
             if material_items(doc) else ""))
    for c in doc["categories"].values():
        for i in c["items"]:
            if i.get("description") == "TODO":
                print("  needs a description: " + i["path"])
    for p in gone:
        print("  removed since last run: " + p)
    warns = layout_warnings(doc)
    return 1 if (args.strict and warns) else 0


def _sync_check():
    sys.argv = ["gen_manifest.py", "--check"]
    return gen.main()


def cmd_status(args):
    require_repo()
    pending = git_pending()
    ahead, behind, up = git_drift()
    todo = [i["path"] for i in curated(load()) if i.get("description") == "TODO"]

    if args.check:
        # For a hook or a pre-flight check: the lines that are wrong, and an
        # exit code. A TODO description is a manifest matter, not a git one, so
        # it is reported but does not fail the check.
        for _, path in pending:
            print("uncommitted  " + path)
        if ahead:
            print("unpushed     %d commit(s) on %s" % (ahead, git_branch()))
        for path in todo:
            print("note         %s still has a TODO description" % path)
        return 1 if (pending or ahead) else 0

    print("branch    %s" % git_branch())
    if up is None:
        print("upstream  none -- `vdr commit --push` will set one")
    else:
        drift = []
        if ahead:
            drift.append("%d ahead" % ahead)
        if behind:
            drift.append("%d behind" % behind)
        print("upstream  %s%s" % (up, " (%s)" % ", ".join(drift) if drift else " (in sync)"))

    if pending:
        print("\n%d uncommitted path(s):" % len(pending))
        for status, path in pending:
            print("  %-2s %s" % (status, path))
    else:
        print("\nworking tree clean")

    if todo:
        print("\n%d item(s) still described as TODO:" % len(todo))
        for path in todo:
            print("  " + path)

    if pending or ahead:
        print("\nrun `vdr commit --push` to close the loop")
    return 0


def cmd_commit(args):
    return do_commit(args.message, args.yes, args.push)


def cmd_untrack(args):
    doc = load()
    item = require_any(doc, args.alias)
    if not is_source(item):
        die("%s is a file in the store -- `vdr del` is the one for those"
            % args.alias)
    name = gen.source_name(item)
    cached = cache_path(item)
    have = os.path.exists(cached)

    print("about to stop tracking %s (%s)" % (name, item["fetch"].get("url", "?")))
    if have:
        print("  cached copy: %s%s"
              % (cached, "" if args.purge_cache else "  (kept)"))
    if not confirm("drop the declaration%s?"
                   % (" and the cached file" if args.purge_cache else ""),
                   args.yes):
        print("cancelled")
        return 1

    def mutate(d):
        block = d.setdefault(gen.SOURCES_KEY, {"description": "", "items": []})
        block["items"] = [i for i in block["items"]
                          if gen.source_name(i) != name]

    write_manifest(mutate, quiet=True)
    if have and args.purge_cache:
        os.remove(cached)
        prune_empty(cached)
        print("removed " + cached)
    print("untracked " + name)
    if have and not args.purge_cache:
        print("the downloaded file is still at %s -- delete it yourself, or "
              "use --purge-cache next time" % cached)
    return 0


def cmd_pack(args):
    """Bring a third-party bundle in whole, as one entry."""
    src = os.path.abspath(args.folder)
    if not os.path.isdir(src):
        die("not a folder: " + args.folder)
    inv = os.path.join(src, gen.INVENTORY)
    if not os.path.exists(inv):
        die("%s has no %s -- that file is the pack's only measurement, since "
            "nothing here walks a thousand sprites to count them"
            % (args.folder, gen.INVENTORY))

    doc = load()
    alias = normalize_alias(args.alias, " (nothing copied)")
    owner = by_alias(doc, alias)
    if owner:
        die("alias %r already points at %s (nothing copied)" % (alias, owner["path"]))
    dst = os.path.join(ROOT, gen.PACKS_DIR, alias)
    if os.path.exists(dst) and not args.force:
        die("packs/%s already exists -- pass --force to replace (nothing copied)"
            % alias)

    with open(inv, encoding="utf-8") as fh:
        meta = json.load(fh).get("totals", {})
    n, size = meta.get("sprites", "?"), gen.fmt_bytes(meta.get("bytes", 0))
    print("about to copy %s into packs/%s" % (args.folder, alias))
    print("  %s sprites, %s" % (n, size))
    print("  licence: %s" % args.license)
    if not confirm("copy it?", args.yes):
        print("cancelled")
        return 1

    sys.stdout.flush()
    if os.path.exists(dst) and args.force:
        shutil.rmtree(dst)
    os.makedirs(os.path.join(ROOT, gen.PACKS_DIR), exist_ok=True)
    shutil.copytree(src, dst)

    def mutate(d):
        block = d.setdefault(gen.PACKS_KEY, {"description": "", "items": []})
        path = rel("%s/%s" % (gen.PACKS_DIR, alias))
        block["items"] = [i for i in block["items"] if i["path"] != path]
        row = {"path": path, "aliases": [alias], "title": alias,
               "description": "TODO",
               "tags": parse_tag_list(args.tags) if args.tags else [],
               "license": args.license}
        if args.license_file:
            row["license_file"] = args.license_file
        block["items"].append(row)
        block["items"].sort(key=lambda i: i["path"])

    write_manifest(mutate, quiet=True)
    print("added packs/%s" % alias)
    print("\nnow write its description in manifest.json (currently TODO)")
    return 0


STAGING = "import.json"


def _stage_files(m):
    """(entry from import.json, role, format, resolution) for one material."""
    out = [(p, "preview", os.path.splitext(p["path"])[1].lstrip(".").lower(), None)
           for p in m.get("previews", [])]
    for v in m.get("variants", []):
        for role, f in v.get("maps", {}).items():
            out.append((f, role, v["format"].lower(), v["resolution"].lower()))
    return out


def _image_facts(path):
    """[width, height], mode, bits per channel -- what a loader has to know."""
    from PIL import Image
    with Image.open(path) as im:
        bits = {"I;16": 16, "I;16B": 16, "I;16L": 16, "I": 32, "F": 32}.get(im.mode, 8)
        return list(im.size), im.mode, bits


def cmd_material(args):
    """Bring PBR materials in from a staging folder that carries an import.json."""
    stage = os.path.abspath(args.folder)
    spec = os.path.join(stage, STAGING)
    if not os.path.exists(spec):
        die("%s has no %s -- the staging inventory is what says which file is "
            "which map" % (args.folder, STAGING))
    with open(spec, encoding="utf-8") as fh:
        staged = json.load(fh)
    try:
        repo_fmt, repo_res = [s.strip().lower() for s in args.repo.split(":")]
    except ValueError:
        die("--repo takes format:resolution, e.g. jpg:2k")
    return import_staged(stage, staged, (repo_fmt, repo_res), args.collection,
                         args.license, origin=args.origin, terms_file=args.terms_file,
                         force=args.force, yes=args.yes)


def import_staged(stage, staged, repo, collection, license, origin=None,
                  terms_file=None, force=False, yes=False):
    """Import every material an import.json describes. Returns an exit code.

    The staging folder is the measurement, the way a pack's inventory is: one
    entry per material, every file with its hash and original name. This checks
    every hash before copying anything, measures the normal convention against
    the height map, commits the repo variant and holds every other file in the
    cache. A file the staging declares by `url` and `md5` without holding it is
    recorded as such, for `vdr fetch` to download later.
    """
    repo_fmt, repo_res = repo
    coll = normalize_alias(collection, " (nothing copied)")
    doc = load()

    def present(f):
        return os.path.exists(os.path.join(stage, *f["path"].split("/")))

    # ---- check everything before touching anything ----
    print("checking %s against their hashes ..." % gen.plural(
        sum(1 for m in staged.get("materials", []) for f, _, _, _ in _stage_files(m)
            if present(f)), "staged file"))
    sys.stdout.flush()
    bad = []
    for m in staged.get("materials", []):
        for f, _, _, _ in _stage_files(m):
            p = os.path.join(stage, *f["path"].split("/"))
            if not os.path.exists(p):
                if not (f.get("url") and f.get("md5") and f.get("bytes")):
                    bad.append("missing " + f["path"])
            elif not f.get("sha256") or gen.sha256_file(p) != f["sha256"]:
                bad.append("changed " + f["path"])
    if bad:
        die("the staging folder does not match its %s (nothing copied):\n  %s"
            % (STAGING, "\n  ".join(bad[:10])))

    if origin and resolve_source(doc, origin) is None:
        die("--origin %s is not a declared source -- `vdr source <archive> %s "
            "--license ...` first, so the provenance points at something"
            % (origin, origin))
    terms_dst_rel = None
    if terms_file:
        tf = os.path.join(stage, terms_file)
        if not os.path.isfile(tf):
            die("no terms file at " + tf)
        terms_dst_rel = "%s/%s/%s-%s" % (gen.MATERIALS_DIR, coll, coll,
                                         os.path.basename(tf).lower())

    plan = []
    for m in staged.get("materials", []):
        alias = normalize_alias(m["alias"], " (nothing copied)")
        owner = (by_alias(doc, alias) or resolve_pack(doc, alias)
                 or source_by_alias(doc, alias))
        existing = resolve_material(doc, alias)
        if owner or (existing and not force):
            die("alias %r is taken (nothing copied)%s"
                % (alias, " -- pass --force to re-import" if existing else ""))
        folder_rel = "%s/%s/%s" % (gen.MATERIALS_DIR, coll, alias)
        if existing and existing["path"] != folder_rel:
            die("%s is already at %s, not in collection %s (nothing copied)"
                % (alias, existing["path"], coll))
        files, roles = [], set()
        for f, role, fmt, res in _stage_files(m):
            rel_in = f["path"]
            prefix = m["folder"].rstrip("/") + "/"
            if not rel_in.startswith(prefix):
                die("%s is not inside its material's folder %s" % (rel_in, m["folder"]))
            entry = {"file": rel_in[len(prefix):], "role": role, "format": fmt}
            if res:
                entry["resolution"] = res
            entry["tier"] = "repo" if (fmt, res) == (repo_fmt, repo_res) else "local"
            if entry["tier"] == "repo" and not present(f):
                die("%s would be in the repo and the staging does not hold it "
                    "(nothing copied)" % rel_in)
            entry.update({"bytes": f["bytes"], "sha256": f.get("sha256"),
                          "md5": f.get("md5"), "url": f.get("url"),
                          "dimensions": [f.get("width"), f.get("height")],
                          "mode": f.get("channels"), "bits": f.get("bits_per_channel"),
                          "original": f.get("original_path"),
                          "note": f.get("name_note")})
            # What is not known stays out, rather than standing there as null.
            entry = {k: v for k, v in entry.items()
                     if v is not None and v != [None, None]}
            files.append(entry)
            if role != "preview":
                roles.add(role)
        if not any(e["tier"] == "repo" for e in files):
            die("%s has no %s %s variant to keep in the repo (nothing copied)"
                % (alias, repo_res, repo_fmt))

        # The normal convention: measured against the height map, never read
        # off a filename. Prefer a lossless file at the repo resolution, among
        # the ones the staging actually holds.
        stated = m.get("normal_convention") or "unknown"
        label = m.get("normal_label")
        normal = {"convention": stated}
        base = os.path.join(stage, *m["folder"].split("/"))

        def pick(role):
            cands = [e for e in files if e["role"] == role
                     and os.path.exists(os.path.join(base, *e["file"].split("/")))]
            cands.sort(key=lambda e: (e["format"] != "png", e.get("resolution") != repo_res))
            return cands[0] if cands else None
        nm, hm = pick("normal"), pick("height")
        if nm and hm:
            measured = mats.measure_normal(os.path.join(base, *nm["file"].split("/")),
                                           os.path.join(base, *hm["file"].split("/")))
            measured["from"] = "%s against %s" % (nm["file"], hm["file"])
            got = measured["convention"]
            if stated != "unknown" and got not in ("unknown", stated):
                die("%s: the staging says the normal map is %s, the height map says %s "
                    "(nothing copied) -- settle it before importing" % (alias, stated, got))
            if label and got not in ("unknown", label):
                die("%s: its provider labels the normal map %s, and measured against the "
                    "height map it is %s (nothing copied) -- one of the two is wrong, and "
                    "which is for a person to decide" % (alias, label, got))
            note = mats.normal_note(measured)
            if label:
                note += ("; the provider labels it %s too" % label if got == label else
                         "; the provider labels it %s, which the measurement neither "
                         "confirms nor contradicts" % label)
            normal = {"convention": stated if stated != "unknown" else got,
                      "measured": measured, "note": note}
        elif label:
            normal["note"] = ("not measured: no height map to measure it against; the "
                              "provider labels it %s" % label)

        src_meta = staged.get("source") or {}
        origin_rec = {"collection": coll, "source": origin,
                      "title": src_meta.get("title"), "archive": src_meta.get("archive"),
                      "archive_sha256": src_meta.get("sha256")}
        origin_rec.update(m.get("origin") or {})
        record = {
            "schema": mats.SCHEMA,
            "name": m.get("name") or alias,
            "workflow": "metal-rough" if "metallic" in roles or "arm" in roles else None,
            "color_space": {r: mats.ROLE_SPACE[r] for r in sorted(roles) if r in mats.ROLE_SPACE},
            "normal": normal,
            "scale_mm": m.get("scale_mm"),
            "origin": {k: v for k, v in origin_rec.items() if v is not None},
        }
        if m.get("left_out"):
            record["left_out"] = m["left_out"]
        record["files"] = files
        if m.get("review"):
            record["review"] = m["review"]
        unknown_roles = roles - set(mats.ROLE_SPACE)
        if unknown_roles:
            die("%s has maps whose role this store does not know: %s (nothing copied)"
                % (alias, ", ".join(sorted(unknown_roles))))
        plan.append((m, alias, folder_rel, record))

    # ---- say what will happen ----
    def tier_bytes(tier, declared=None):
        return sum(e["bytes"] for _, _, _, r in plan for e in r["files"]
                   if e["tier"] == tier
                   and (declared is None or bool(e.get("url") and not e.get("sha256")) == declared))
    rb, lb = tier_bytes("repo"), tier_bytes("local")
    lb_url = tier_bytes("local", declared=True)
    print("about to import %s into %s/%s/" % (gen.plural(len(plan), "material"),
                                             gen.MATERIALS_DIR, coll))
    for m, alias, _, r in plan:
        n = r["normal"]
        print("  %-16s normal %-8s %s" % (alias, n["convention"],
                                         "(%s)" % n["note"] if n.get("note") else ""))
        maps = sorted({e["role"] for e in r["files"] if e["role"] != "preview"})
        print("  %-16s maps   %s" % ("", " ".join(maps)))
        if m.get("tags"):
            print("  %-16s tags   %s" % ("", " ".join(m["tags"])))
        opens = [lo["key"] for lo in r.get("left_out", []) if lo.get("open")]
        if opens:
            print("  %-16s open?  %s -- left out until you decide (--map KEY=ROLE)"
                  % ("", " ".join(opens)))
    print("  repo:  %s %s, %s -- committed" % (repo_res, repo_fmt.upper(), gen.fmt_bytes(rb)))
    if lb - lb_url:
        print("  cache: %s, copied in now -- %s" % (gen.fmt_bytes(lb - lb_url), CACHE_DIR))
    if lb_url:
        local_vs = sorted({"%s %s" % (e["resolution"], e["format"].upper())
                           for _, _, _, r in plan for e in r["files"]
                           if e["tier"] == "local" and e.get("url") and not e.get("sha256")})
        print("  by URL: %s, %s -- declared by md5, downloaded only by `vdr fetch`"
              % (", ".join(local_vs), gen.fmt_bytes(lb_url)))
    print("  licence: %s" % license)
    if not confirm("import?", yes):
        print("cancelled")
        return 1

    created = []
    try:
        if terms_dst_rel:
            dst = os.path.join(ROOT, *terms_dst_rel.split("/"))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(os.path.join(stage, terms_file), dst)
            created.append(dst)
        for m, alias, folder_rel, record in plan:
            folder = os.path.join(ROOT, *folder_rel.split("/"))
            if os.path.exists(folder):
                shutil.rmtree(folder)
            os.makedirs(folder)
            created.append(folder)
            base = os.path.join(stage, *m["folder"].split("/"))
            cache_base = os.path.join(CACHE_DIR, *folder_rel.split("/"))
            for e in record["files"]:
                src = os.path.join(base, *e["file"].split("/"))
                if not os.path.exists(src):
                    continue                # declared by URL, fetched later
                dst = os.path.join(folder if e["tier"] == "repo" else cache_base,
                                   *e["file"].split("/"))
                ok, _ = copy_verified(src, dst, e["sha256"])
                if not ok:
                    die("%s changed while it was being copied" % src)
            with open(os.path.join(folder, mats.RECORD), "w", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps(record, indent=2, ensure_ascii=False) + "\n")

        def mutate(d):
            block = d.setdefault(gen.MATERIALS_KEY, {"description": "", "items": []})
            paths = {p[2] for p in plan}
            # A re-import replaces files, not what a person wrote about them:
            # the same contract `vdr add --force` had to learn.
            before = {i["path"]: i for i in block["items"] if i["path"] in paths}
            block["items"] = [i for i in block["items"] if i["path"] not in paths]
            for m, alias, folder_rel, record in plan:
                old = before.get(folder_rel, {})
                row = {"path": folder_rel,
                       "aliases": old.get("aliases") or [alias],
                       "title": old.get("title") or record["name"],
                       "description": old.get("description") or "TODO",
                       "tags": sorted(set(m.get("tags", [])) | {coll}
                                      | set(old.get("tags", []))),
                       "license": license}
                if old.get("notes"):
                    row["notes"] = old["notes"]
                if terms_dst_rel:
                    row["license_file"] = terms_dst_rel
                block["items"].append(row)
            block["items"].sort(key=lambda i: i["path"])

        write_manifest(mutate, quiet=True)
    except SystemExit:
        for p in reversed(created):
            if os.path.isdir(p):
                shutil.rmtree(p, ignore_errors=True)
            else:
                _drop(p)
        raise
    where = ["%s in the repo" % gen.fmt_bytes(rb)]
    if lb - lb_url:
        where.append("%s in the cache" % gen.fmt_bytes(lb - lb_url))
    if lb_url:
        where.append("%s declared by URL" % gen.fmt_bytes(lb_url))
    print("imported %s; %s" % (gen.plural(len(plan), "material"), ", ".join(where)))
    todo = [i for i in material_items(load()) if i["path"] in {p[2] for p in plan}
            and i.get("description") == "TODO"]
    # Not a single `vdr add`, so `vdr commit` will not write the message itself.
    commit = '`vdr sync` and `vdr commit -m "..." --push`'
    if todo:
        print("\nnow write %s in manifest.json (currently TODO), then %s"
              % ("its description" if len(todo) == 1 else "their descriptions", commit))
    else:
        print("\nthen %s" % commit)
    return 0


def _polyhaven_summary(materials, repo):
    """What a Poly Haven import would do, without downloading anything."""
    for m in materials:
        o = m["origin"]
        scale = (" x ".join(str(x) for x in m["scale_mm"]) + " mm") if m.get("scale_mm") else "scale not given"
        print("%s  <-  %s" % (m["alias"], o["page"]))
        print("  name      %s, %s" % (m["name"], scale))
        print("  tags      %s" % " ".join(m["tags"]))
        print("  maps      %s" % " ".join(sorted(m["variants"][0]["maps"])))
        for lo in m.get("left_out", []):
            print("  %-9s %s -- %s" % ("open?" if lo.get("open") else "left out", lo["key"],
                                       "meaning not settled" if lo.get("open") else lo["why"]))
        for n, v in enumerate(m["variants"]):
            size = sum(e["bytes"] for e in v["maps"].values())
            print("  %-9s %s %s, %s -- %s"
                  % ("repo" if n == 0 else "by URL", v["resolution"], v["format"].upper(),
                     gen.fmt_bytes(size),
                     "downloaded now and committed" if n == 0 else
                     "declared by md5, downloaded only by `vdr fetch`"))
        print()
    if any(lo.get("open") for m in materials for lo in m.get("left_out", [])):
        print("an open? map is left out until you decide: --map KEY=ROLE imports it, "
              "--map KEY=- leaves it out for good")
        print()


def cmd_polyhaven(args):
    """Import textures from Poly Haven by id.

    The repo variant is downloaded, checked against the md5 Poly Haven
    publishes, measured, and committed. Every --local variant is declared by
    URL, size and md5 and downloaded only when `vdr fetch` asks for it. The
    import itself is `vdr material`'s: same checks, same normal measurement,
    same refusal to guess.
    """
    import tempfile
    import polyhaven as ph
    roles = set(mats.ROLE_SPACE) - {"preview"}
    try:
        repo = ph.parse_variants(args.repo, "--repo")
        local = ph.parse_variants(args.local, "--local")
        mapping = ph.parse_map(args.map, roles)
    except ph.Error as exc:
        die(str(exc))
    if len(repo) != 1:
        die("--repo names one variant, format:resolution -- e.g. jpg:2k")
    if args.alias and len(args.ids) > 1:
        die("--alias names one material, so it takes one id")
    doc = load()

    materials, downloads = [], []
    for aid in args.ids:
        alias = normalize_alias(args.alias or kebab(aid), " (nothing downloaded)")
        if by_alias(doc, alias) or resolve_pack(doc, alias) or source_by_alias(doc, alias):
            die("alias %r is taken (nothing downloaded) -- pass --alias" % alias)
        if resolve_material(doc, alias) and not args.force and not args.dry_run:
            die("%s is already a material (nothing downloaded) -- pass --force to "
                "re-import it" % alias)
        try:
            info, files = ph.asset(aid)
            m, dl = ph.stage_entry(aid, alias, info, files, repo[0], local, mapping, kebab)
        except ph.Error as exc:
            die(str(exc) + " (nothing downloaded)")
        materials.append(m)
        downloads.extend(dl)
    staged = {"purpose": "Built from api.polyhaven.com by `vdr polyhaven`.",
              "source": {}, "materials": materials}

    if args.dry_run:
        _polyhaven_summary(materials, repo[0])
        print("licence: %s" % ph.LICENSE)
        return 0

    os.makedirs(CACHE_DIR, exist_ok=True)
    stage = tempfile.mkdtemp(prefix=".polyhaven-", dir=CACHE_DIR)
    try:
        print("downloading the %s %s variant: %s, %s"
              % (repo[0][1], repo[0][0].upper(), gen.plural(len(downloads), "map"),
                 gen.fmt_bytes(sum(e["bytes"] for e in downloads))))
        for e in downloads:
            dst = os.path.join(stage, *e["path"].split("/"))
            print("  %s" % e["path"])
            e["sha256"], _ = download(e["url"], dst, expect_md5=e["md5"],
                                      expect_bytes=e["bytes"])
            (e["width"], e["height"]), e["channels"], e["bits_per_channel"] = _image_facts(dst)
        return import_staged(stage, staged, repo[0], args.collection, ph.LICENSE,
                             force=args.force, yes=args.yes)
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def cmd_materials(args):
    doc = load()
    ms = material_items(doc)
    if not ms:
        print("no materials")
        return 0
    for m in ms:
        rec = material_record(m)
        print("%s  (%s)" % (gen.alias_or_name(m), m.get("title", "")))
        print("  at       %s" % m["path"])
        print("  maps     %s" % " ".join(m.get("maps", [])))
        print("  normal   %s" % ((rec.get("normal") or {}).get("note")
                                 or m.get("normal", "-")))
        for fmt, res, tier, files in mats.variants(rec):
            have = material_presence(m, files)
            state = ("repo" if tier == "repo" else
                     "cached" if have == len(files) else
                     "not cached" if not have else "%d/%d cached" % (have, len(files)))
            print("  %-4s %-4s %9s  %s" % (res, fmt.upper(),
                                          gen.fmt_bytes(sum(f["bytes"] for f in files)), state))
        print()
    return 0


def pack_ref(doc, ref):
    """`pack`, `pack:section` or `pack:path` -> (pack, path) -- (None, None) if not a pack.

    The part after the colon is a section, or any folder or file below the
    section root -- `vdr ls` shows folders like AnimalPack/Bear/Polar, and a
    folder you can see is one you should be able to copy. Matched without
    regard to case, since the names are a vendor's on a case-insensitive disk,
    and returned in the vendor's own spelling.
    """
    name, sep, inside = ref.partition(":")
    pack = resolve_pack(doc, name)
    if pack is None:
        return None, None
    inside = inside.strip().replace("\\", "/").strip("/")
    if not sep or not inside:
        return pack, None
    want = inside.lower()
    for s in (pack.get("sections") or {}):
        if s.lower() == want:
            return pack, s
    import packtags
    known = {}
    for r in packtags.records(pack):
        known.setdefault(r["rel"].lower(), r["rel"])
        for f in packtags.chain(r["rel"])[1:]:
            known.setdefault(f.lower(), f)
    if want in known:
        return pack, known[want]
    die("%s has no section, folder or file %r. Sections: %s -- `vdr ls %s` shows the rest"
        % (gen.alias_or_name(pack), inside,
           ", ".join(sorted(pack.get("sections") or {})), gen.alias_or_name(pack)))


def copy_pack(doc, pack, section, dest, yes, force, exclude=None):
    """Copy a pack, or one of its sections, keeping the tree inside it.

    Flattening is not an option: `idle.png` occurs nineteen times across these
    bundles, so the folders inside a section are what keeps its sprites apart.
    """
    parts = [pack["path"]]
    if section:
        parts += [p for p in (pack.get("section_root") or "", section) if p]
    src = os.path.join(ROOT, *[seg for p in parts for seg in p.split("/") if seg])
    if not os.path.exists(src):
        die("not in the store: " + "/".join(parts))

    label = "%s:%s" % (gen.alias_or_name(pack), section) if section \
        else gen.alias_or_name(pack)
    if section is None:
        n = pack.get("sprites")
    else:
        # A section's count is in the manifest; a deeper folder's is not.
        import packtags
        n = sum(1 for r in packtags.records(pack)
                if r["rel"] == section or r["rel"].startswith(section + "/"))

    if not os.path.isdir(dest):
        die("the destination has to be a folder that exists: " + dest)
    dst = os.path.join(dest, os.path.basename(src))
    if os.path.exists(dst) and not force:
        die("%s already exists -- pass --force to replace it" % dst)

    if os.path.isfile(src):
        print("%s  ->  %s" % (label, dst))
        if not confirm("copy?", yes):
            print("cancelled")
            return 1
        shutil.copy2(src, dst)
        print("copied 1 file into %s" % dest)
        return 0

    print("%s  ->  %s" % (label, dst))
    print("  %s, keeping the folders inside" % gen.plural(n or 0, "sprite"))

    ignore = None
    if exclude:
        # Matched against each entry's own name at every level, so a pattern
        # drops a folder wherever it sits -- the parts of a bundle worth
        # leaving behind are rarely a whole top-level section.
        skipped = []

        def ignore(dirpath, names):
            out = {n for n in names
                   if any(fnmatch.fnmatch(n.lower(), p.lower()) for p in exclude)}
            for n in sorted(out):
                skipped.append(rel(os.path.relpath(os.path.join(dirpath, n), src)))
            return out

        print("  excluding %s" % ", ".join(exclude))

    if not confirm("copy?", yes):
        print("cancelled")
        return 1
    sys.stdout.flush()
    if os.path.exists(dst) and force:
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=ignore)
    written = sum(len(f) for _, _, f in os.walk(dst))
    print("copied %s into %s" % (gen.plural(written, "file"), dst))
    if exclude and skipped:
        shown = ", ".join(skipped[:8])
        more = len(skipped) - 8
        print("  left behind: %s%s" % (shown, ", and %d more" % more if more > 0 else ""))
    return 0


def cmd_questions(args):
    """Every open question, grouped, for answering in one sitting.

    Nothing ambiguous was resolved by guessing: each of these is a tag left off
    or a word kept as the vendor wrote it, until the owner decides. An answer
    goes where it applies everywhere -- vocabulary.json for a word, the pack's
    tags.json for a folder -- so the same question is never asked twice.
    """
    import packtags
    doc = load()
    q = packtags.questions(doc)
    total = sum(len(v) for v in q.values())
    if not total:
        print("no open questions")
    groups = (
        ("vocabulary", "Words", "answer in packs/vocabulary.json"),
        ("unknown", "Words with no decision yet", "add them to packs/vocabulary.json"),
        ("layout", "Sheets whose cut the dimensions do not settle", "set \"layout\" on the folder in that pack's tags.json"),
        ("decided", "Folders", "answer in that pack's tags.json"),
    )
    for key, title, how in groups:
        items = q[key]
        if not items:
            continue
        if args.kind and args.kind != key:
            continue
        print("%s  (%d)  -- %s" % (title, len(items), how))
        for it in items:
            where = it.get("token") or "%s:%s" % (it.get("pack", "?"), it.get("folder") or it.get("at", "?"))
            print("  %s" % where)
            print("      %s" % it["ask"])
            if it.get("candidates"):
                print("      options:  %s" % " | ".join(it["candidates"]))
            if it.get("evidence"):
                print("      evidence: %s" % it["evidence"])
            if it.get("meanwhile"):
                print("      meanwhile %s" % it["meanwhile"])
        print()
    for pack in gen.pack_items_of(doc):
        if pack.get("leaf_folders"):
            print("%-14s %d of %d folders fully tagged"
                  % (gen.alias_or_name(pack), pack["tagged_folders"], pack["leaf_folders"]))
    # A normal map whose convention the height map did not settle: lit inside
    # out if guessed wrong, so it stays `unknown` until someone looks.
    open_mats = [m for m in material_items(doc)
                 if "normal" in m.get("maps", []) and m.get("normal") == "unknown"]
    if open_mats and args.kind in (None, "material"):
        print()
        print("Materials whose normal convention is not settled  (%d)  -- set "
              "normal.convention in their material.json" % len(open_mats))
        for m in open_mats:
            note = (material_record(m).get("normal") or {}).get("note") or ""
            print("  %s" % gen.alias_or_name(m))
            print("      OpenGL (Y+) or DirectX (Y-)?%s" % ("  " + note if note else ""))
        total += len(open_mats)
    # A provider's map whose meaning is not settled was left out rather than
    # given a role by guesswork; it stays listed until someone decides.
    open_maps = [(m, lo) for m in material_items(doc)
                 for lo in (material_record(m).get("left_out") or []) if lo.get("open")]
    if open_maps and args.kind in (None, "material"):
        print()
        print("Provider maps left out because their meaning is not settled  (%d)  -- "
              "re-import with --map KEY=ROLE, or KEY=- to drop one for good" % len(open_maps))
        for m, lo in open_maps:
            o = material_record(m).get("origin") or {}
            print("  %s: %s" % (gen.alias_or_name(m), lo["key"]))
            print("      what is it for?  %s" % (o.get("page") or ""))
        total += len(open_maps)
    return 1 if (total and args.check) else 0


def cmd_packs(args):
    doc = load()
    packs = gen.pack_items_of(doc)
    if not packs:
        print("no packs")
        return 0
    for p in packs:
        print("%s  (%s sprites, %s)"
              % (gen.alias_or_name(p), p.get("sprites", "?"),
                 gen.fmt_bytes(p.get("bytes", 0))))
        print("  at       %s" % p["path"])
        print("  formats  %s" % "  ".join("%s %d" % kv for kv in
                                          sorted((p.get("by_format") or {}).items())))
        moving = p.get("animated_total")
        if moving:
            print("  animated %d of %s -- %d with a checked cut%s"
                  % (moving, p.get("sprites", "?"), p.get("cuts_checked") or 0,
                     ", %d more undecided" % p["sheet_doubts"] if p.get("sheet_doubts") else ""))
        else:
            print("  animated none")
        if p.get("leaf_folders"):
            print("  tagged   %d of %d folders" % (p["tagged_folders"], p["leaf_folders"]))
        print("  licence  %s" % (p.get("license") or "NOT RECORDED"))
        secs = p.get("sections") or []
        if secs:
            print("  sections %s" % ("  ".join(secs) if args.sections
                                     else gen.plural(len(secs), "section")))
        if args.animated and moving:
            for path, n, fmt in animated_sprites(p):
                print("    %4d frames  %-8s %s" % (n, fmt, path))
        print()
    return 0


def pack_inventory(pack):
    """The pack's own index, read on demand -- per-sprite rows never enter the
    manifest, that being the point of holding a pack whole."""
    inv_rel = pack.get("inventory")
    if not inv_rel:
        return {}
    try:
        with open(os.path.join(ROOT, inv_rel.replace("/", os.sep)),
                  encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError) as exc:
        print("vdr: cannot read %s: %s" % (inv_rel, exc), file=sys.stderr)
        return {}


def glob_re(pattern):
    """The shell's rules: `*` stays inside one folder, `**` crosses any number.

    fnmatch lets `*` run across slashes, so `Bear/*.png` would also catch
    everything under Bear's subfolders -- which is what `**` is for. Case is
    ignored: these are a vendor's names on a case-insensitive filesystem.
    """
    import re
    out, i = [], 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif pattern[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pattern[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    return re.compile("^" + "".join(out) + "$", re.IGNORECASE)


def cmd_ls(args):
    """What is inside the packs, by folder, glob, and tag -- and copy what you see.

    One selection language for looking and for pulling: whatever `vdr ls` lists,
    `--copy-to` copies, tree intact. The filter runs on the full tag set --
    path words, measured animation and size, and what tags.json decided.
    """
    import packtags
    doc = load()
    target, selector = args.target or "", args.selector
    if looks_like_tags(target) and selector is None:
        target, selector = "", target
    name, sep, pattern = target.partition(":")
    pack = resolve_pack(doc, name) if name else None
    if pack is not None:
        packs = [pack]
    elif sep:
        die("no pack %r -- there are: %s"
            % (name, ", ".join(gen.alias_or_name(p) for p in gen.pack_items_of(doc))))
    else:
        # No pack named: the whole target is a pattern, searched in every pack.
        packs, pattern = gen.pack_items_of(doc), target
    pattern = pattern.strip().replace("\\", "/").strip("/")
    wild = any(c in pattern for c in "*?")
    want = set(parse_tag_list(selector)) if selector else set()

    picked = []
    for p in packs:
        root = p.get("section_root") or ""
        pat = pattern
        # Accept a path typed with the vendor's wrapper folder too.
        if root and pat.lower().startswith(root.lower() + "/"):
            pat = pat[len(root) + 1:]
        rx = glob_re(pat) if wild else None
        for r in packtags.records(p):
            rel_ = r["rel"]
            if wild:
                if not rx.match(rel_):
                    continue
            elif pat and not (rel_.lower() == pat.lower()
                              or rel_.lower().startswith(pat.lower() + "/")):
                continue
            if want and not ((want & r["tags"]) if args.any else want <= r["tags"]):
                continue
            picked.append((p, r))

    if not picked:
        print("nothing matches %r%s" % (target or "*", " with %s" % selector if selector else ""),
              file=sys.stderr)
        return 1

    if args.tags:
        return _tag_summary(picked)

    if args.copy_to:
        return _copy_picked(picked, args.copy_to, args.yes, args.force)

    if args.abs:
        for p, r in picked:
            print(os.path.join(ROOT, *p["path"].split("/"), *r["full"].split("/")))
        return 0

    if args.dirs:
        counts = {}
        for p, r in picked:
            key = (gen.alias_or_name(p), packtags.parent(r["rel"]) or ".")
            counts[key] = counts.get(key, 0) + 1
        for (pk, d), n in sorted(counts.items(), key=lambda kv: (kv[0][0], kv[0][1].lower())):
            print("  %-14s %-56s %d" % (pk, d, n))
        print("%s in total" % gen.plural(len(picked), "sprite"))
        return 0

    last = None
    for p, r in sorted(picked, key=lambda pr: (gen.alias_or_name(pr[0]), pr[1]["rel"].lower())):
        pk = gen.alias_or_name(p)
        if pk != last:
            if last is not None:
                print()
            n = sum(1 for q, _ in picked if q is p)
            print("%s  (%s)" % (pk, gen.plural(n, "match", "matches")))
            last = pk
        s_ = r["sprite"]
        lay = r["layout"]
        if lay and lay["kind"] == "grid":
            motion = "grid %dx%d, %d frames of %dx%d" % (*lay["grid"], lay["frames"], *lay["frame"])
        elif lay:
            motion = "strip, %d frames of %dx%d" % (lay["frames"], *lay["frame"])
        elif (s_.get("frames") or 1) > 1:
            motion = "%d frames" % s_["frames"]
        elif "spritesheet" in r["tags"]:
            motion = "sheet, cut not verified"
        elif r["layout_doubt"]:
            motion = "animation?  (undecided)"
        else:
            motion = ""
        print("  %-58s %-9s %s" % (r["rel"], "%sx%s" % (s_.get("width"), s_.get("height")),
                                   motion))
        if args.show_tags:
            print("      %s" % " ".join(sorted(r["tags"])))
    print()
    print("%s in total" % gen.plural(len(picked), "sprite"))
    return 0


def _tag_summary(picked):
    """The tags present in a selection, counted and grouped.

    Filtering by tag is only useful if you can see which tags exist, and in
    what proportion -- `[cat]` narrows 1031 sprites to 313, and the summary of
    those 313 says which further tags would narrow them again. Grouped by what
    a tag says, so the kinds and views are not lost among three hundred words.
    """
    import packtags
    v = packtags.vocab()
    groups = (
        ("kind", set(v["semantic"]["kind"])),
        ("view", set(v["semantic"]["view"])),
        ("motion", set(v["motion"]) - {"animated"}),
        ("shape", {"animated", "strip", "spritesheet"}
         | {t for t in v.get("measured", []) if t.startswith("size-")}),
    )
    counts = {}
    for _, r in picked:
        for t in r["tags"]:
            counts[t] = counts.get(t, 0) + 1

    def row(name, items):
        if not items:
            return
        cells = ["%s %d" % (t, n) for t, n in items]
        line, out = "", []
        for c in cells:
            if line and len(line) + len(c) + 2 > 92:
                out.append(line)
                line = c
            else:
                line = c if not line else line + "  " + c
        out.append(line)
        print("%-8s %s" % (name, out[0]))
        for more in out[1:]:
            print("%-8s %s" % ("", more))

    shown = set()
    for name, members in groups:
        items = sorted(((t, n) for t, n in counts.items() if t in members),
                       key=lambda tn: (-tn[1], tn[0]))
        shown |= {t for t, _ in items}
        row(name, items)
    rest = sorted(((t, n) for t, n in counts.items() if t not in shown),
                  key=lambda tn: (-tn[1], tn[0]))
    row("subject", rest)
    print()
    print("%s across %s" % (gen.plural(len(counts), "tag"), gen.plural(len(picked), "sprite")))
    return 0


def _copy_picked(picked, dest, yes, force):
    """Copy a selection out, keeping each file's path below its section root.

    The folders are what keep nineteen `idle.png` apart, so they come along. A
    selection that spans packs lands one folder per pack.
    """
    if not os.path.isdir(dest):
        die("the destination has to be a folder that exists: " + dest)
    packs_ = {id(p) for p, _ in picked}
    plan = []
    for p, r in picked:
        src = os.path.join(ROOT, *p["path"].split("/"), *r["full"].split("/"))
        sub = [gen.alias_or_name(p)] if len(packs_) > 1 else []
        dst = os.path.join(dest, *sub, *r["rel"].split("/"))
        plan.append((src, dst))
    clash = [d for _, d in plan if os.path.exists(d)]
    if clash and not force:
        die("%s already exist in %s, e.g. %s -- pass --force to overwrite"
            % (gen.plural(len(clash), "file"), dest, clash[0]))
    print("about to copy %s into %s, keeping their folders"
          % (gen.plural(len(plan), "sprite"), dest))
    if not confirm("copy?", yes):
        print("cancelled")
        return 1
    for src, dst in plan:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
    print("copied %s" % gen.plural(len(plan), "file"))
    return 0


def animated_sprites(pack):
    """(path, frames, format) for the moving ones, read from the pack's index.

    Per-sprite rows stay out of the manifest -- that is the point of holding a
    pack whole -- so this reads the inventory the pack carries, on demand.
    """
    inv_rel = pack.get("inventory")
    if not inv_rel:
        return []
    try:
        with open(os.path.join(ROOT, inv_rel.replace("/", os.sep)),
                  encoding="utf-8") as fh:
            inv = json.load(fh)
    except (OSError, ValueError) as exc:
        print("vdr: cannot read %s: %s" % (inv_rel, exc), file=sys.stderr)
        return []
    rows = [(s.get("path", "?"), s.get("frames") or 1, s.get("format", "?"))
            for s in inv.get("sprites", []) if (s.get("frames") or 1) > 1]
    return sorted(rows, key=lambda r: (-r[1], r[0]))


def cmd_fetch(args):
    doc = load()
    if args.all:
        # Sources first: a material's local tier may come out of an archive
        # that is itself a source.
        targets = sources(doc) + material_items(doc)
        if not targets:
            print("no sources or materials declared")
            return 0
    elif not args.alias:
        die("which source or material? pass an alias, or --all")
    else:
        targets = []
        for a in args.alias:
            item = require_any(doc, a)
            if not (is_source(item) or is_material(item)):
                die("%s is a file in the store, not a source -- `vdr get %s` has it "
                    "already" % (a, a))
            targets.append(item)
    if args.from_ and len(targets) > 1 and any(is_source(t) for t in targets):
        die("--from names one file, so it fills one source at a time")

    worst = 0
    for item in targets:
        if is_material(item):
            rc = fetch_material(doc, item, args.from_, args.force, args.verify,
                                args.res, args.format, lenient=args.all)
        elif args.from_:
            rc = fetch_from(item, args.from_, args.force)
        else:
            rc = fetch_one(item, args.force, args.verify)
        worst = max(worst, rc)
    return worst


def _claim_aliases(doc, names, force, nothing):
    """Normalise and check aliases for a new source. Returns (aliases, seen)."""
    aliases, seen = [], set()
    for a in names:
        a = normalize_alias(a, nothing)
        if a in seen:
            die("alias %r given twice%s" % (a, nothing))
        seen.add(a)
        owner = by_alias(doc, a) or resolve_material(doc, a) or resolve_pack(doc, a)
        if owner:
            die("alias %r already points at %s%s" % (a, owner["path"], nothing))
        other = source_by_alias(doc, a)
        if other is not None and not force:
            die("alias %r is already the source %s -- pass --force to replace "
                "it%s" % (a, gen.source_name(other), nothing))
        aliases.append(a)
    return aliases, seen


def _source_local(args):
    """Hold a file with no URL in the cache, declared by its hash.

    This is the large file that exists nowhere else: a purchase, an export of
    your own, an archive whose download page is gone. The repo carries its
    sha256 and size; the bytes live in the cache, on this machine only, until
    someone carries them to another one with `vdr fetch <alias> --from`.
    """
    doc = load()
    filename = os.path.basename(args.url)
    name = args.name or kebab(os.path.splitext(filename)[0])
    aliases, seen = _claim_aliases(doc, [name] + (args.alias or []), args.force,
                                   " (nothing copied)")
    fetch = {"local": True, "filename": filename, "sha256": None, "bytes": None}
    for key in ("version", "license", "extract"):
        if getattr(args, key):
            fetch[key] = getattr(args, key)
    row = {"aliases": aliases, "title": name, "description": "TODO",
           "tags": parse_tag_list(args.tags) if args.tags else [], "fetch": fetch}
    dst = cache_path(row)
    print("%s  <-  %s  (local only)" % (gen.source_name(row), args.url))
    sys.stdout.flush()
    ok, sha = copy_verified(args.url, dst)
    fetch["sha256"], fetch["bytes"] = sha, os.path.getsize(dst)
    print("  %s  sha256 %s" % (gen.fmt_bytes(fetch["bytes"]), sha[:12]))

    def mutate(d):
        block = d.setdefault(gen.SOURCES_KEY, {"description": "", "items": []})
        block["items"] = [i for i in block["items"]
                          if not (set(i.get("aliases", [])) & seen)]
        block["items"].append(row)
        block["items"].sort(key=gen.source_name)

    try:
        write_manifest(mutate, quiet=True)
    except SystemExit:
        _drop(dst)
        prune_empty(dst)
        raise
    print("tracked local source %s" % gen.source_name(row))
    print("  cache   %s" % dst)
    print("  this file has no URL: it exists on this machine only. Keep the "
          "original somewhere safe -- git is not backing it up.")
    print("\nnow write its description in manifest.json (currently TODO)")
    return 0


def cmd_source(args):
    if "://" not in args.url:
        if os.path.isfile(args.url):
            return _source_local(args)
        die("that is neither a URL nor a file -- `vdr add` is the one for "
            "small files that belong in the repo")
    doc = load()

    filename = url_filename(args.url)
    name = args.name or kebab(os.path.splitext(filename)[0])
    if not args.name:
        print("vdr: no name given, taking %r from the URL -- pass one if it "
              "should not carry a version" % name, file=sys.stderr)

    aliases, seen = _claim_aliases(doc, [name] + (args.alias or []), args.force,
                                   " (nothing downloaded)")

    fetch = {"url": args.url, "filename": filename, "sha256": None, "bytes": None}
    for key in ("version", "license", "extract"):
        if getattr(args, key):
            fetch[key] = getattr(args, key)
    row = {"aliases": aliases, "title": name, "description": "TODO",
           "tags": parse_tag_list(args.tags) if args.tags else [], "fetch": fetch}

    if args.no_fetch:
        print("registering without downloading -- `vdr fetch %s` will record "
              "the hash on its first run" % gen.source_name(row))
    else:
        print("%s  <-  %s" % (gen.source_name(row), args.url))
        sha, size = download(args.url, cache_path(row))
        fetch["sha256"], fetch["bytes"] = sha, size
        print("  %s  sha256 %s" % (gen.fmt_bytes(size), sha[:12]))

    def mutate(d):
        block = d.setdefault(gen.SOURCES_KEY, {"description": "", "items": []})
        block["items"] = [i for i in block["items"]
                          if not (set(i.get("aliases", [])) & seen)]
        block["items"].append(row)
        block["items"].sort(key=gen.source_name)

    write_manifest(mutate, quiet=True)

    print("tracked source %s" % gen.source_name(row))
    print("  aliases %s" % " ".join(aliases))
    print("  tags    %s" % (" ".join(row["tags"]) or "-"))
    print("  cache   %s" % cache_path(row))
    print("\nnow write its description in manifest.json (currently TODO)")
    if args.commit or args.push:
        print("committing with the description still TODO")
        return do_commit(None, args.yes, args.push)
    print("then `vdr commit --push`")
    return 0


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

    p = sub.add_parser("sets", help="files that came from one source and belong together")
    p.add_argument("--members", action="store_true", help="list every file")
    p.set_defaults(fn=cmd_sets)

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
    p.add_argument("--commit", action="store_true", help="commit the add when it succeeds")
    p.add_argument("--push", action="store_true", help="and push it (implies --commit)")
    p.add_argument("--yes", action="store_true", help="do not ask before committing")
    p.set_defaults(fn=cmd_add)

    p = sub.add_parser("addset", help="register a folder of generated files as one set")
    p.add_argument("folder")
    p.add_argument("type", choices=sorted(TYPE_CATEGORY))
    p.add_argument("tags", nargs="?", help="[tag1,tag2] shared by the whole set")
    p.add_argument("--description", required=True,
                   help="one description for the set; each row carries its own "
                        "filename and shape")
    p.add_argument("--glob", action="append",
                   help="which files to take, repeatable (default: all)")
    p.add_argument("--name-tags", action="store_true",
                   help="also tag each file by its name segments, numbers aside")
    p.add_argument("--generated-by",
                   help="store path of the script that produced these; records "
                        "derivation=generated and skips the raw/ copies")
    p.add_argument("--category", help="override the folder the type maps to")
    p.add_argument("--no-auto-tags", action="store_true")
    p.add_argument("--force", action="store_true", help="replace existing files")
    p.add_argument("--yes", action="store_true")
    p.set_defaults(fn=cmd_addset)

    p = sub.add_parser("del", help="delete the curated file, keep its raw original")
    p.add_argument("alias")
    p.add_argument("--yes", action="store_true")
    p.set_defaults(fn=cmd_del)

    p = sub.add_parser("purge", help="delete the curated file and its raw original")
    p.add_argument("alias")
    p.add_argument("--yes", action="store_true")
    p.set_defaults(fn=cmd_purge)

    p = sub.add_parser("cp", help="copy an asset, a tagged set, or a pack section into a project")
    p.add_argument("alias", help="an alias, [tag1,tag2], or pack:section")
    p.add_argument("dest")
    p.add_argument("--src", action="store_true", help="copy the raw original instead")
    p.add_argument("--any", action="store_true", help="match any tag, not all")
    p.add_argument("--force", action="store_true", help="replace an existing destination folder")
    p.add_argument("--yes", action="store_true", help="do not ask before a pack copy")
    p.add_argument("--exclude", action="append", metavar="PATTERN",
                   help="skip any file or folder whose name matches, at any "
                        "depth; repeatable (pack copies only)")
    p.add_argument("--res", help="material variant resolution, e.g. 4k (default: the repo one)")
    p.add_argument("--format", help="material variant format, e.g. png")
    p.set_defaults(fn=cmd_cp)

    p = sub.add_parser("sync", help="rebuild the manifests")
    p.add_argument("--check", action="store_true", help="verify without writing")
    p.add_argument("--strict", action="store_true",
                   help="exit 1 on a layout warning too, for a pre-flight check")
    p.set_defaults(fn=cmd_sync)

    p = sub.add_parser("status", help="pending changes and unpushed commits")
    p.add_argument("--check", action="store_true",
                   help="exit 1 if anything is uncommitted or unpushed")
    p.set_defaults(fn=cmd_status)

    p = sub.add_parser("commit", help="stage and commit the store, optionally pushing")
    p.add_argument("-m", "--message",
                   help="the message (written for you after a plain `vdr add`)")
    p.add_argument("--push", action="store_true", help="push once committed")
    p.add_argument("--yes", action="store_true", help="do not ask first")
    p.set_defaults(fn=cmd_commit)

    p = sub.add_parser("source", help="track a large file by URL, or hold a local one, "
                                      "instead of storing it")
    p.add_argument("url", help="a URL, or a file with no URL to hold in the cache "
                               "(local only: it exists where it was added)")
    p.add_argument("name", nargs="?", help="the alias (default: the URL's filename)")
    p.add_argument("tags", nargs="?", help="[tag1,tag2]")
    p.add_argument("--alias", action="append", help="extra alias, repeatable")
    p.add_argument("--version", help="what release this is")
    p.add_argument("--license", help="the terms it comes under")
    p.add_argument("--extract", help="note on the archive's internal layout")
    p.add_argument("--no-fetch", action="store_true",
                   help="register without downloading (no hash until first fetch)")
    p.add_argument("--force", action="store_true", help="replace an existing source")
    p.add_argument("--commit", action="store_true", help="commit when it succeeds")
    p.add_argument("--push", action="store_true", help="and push it (implies --commit)")
    p.add_argument("--yes", action="store_true", help="do not ask before committing")
    p.set_defaults(fn=cmd_source)

    p = sub.add_parser("pack", help="bring a third-party bundle in whole, as one entry")
    p.add_argument("folder", help="the pack folder, which must carry an inventory.json")
    p.add_argument("alias", help="what to call it here; the vendor's folder name is not one")
    p.add_argument("tags", nargs="?", help="[tag1,tag2]")
    p.add_argument("--license", required=True,
                   help="the terms. Required, and 'unknown' is a valid answer -- "
                        "what is not allowed is leaving it unsaid")
    p.add_argument("--license-file", help="store path of the licence text, if there is one")
    p.add_argument("--force", action="store_true", help="replace an existing pack")
    p.add_argument("--yes", action="store_true")
    p.set_defaults(fn=cmd_pack)

    p = sub.add_parser("material", help="import PBR materials from a staging folder")
    p.add_argument("folder", help="the staging folder, which must carry an import.json")
    p.add_argument("--collection", required=True,
                   help="where they came from; they land in materials/<collection>/")
    p.add_argument("--repo", default="jpg:2k",
                   help="the variant committed to git, format:resolution (default jpg:2k); "
                        "every other file is held in the cache")
    p.add_argument("--license", required=True,
                   help="the terms. Required; 'unknown' is a valid answer")
    p.add_argument("--terms-file", help="file in the staging folder holding the terms, "
                                        "kept in the collection folder")
    p.add_argument("--origin", help="the source alias of the archive they came out of")
    p.add_argument("--force", action="store_true", help="re-import over existing ones")
    p.add_argument("--yes", action="store_true")
    p.set_defaults(fn=cmd_material)

    p = sub.add_parser("polyhaven", help="import Poly Haven textures by id: the repo "
                                         "variant downloaded, the rest declared by URL")
    p.add_argument("ids", nargs="+", metavar="id",
                   help="the asset id, the end of its page address: polyhaven.com/a/<id>")
    p.add_argument("--alias", help="for one id: the alias (default: the id in kebab-case)")
    p.add_argument("--collection", default="polyhaven",
                   help="lands in materials/<collection>/ (default polyhaven)")
    p.add_argument("--repo", default="jpg:2k",
                   help="the variant downloaded now and committed (default jpg:2k)")
    p.add_argument("--local", default="4k",
                   help="variants declared by URL for `vdr fetch`, e.g. 4k (JPG and PNG), "
                        "png:8k, 1k,4k, or none (default 4k)")
    p.add_argument("--map", action="append", metavar="KEY=ROLE",
                   help="map a Poly Haven key this store does not know, e.g. Mask=opacity, "
                        "or leave one out with KEY=-; repeatable")
    p.add_argument("--dry-run", action="store_true",
                   help="show what would be imported and how big, and download nothing")
    p.add_argument("--force", action="store_true", help="re-import over an existing one")
    p.add_argument("--yes", action="store_true")
    p.set_defaults(fn=cmd_polyhaven)

    p = sub.add_parser("materials", help="the PBR materials, their variants and what is cached")
    p.set_defaults(fn=cmd_materials)

    p = sub.add_parser("questions", help="every open tagging question, for the owner to decide")
    p.add_argument("--kind", choices=["vocabulary", "unknown", "layout", "decided", "material"])
    p.add_argument("--check", action="store_true", help="exit 1 while any are open")
    p.set_defaults(fn=cmd_questions)

    p = sub.add_parser("ls", help="what is inside the packs, by folder, glob or tag")
    p.add_argument("target", nargs="?",
                   help="pack, pack:folder, pack:glob, a glob across every pack, or "
                        "[tag,tag]. `*` stays in one folder, `**` crosses any number")
    p.add_argument("selector", nargs="?", help="[tag,tag] to filter the target by")
    p.add_argument("--any", action="store_true", help="match any tag, not all")
    p.add_argument("--show-tags", action="store_true", help="print each sprite's tags")
    p.add_argument("--abs", action="store_true", help="absolute paths only, for piping")
    p.add_argument("--dirs", action="store_true", help="count matches per folder instead")
    p.add_argument("--tags", action="store_true",
                   help="list the tags in the selection, counted, instead of the sprites")
    p.add_argument("--copy-to", metavar="DIR", help="copy the selection, folders kept")
    p.add_argument("--force", action="store_true", help="overwrite files in --copy-to")
    p.add_argument("--yes", action="store_true", help="do not ask before --copy-to")
    p.set_defaults(fn=cmd_ls)

    p = sub.add_parser("packs", help="the third-party bundles held whole")
    p.add_argument("--sections", action="store_true", help="name every section")
    p.add_argument("--animated", action="store_true",
                   help="list the moving sprites and their frame counts")
    p.set_defaults(fn=cmd_packs)

    p = sub.add_parser("untrack", help="drop a source declaration (the file was never here)")
    p.add_argument("alias")
    p.add_argument("--purge-cache", action="store_true",
                   help="also delete the downloaded copy")
    p.add_argument("--yes", action="store_true")
    p.set_defaults(fn=cmd_untrack)

    p = sub.add_parser("fetch", help="put a source, or a material's local files, in the cache")
    p.add_argument("alias", nargs="*")
    p.add_argument("--all", action="store_true", help="every source, then every material")
    p.add_argument("--from", dest="from_", metavar="PATH",
                   help="take the bytes from this file (a source) or folder/archive "
                        "(a material) instead of a URL; checked against the hash")
    p.add_argument("--res", help="only this material resolution")
    p.add_argument("--format", help="only this material format")
    p.add_argument("--force", action="store_true", help="re-download what is cached")
    p.add_argument("--verify", action="store_true",
                   help="re-hash what is cached instead of trusting it")
    p.set_defaults(fn=cmd_fetch)

    return ap


def main():
    args = build_parser().parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
