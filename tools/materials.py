"""PBR materials: texture maps that only mean something together.

A material is a folder, `materials/<collection>/<alias>/`, holding its own
record, `material.json`, and the maps that live in the repo. Every other map
it has -- the 4K, the lossless PNG, the previews -- is declared in that record
by sha256 and held in the local cache instead, because git keeps every byte
forever and a single 4K material runs to 100 MB.

Two tiers, one addressing scheme. Every file in the record is a path relative
to the material folder plus a `tier`:

    repo   committed, under materials/<collection>/<alias>/<file>
    local  in the cache, under <cache>/materials/<collection>/<alias>/<file>

`vdr fetch` fills the local tier, from a folder (`--from`) or from the archive
the material was extracted from, when that archive is a source in the cache.
Either way each file is checked against its sha256 before it is kept.

A local file can also be declared by its provider instead: a `url`, and the
`md5` and `bytes` the provider published, with no sha256 because nobody here
has downloaded it yet. That is how a Poly Haven 4K is held -- `vdr fetch`
downloads it and keeps it only if it matches the md5 (tools/polyhaven.py).

What makes a material break silently is not the pixels but how to read them,
so the record carries it and validation insists on it:

  * which map is which (`role`), and each role's colour space
  * the normal map's convention -- OpenGL (Y+) or DirectX (Y-). Wrong, and the
    relief is lit inside out with no error anywhere. It is measured when there
    is a height map to measure it against, never read off a filename, and
    `unknown` is a valid answer where the measurement does not settle it.
"""
import hashlib
import json
import math
import os

MATERIALS_DIR = "materials"
MATERIALS_KEY = "materials"
RECORD = "material.json"
SCHEMA = 1

# role -> colour space. Colour data is stored gamma-encoded; everything that is
# a measurement (a direction, a roughness, a height) is linear, and a loader
# that decodes it as sRGB bends every value it reads.
ROLE_SPACE = {
    "basecolor": "srgb",
    "emissive": "srgb",
    "preview": "srgb",
    "normal": "linear",
    "roughness": "linear",
    "metallic": "linear",
    "ao": "linear",
    "height": "linear",
    "edge": "linear",
    "opacity": "linear",
    "arm": "linear",          # packed: R ambient occlusion, G roughness, B metallic
}
CONVENTIONS = ("opengl", "directx", "unknown")
TIERS = ("repo", "local")


def _gen():
    import gen_manifest                     # late: gen_manifest imports this module
    return gen_manifest


def root():
    return _gen().ROOT


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


# --------------------------------------------------------------------------- #
# reading records
# --------------------------------------------------------------------------- #
def folders():
    """(absolute folder, store-relative folder) for every material record.

    A material is any folder holding a material.json, at any depth -- the level
    above is a collection (where the materials came from), which is grouping,
    not a material.
    """
    base = os.path.join(root(), MATERIALS_DIR)
    out = []
    if not os.path.isdir(base):
        return out
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
        if RECORD in filenames:
            out.append((dirpath, os.path.relpath(dirpath, root()).replace("\\", "/")))
            dirnames[:] = []                # a material's subfolders are its own
    return sorted(out, key=lambda t: t[1])


def load_record(folder_abs):
    with open(os.path.join(folder_abs, RECORD), encoding="utf-8") as fh:
        return json.load(fh)


def variants(record):
    """[(format, resolution, tier, [files])] -- a variant is one complete set."""
    groups = {}
    for f in record.get("files", []):
        if f.get("role") == "preview":
            continue
        key = (f.get("format", "?"), f.get("resolution", "?"), f.get("tier", "?"))
        groups.setdefault(key, []).append(f)
    order = {"repo": 0, "local": 1}
    return sorted(((k[0], k[1], k[2], v) for k, v in groups.items()),
                  key=lambda t: (order.get(t[2], 9), t[0], _res_num(t[1])))


def _res_num(res):
    try:
        return int(str(res).rstrip("kK"))
    except ValueError:
        return 0


