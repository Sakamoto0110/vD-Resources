"""Poly Haven -> a staging folder that `vdr material`'s import reads.

Poly Haven (polyhaven.com) publishes every texture under CC0, with an API:
`/info/<id>` describes the asset and `/files/<id>` lists every map, at every
resolution and in every format, with its URL, size and md5. That is enough to
declare a file without downloading it, which is the point. `vdr polyhaven`
downloads only the variant that goes into git. It declares the rest by URL,
size and md5, and `vdr fetch` brings any of it in later, checked against that
md5.

Mapping the API's keys to this store's roles is the one judgement call here,
and it is made once, in ROLE_OF. A key outside it is left out and recorded with
the reason. The owner maps it with `--map KEY=ROLE`; the tool does not guess
what `Mask` or `col_2` is for.
"""
import datetime
import json
import urllib.error
import urllib.request

API = "https://api.polyhaven.com"
PAGE = "https://polyhaven.com/a/"
# Poly Haven asks API clients to send a User-Agent of their own.
USER_AGENT = "vdr (resource store)"
LICENSE = ("CC0 1.0 -- Poly Haven dedicates its assets to the public domain; "
           "no attribution required")

# API key -> role. Only keys whose meaning is settled.
ROLE_OF = {
    "Diffuse": "basecolor",
    "nor_gl": "normal",
    "Rough": "roughness",
    "AO": "ao",
    "arm": "arm",           # R ambient occlusion, G roughness, B metallic (glTF's order)
    "Displacement": "height",
    "Metal": "metallic",
}
# Keys left out on purpose. These are not questions, so `vdr questions` skips them.
SKIP = {
    "nor_dx": "the same normal map with green flipped; nor_gl is kept",
    "blend": "a Blender file, not a map",
    "gltf": "a glTF file wrapping the same maps",
    "mtlx": "a MaterialX file wrapping the same maps",
}
# What a role would be stored as. EXR is linear float even for colour, so the
# record's one colour space per role would be wrong for it; it is refused
# rather than recorded with a colour space that lies.
FORMATS = ("jpg", "png")


class Error(Exception):
    pass


def get(path):
    req = urllib.request.Request(API + path, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise Error("Poly Haven has no asset %r -- the id is the last part of its "
                        "page address, polyhaven.com/a/<id>" % path.rsplit("/", 1)[-1])
        raise Error("%s%s returned HTTP %s %s" % (API, path, exc.code, exc.reason))
    except urllib.error.URLError as exc:
        raise Error("could not reach %s: %s" % (API, exc.reason))


def asset(asset_id):
    """(info, files) for one texture."""
    info = get("/info/" + asset_id)
    kind = {0: "an HDRI", 1: "a texture", 2: "a model"}.get(info.get("type"), "not a texture")
    if info.get("type") != 1:
        raise Error("%s is %s, and only textures become materials" % (asset_id, kind))
    return info, get("/files/" + asset_id)


def parse_variants(spec, what):
    """'jpg:2k' / '4k' / 'jpg:4k,png:8k' / 'none' -> [(format, resolution)].

    A bare resolution means every format this store takes, so `4k` is the 4K
    JPG and the 4K PNG.
    """
    out = []
    if spec.strip().lower() in ("", "none"):
        return out
    for part in spec.split(","):
        part = part.strip().lower()
        if ":" in part:
            fmt, res = [s.strip() for s in part.split(":", 1)]
            fmts = [fmt]
        else:
            res, fmts = part, list(FORMATS)
        for fmt in fmts:
            if fmt == "exr":
                raise Error("%s: EXR is linear float even for the basecolor, so the "
                            "record's colour space per role would be wrong for it -- "
                            "not supported" % what)
            if fmt not in FORMATS:
                raise Error("%s: %r is not a format this store takes (%s)"
                            % (what, fmt, ", ".join(FORMATS)))
            if not res.endswith("k") or not res[:-1].isdigit():
                raise Error("%s: %r is not a resolution like 2k or 4k" % (what, res))
            if (fmt, res) not in out:
                out.append((fmt, res))
    return out


def parse_map(pairs, known_roles):
    """['Mask=opacity', 'Metal=-'] -> {'Mask': 'opacity', 'Metal': None}."""
    out = {}
    for pair in pairs or []:
        if "=" not in pair:
            raise Error("--map takes KEY=ROLE, e.g. Mask=opacity (or KEY=- to leave one out)")
        key, role = [s.strip() for s in pair.split("=", 1)]
        if role in ("-", ""):
            out[key] = None
        elif role not in known_roles:
            raise Error("--map %s: %r is not a role (%s)"
                        % (pair, role, ", ".join(sorted(known_roles))))
        else:
            out[key] = role
    return out


def _mm(dims):
    """[500, 499.9999403953552] -> [500, 500]: a tenth of a millimetre is plenty."""
    if not dims:
        return None
    out = []
    for x in dims:
        x = round(float(x), 1)
        out.append(int(x) if x == int(x) else x)
    return out


def _published(info):
    ts = info.get("date_published")
    if not ts:
        return None
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).date().isoformat()


