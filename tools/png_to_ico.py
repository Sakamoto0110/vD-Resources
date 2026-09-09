#!/usr/bin/env python3
"""Convert a PNG into a multi-resolution Windows .ico.

Matches the layout and the look of the icons this repo started from:

* 32bpp frames, BMP (BITMAPINFOHEADER + XOR bitmap + 1bpp AND mask) below 256
  and PNG at 256. Small frames stored as PNG are not read by legacy Win32 icon
  loaders, so the mixed layout is the portable one.
* Every frame is resampled BILINEAR, straight from the full-resolution source.
  The source art has a binary alpha channel -- hard edges, no antialiasing --
  so every bit of smoothing an icon gets is produced here, by the downscale.
  Bilinear is not an accident or a cheap default: measuring the icons this set
  started from, their share of soft-edge pixels is 69.5/45.4/36.9/27.2/13.7/7.0%
  at 16/32/48/64/128/256px, and bilinear reproduces that within about a point at
  every size. LANCZOS, the usual "better" choice, lands 6 points harder at 16px
  and 11 harder at 48px -- sharper, but visibly not a sibling of the existing
  icons. Consistency across the set wins; use --filter lanczos for new artwork
  that has no set to match.

Use --no-aa only for pixel art, where a smooth edge is the wrong answer.
Frames are stretched to square (matching the existing icon set); pass
--fit pad to letterbox a non-square source instead.

Usage:
    python tools/png_to_ico.py <input.png> <output.ico>
                               [--sizes 16,32,48,64,128,256] [--fit stretch|pad]
                               [--filter bilinear|lanczos|bicubic|hamming|box]
                               [--no-aa] [--quiet]
"""
import argparse
import io
import struct
import sys

from PIL import Image

DEFAULT_SIZES = [16, 32, 48, 64, 128, 256]

FILTERS = {
    "bilinear": Image.BILINEAR,   # matches the edge profile of the existing icons
    "lanczos": Image.LANCZOS,
    "bicubic": Image.BICUBIC,
    "hamming": Image.HAMMING,
    "box": Image.BOX,
    "nearest": Image.NEAREST,
}


def bmp_frame(im):
    """32bpp BI_RGB DIB: doubled height, bottom-up rows, 1bpp AND mask."""
    w, h = im.size
    px = im.load()

    xor = bytearray()
    for y in range(h - 1, -1, -1):
        for x in range(w):
            r, g, b, a = px[x, y]
            xor += bytes((b, g, r, a))

    row_bytes = ((w + 31) // 32) * 4          # 1bpp rows padded to 4 bytes
    mask = bytearray()
    for y in range(h - 1, -1, -1):
        row = bytearray(row_bytes)
        for x in range(w):
            if px[x, y][3] < 128:              # bit set == transparent
                row[x // 8] |= 0x80 >> (x % 8)
        mask += row

    header = struct.pack(
        "<IiiHHIIiiII",
        40,          # biSize
        w,           # biWidth
        h * 2,       # biHeight, XOR + AND
        1,           # biPlanes
        32,          # biBitCount
        0,           # biCompression = BI_RGB
        len(xor) + len(mask),
        0, 0, 0, 0,
    )
    return bytes(header + xor + mask)


def png_frame(im):
    buf = io.BytesIO()
    im.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def make_frame(source, size, fit="stretch", resample=Image.BILINEAR):
    """One square frame, resampled once from the full-resolution source."""
    if fit == "pad" and source.width != source.height:
        side = max(source.size)
        square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        square.paste(source, ((side - source.width) // 2, (side - source.height) // 2))
        source = square
    return source.resize((size, size), resample)


def soft_edge_pct(im):
    """Share of partially transparent pixels -- how much antialiasing a frame got."""
    alpha = im.split()[3]
    read = getattr(alpha, "get_flattened_data", None) or alpha.getdata
    vals = list(read())
    return 100.0 * sum(1 for v in vals if 8 < v < 248) / len(vals)


def build_ico(src, dst, sizes=DEFAULT_SIZES, fit="stretch",
              resample=Image.BILINEAR, report=None):
    source = Image.open(src).convert("RGBA")

    frames = []
    for s in sorted(sizes):
        im = make_frame(source, s, fit, resample)
        if report is not None:
            report.append((s, soft_edge_pct(im)))
        frames.append((s, png_frame(im) if s >= 256 else bmp_frame(im)))

    out = bytearray(struct.pack("<HHH", 0, 1, len(frames)))       # ICONDIR
    offset = 6 + 16 * len(frames)
    for s, blob in frames:
        out += struct.pack(
            "<BBBBHHII",
            0 if s >= 256 else s,      # 0 means 256 in an ICONDIRENTRY
            0 if s >= 256 else s,
            0, 0, 1, 32, len(blob), offset,
        )
        offset += len(blob)
    for _, blob in frames:
        out += blob

    with open(dst, "wb") as fh:
        fh.write(out)


def main():
    ap = argparse.ArgumentParser(
        description="Convert a PNG into a multi-resolution Windows .ico.")
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--sizes", default=",".join(map(str, DEFAULT_SIZES)))
    ap.add_argument("--fit", choices=["stretch", "pad"], default="stretch",
                    help="how to square a non-square source (default: stretch)")
    ap.add_argument("--filter", choices=sorted(FILTERS), default="bilinear",
                    help="resample filter (default: bilinear, matches this set)")
    ap.add_argument("--no-aa", action="store_true",
                    help="shortcut for --filter nearest, for pixel art")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    sizes = [int(s) for s in args.sizes.split(",") if s.strip()]
    resample = FILTERS["nearest" if args.no_aa else args.filter]
    report = []
    build_ico(args.input, args.output, sizes, args.fit, resample, report)

    if not args.quiet:
        src = Image.open(args.input).convert("RGBA")
        print("%s  <-  %s  (%dx%d, %s source, %s)"
              % (args.output, args.input, src.width, src.height,
                 "aliased" if soft_edge_pct(src) < 1 else "antialiased",
                 "nearest" if args.no_aa else args.filter))
        print("  antialiasing per frame (share of soft-edge pixels):")
        print("  " + "  ".join("%dpx %.1f%%" % (s, p) for s, p in report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