# --------------------------------------------------------------------------- #
# scanning -- what the manifest says about each material
# --------------------------------------------------------------------------- #
def scan():
    """One manifest row per material, measured from its record and its files.

    The repo tier is hashed on every scan: it is a few files per material, and
    a record that promises bytes the folder does not hold is the one thing the
    manifest must never paper over. The local tier is never looked at here --
    whether this machine holds it is a fact about this machine, and the
    manifest has to read the same on all of them.
    """
    out = []
    for folder_abs, folder_rel in folders():
        info = {"path": folder_rel, "record": folder_rel + "/" + RECORD}
        try:
            rec = load_record(folder_abs)
        except (OSError, ValueError) as exc:
            info["error"] = "cannot read %s: %s" % (RECORD, exc)
            out.append(info)
            continue
        info["record_sha256"] = sha256_file(os.path.join(folder_abs, RECORD))
        problems = []

        listed_repo = set()
        for f in rec.get("files", []):
            if f.get("tier") != "repo":
                continue
            listed_repo.add(os.path.normpath(f["file"]))
            p = os.path.join(folder_abs, *f["file"].split("/"))
            if not os.path.exists(p):
                problems.append("%s is listed as in the repo and is not there" % f["file"])
            elif os.path.getsize(p) != f.get("bytes") or sha256_file(p) != f.get("sha256"):
                problems.append("%s does not match the sha256 its record gives" % f["file"])
        for dirpath, _, filenames in os.walk(folder_abs):
            for fn in filenames:
                relp = os.path.normpath(os.path.relpath(os.path.join(dirpath, fn), folder_abs))
                if relp == RECORD or fn.startswith("."):
                    continue
                if relp not in listed_repo:
                    problems.append("%s is in the folder but its record does not list it as "
                                    "a repo file" % relp.replace("\\", "/"))
        if problems:
            info["error"] = "; ".join(problems)

        info["name"] = rec.get("name")
        info["workflow"] = rec.get("workflow")
        info["normal"] = (rec.get("normal") or {}).get("convention", "unknown")
        info["maps"] = sorted({f["role"] for f in rec.get("files", [])
                               if f.get("role") and f["role"] != "preview"})
        vs = []
        for fmt, res, tier, files in variants(rec):
            vs.append({"format": fmt, "resolution": res, "tier": tier,
                       "files": len(files), "bytes": sum(f.get("bytes", 0) for f in files)})
        info["variants"] = vs
        info["repo_bytes"] = sum(f.get("bytes", 0) for f in rec.get("files", [])
                                 if f.get("tier") == "repo")
        info["local_bytes"] = sum(f.get("bytes", 0) for f in rec.get("files", [])
                                  if f.get("tier") == "local")
        repo_bc = [f for f in rec.get("files", [])
                   if f.get("tier") == "repo" and f.get("role") == "basecolor"]
        info["thumbnail"] = folder_rel + "/" + repo_bc[0]["file"] if repo_bc else None
        if rec.get("origin", {}).get("source"):
            info["origin_source"] = rec["origin"]["source"]
        out.append(info)
    return out


def items_of(doc):
    return list(doc.get(MATERIALS_KEY, {}).get("items", []))


def validate(doc):
    """A material must be addressable, licensed, and say how to read its maps."""
    gen = _gen()
    errors = []
    for item in items_of(doc):
        where = item["path"]
        if item.get("error"):
            errors.append("%s: %s" % (where, item["error"]))
        if not item.get("aliases"):
            errors.append("%s has no alias -- give it one in manifest.json" % where)
        if not item.get("license"):
            errors.append("%s records no license -- `unknown` is an answer, "
                          "leaving it unsaid is not" % where)
        lf = item.get("license_file")
        if lf and not os.path.exists(os.path.join(gen.ROOT, lf.replace("/", os.sep))):
            errors.append("%s names %s as its licence text and it is not in the store"
                          % (where, lf))
        if not item.get("record_sha256"):
            continue
        try:
            rec = load_record(os.path.join(gen.ROOT, *where.split("/")))
        except (OSError, ValueError):
            continue
        conv = (rec.get("normal") or {}).get("convention")
        if "normal" in item.get("maps", []) and conv not in CONVENTIONS:
            errors.append("%s has a normal map and no normal.convention -- one of %s"
                          % (where, ", ".join(CONVENTIONS)))
        spaces = rec.get("color_space") or {}
        for f in rec.get("files", []):
            role = f.get("role")
            if role not in ROLE_SPACE:
                errors.append("%s: %s has role %r, which is not one of %s"
                              % (where, f.get("file"), role, ", ".join(sorted(ROLE_SPACE))))
            elif role != "preview" and role not in spaces:
                errors.append("%s: no color_space for %r in its record" % (where, role))
            if f.get("tier") not in TIERS:
                errors.append("%s: %s has tier %r, not repo or local"
                              % (where, f.get("file"), f.get("tier")))
            declared = f.get("tier") == "local" and f.get("url") and f.get("md5") \
                and f.get("bytes")
            if not f.get("sha256") and not declared:
                errors.append("%s: %s has no sha256, nor the url, md5 and bytes its "
                              "provider published -- a file nobody can check is a file "
                              "nobody can fetch" % (where, f.get("file")))
        if not any(f.get("tier") == "repo" for f in rec.get("files", [])):
            errors.append("%s keeps nothing in the repo, so a fresh clone has no "
                          "version of it at all" % where)
    return errors