def stage_entry(asset_id, alias, info, files, repo, local, mapping, kebab):
    """One material for import.json, plus what has to be downloaded for it.

    Returns (material, downloads). `downloads` is [(staging path, url, bytes,
    md5)] for the repo variant. Every other file is declared by URL and md5
    and left where it is.
    """
    roles = dict(ROLE_OF)
    for key in mapping:
        if key not in files:
            raise Error("%s: --map names %s, which this asset does not have (it has %s)"
                        % (asset_id, key, ", ".join(sorted(files))))
    roles.update(mapping)

    chosen, left_out = {}, []
    for key in sorted(files):
        role = roles.get(key)
        if role:
            chosen[key] = role
        elif key in mapping:
            left_out.append({"key": key, "why": "left out with --map %s=-" % key})
        elif key in SKIP:
            left_out.append({"key": key, "why": SKIP[key]})
        else:
            left_out.append({"key": key, "open": True,
                             "why": "what this map is for is not settled -- re-import "
                                    "with --map %s=<role> once it is" % key})
    by_role = {}
    for key, role in chosen.items():
        if role in by_role:
            raise Error("%s: both %s and %s would be the %s map -- pick one with --map "
                        "%s=-" % (asset_id, by_role[role], key, role, key))
        by_role[role] = key
    if not chosen:
        raise Error("%s has no map this store knows how to read" % asset_id)
    if "basecolor" not in by_role:
        opens = [lo["key"] for lo in left_out if lo.get("open")]
        raise Error("%s has no Diffuse map, so it would arrive with no colour%s"
                    % (asset_id, "; its colour may be one of %s -- choose with --map "
                       "%s=basecolor" % (", ".join(opens), opens[0]) if opens else ""))

    variants, downloads = [], []
    for n, (fmt, res) in enumerate([repo] + local):
        if n and (fmt, res) == repo:
            continue                    # the repo variant is not also a local one
        lacking = [k for k in chosen if fmt not in (files[k].get(res) or {})]
        if lacking:
            have = sorted({r for k in chosen for r in files[k]})
            raise Error("%s has no %s %s for %s (it has %s)"
                        % (asset_id, res, fmt.upper(), ", ".join(lacking), ", ".join(have)))
        maps = {}
        for key, role in sorted(chosen.items(), key=lambda kv: kv[1]):
            f = files[key][res][fmt]
            rel = "%s/%s/%s/%s_%s_%s.%s" % (alias, fmt.upper(), res, alias, res, role, fmt)
            entry = {"path": rel, "bytes": f["size"], "md5": f["md5"], "url": f["url"],
                     "original_path": f["url"].rsplit("/", 1)[-1]}
            maps[role] = entry
            if n == 0:
                downloads.append(entry)
        variants.append({"format": fmt, "resolution": res, "maps": maps})

    cats = info.get("categories") or []
    material = {
        "alias": alias,
        "name": info.get("name") or asset_id,
        "folder": alias,
        "tags": sorted({"pbr"} | {kebab(c) for c in cats if not c.startswith("collection:")}),
        # Measured against the height map on import. The key's name goes in as a
        # label to check that measurement against, not as the answer.
        "normal_convention": "unknown",
        "normal_label": "opengl" if chosen.get("nor_gl") == "normal" else None,
        "scale_mm": _mm(info.get("dimensions")),
        "origin": {
            "provider": "Poly Haven",
            "id": asset_id,
            "page": PAGE + asset_id,
            "authors": info.get("authors"),
            "published": _published(info),
            "files_hash": info.get("files_hash"),
            "collections": [c.split(":", 1)[1].strip() for c in cats
                            if c.startswith("collection:")] or None,
        },
        "left_out": left_out,
        "variants": variants,
    }
    return material, downloads