# --------------------------------------------------------------------------- #
# measuring the normal convention
# --------------------------------------------------------------------------- #
def _pixels(im):
    read = getattr(im, "get_flattened_data", None) or im.getdata
    return list(read())


def _corr(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    return sxy / math.sqrt(sxx * syy) if sxx and syy else 0.0


def measure_normal(normal_path, height_path, size=512):
    """Which way the green channel points, judged against the height map.

    For a surface z = h(x, y) with image rows running down, an OpenGL (Y+)
    tangent-space normal has N.y proportional to +dh/dy and a DirectX (Y-) one
    to -dh/dy; N.x is -dh/dx in both. So the sign of corr(G, dh/dy) names the
    convention, and corr(R, -dh/dx) checks the method itself: if red does not
    agree with the height map, the green verdict means nothing. The decoded
    vector length rides along, because a map whose vectors are not unit length
    has to be renormalised after sampling.

    Returns a dict with the verdict and the numbers it rests on.
    """
    from PIL import Image
    with Image.open(normal_path) as n_im, Image.open(height_path) as h_im:
        n = n_im.convert("RGB").resize((size, size), Image.BOX)
        h = h_im.convert("L").resize((size, size), Image.BOX)
    H = _pixels(h)
    N = _pixels(n)
    gx, gy, nx, ny, lens = [], [], [], [], []
    for y in range(size):
        up, down = ((y - 1) % size) * size, ((y + 1) % size) * size
        row = y * size
        for x in range(size):
            # central differences, wrapping: these textures tile
            gx.append(-(H[row + (x + 1) % size] - H[row + (x - 1) % size]))
            gy.append(H[down + x] - H[up + x])
            r, g, b = N[row + x]
            nx.append(r)
            ny.append(g)
            v = (r / 127.5 - 1, g / 127.5 - 1, b / 127.5 - 1)
            lens.append(math.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2))
    cx, cy = _corr(nx, gx), _corr(ny, gy)
    lens.sort()
    length = round(lens[len(lens) // 2], 2)
    if cx < 0.3 or abs(cy) < 0.3:
        verdict = "unknown"
    else:
        verdict = "opengl" if cy > 0 else "directx"
    return {"convention": verdict, "corr_red_vs_height": round(cx, 2),
            "corr_green_vs_height": round(cy, 2), "median_length": length}


def normal_note(measured):
    """The sentence a person needs, from the numbers."""
    bits = []
    c = measured["convention"]
    if c == "unknown":
        bits.append("the height map did not settle which way green points "
                    "(red %+.2f, green %+.2f against the height gradient)"
                    % (measured["corr_red_vs_height"], measured["corr_green_vs_height"]))
    else:
        bits.append("%s, measured: green against the height gradient %+.2f, red %+.2f"
                    % ({"opengl": "OpenGL (Y+)", "directx": "DirectX (Y-)"}[c],
                       measured["corr_green_vs_height"], measured["corr_red_vs_height"]))
    if abs(measured["median_length"] - 1) > 0.05:
        bits.append("decoded vectors have length %.2f, not 1 -- normalise after "
                    "sampling" % measured["median_length"])
    return "; ".join(bits)
