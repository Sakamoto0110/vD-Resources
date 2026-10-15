"""Logic gate and device sprites, drawn from geometry.

Every sprite is a square, transparent PNG of the body only: no pin stubs, so one sprite serves any
number of inputs; the game draws the pins at the anchors written to gates.json. Strokes are white by
default, so the engine's sprite tint colors them (a powered gate, a selected one).

    python logic_gates.py                       # every sprite, 32, 64 and 128 px, into ./out
    python logic_gates.py --gates xnor --sizes 256 --stroke 0.05 --bubble 0.09 --sheet

See README.md for every option.
"""

import argparse
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw

GATES = ["and", "or", "not", "xor", "nand", "nor", "xnor", "buf"]
DEVICES = ["power-off", "power-on", "lamp-off", "lamp-on"]
# Sides, as gates.json numbers them.
TOP, LEFT, BOTTOM, RIGHT = 0, 1, 2, 3
MAX_INPUTS = 4


def supersample(size):
    """Drawn this many times larger, then reduced: 8 for small sprites, less for large ones, so the
    canvas stays near 4096 px."""
    return max(2, min(8, 4096 // size))


# --- Geometry, in unit coordinates: x right, y down, the canvas from 0 to 1 --------------------------

def quad(p0, p1, p2, n=48):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1])
            for t in (i / n for i in range(n + 1))]


def cubic(p0, p1, p2, p3, n=64):
    out = []
    for i in range(n + 1):
        t = i / n
        a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3
        out.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return out


def arc(cx, cy, r, start, end, n=64):
    return [(cx + r * math.cos(a), cy + r * math.sin(a))
            for a in (start + (end - start) * i / n for i in range(n + 1))]


class Shape:
    """Closed outlines (filled and stroked), open lines (stroked), and solid fills (devices' "on")."""

    def __init__(self):
        self.closed = []
        self.open = []
        self.solid = []

    def x_at(self, line, y):
        """The x of an open or closed outline where it crosses height y (the gate's back)."""
        for (x0, y0), (x1, y1) in zip(line, line[1:]):
            if min(y0, y1) <= y <= max(y0, y1) and y0 != y1:
                return x0 + (x1 - x0) * (y - y0) / (y1 - y0)
        return line[0][0]

    def y_at(self, x, lowest):
        """Where the body's outline crosses x: its top edge, or its bottom edge when `lowest`."""
        ys = []
        line = self.closed[0] + [self.closed[0][0]]
        for (x0, y0), (x1, y1) in zip(line, line[1:]):
            if min(x0, x1) <= x <= max(x0, x1) and x0 != x1:
                ys.append(y0 + (y1 - y0) * (x - x0) / (x1 - x0))
        return max(ys) if lowest else min(ys)


def spread(first, last, n):
    """n points evenly spaced strictly between first and last."""
    return [first + (last - first) * (i + 1) / (n + 1) for i in range(n)]


def point(x, y):
    return [round(x, 4), round(y, 4)]


def sides(shape, back, left, tip, top, bottom, output_side, input_sides, counts):
    """The pins of each side, as gates.json writes them: [side, [[1 point], [2 points], ...]] for a
    side that takes inputs, [side, []] for the side of the output."""
    out = []
    for side in input_sides:
        sets = []
        for n in counts:
            if side == LEFT:
                sets.append([point(shape.x_at(back, y), y) for y in spread(top, bottom, n)])
            elif side in (TOP, BOTTOM):
                # Along the body's back two thirds, clear of the output.
                xs = spread(left, left + (tip - left) * 0.7, n)
                sets.append([point(x, shape.y_at(x, side == BOTTOM)) for x in xs])
        out.append([side, sets])
    out.append([output_side, []])
    return sorted(out)


def gate(name, o):
    """The shape of a gate, and its anchors: where inputs meet its back, and its output."""
    left, right, top, bottom = o.margin, 1 - o.margin, 0.5 - o.height / 2, 0.5 + o.height / 2
    inverted = name in ("nand", "nor", "xnor", "not")
    tip = right - 2 * o.bubble if inverted else right
    shape = Shape()
    back = None

    if name in ("and", "nand"):
        r = (bottom - top) / 2
        cx = tip - r
        outline = [(cx, bottom), (left, bottom), (left, top), (cx, top)] + arc(cx, 0.5, r, -math.pi / 2, math.pi / 2)
        shape.closed.append(outline)
        back = [(left, top), (left, bottom)]
    elif name in ("or", "nor", "xor", "xnor"):
        x0 = left + (o.xor_gap if name in ("xor", "xnor") else 0.0)
        width = tip - x0
        curve_depth = o.back_curve * width
        back_curve = quad((x0, bottom), (x0 + 2 * curve_depth, 0.5), (x0, top))
        upper = cubic((x0, top), (x0 + 0.45 * width, top), (tip - 0.25 * width, top + 0.12), (tip, 0.5))
        lower = cubic((tip, 0.5), (tip - 0.25 * width, bottom - 0.12), (x0 + 0.45 * width, bottom), (x0, bottom))
        shape.closed.append(back_curve[:-1] + upper[:-1] + lower[:-1])
        back = back_curve
        if name in ("xor", "xnor"):
            extra = quad((left, bottom), (left + 2 * curve_depth, 0.5), (left, top))
            shape.open.append(extra)
            back = extra
    elif name in ("not", "buf"):
        shape.closed.append([(left, top), (tip, 0.5), (left, bottom)])
        back = [(left, top), (left, bottom)]
    else:
        raise ValueError(name)

    if inverted:
        shape.closed.append(arc(tip + o.bubble, 0.5, o.bubble, 0, 2 * math.pi))

    counts = [1] if name in ("not", "buf") else range(1, MAX_INPUTS + 1)
    anchors = {"sides": sides(shape, back, left, tip, top, bottom, RIGHT, (TOP, LEFT, BOTTOM), counts),
               "output": point(right, 0.5),
               "body": [round(left, 4), round(top, 4), round(right - left, 4), round(bottom - top, 4)]}
    return shape, anchors


def device(name, o):
    shape = Shape()
    on = name.endswith("-on")
    if name.startswith("power"):
        # A rounded square holding a lightning bolt; on, the bolt is filled.
        m, r = o.margin + 0.04, 0.12
        a, b = m, 1 - m
        box = (arc(b - r, a + r, r, -math.pi / 2, 0, 16) + arc(b - r, b - r, r, 0, math.pi / 2, 16) +
               arc(a + r, b - r, r, math.pi / 2, math.pi, 16) + arc(a + r, a + r, r, math.pi, 1.5 * math.pi, 16))
        shape.closed.append(box)
        bolt = [(0.56, 0.22), (0.36, 0.54), (0.5, 0.54), (0.44, 0.78), (0.65, 0.44), (0.51, 0.44)]
        (shape.solid if on else shape.closed).append(bolt)
        anchors = {"sides": [[RIGHT, []]], "output": point(b, 0.5), "body": [a, a, b - a, b - a]}
    else:
        # A bulb on a short base; on, the glass is filled and rays shine around it.
        cy, r = 0.42, 0.24
        glass = arc(0.5, cy, r, math.radians(130), math.radians(410))
        neck = [(0.5 + r * math.cos(math.radians(50)), cy + r * math.sin(math.radians(50))), (0.6, 0.74), (0.4, 0.74),
                (0.5 + r * math.cos(math.radians(130)), cy + r * math.sin(math.radians(130)))]
        shape.closed.append(glass + neck[1:3])
        shape.open.append([(0.41, 0.8), (0.59, 0.8)])
        shape.open.append([(0.44, 0.86), (0.56, 0.86)])
        if on:
            shape.solid.append(glass + neck[1:3])
            # Five rays, symmetric around straight up.
            for angle in (-170, -130, -90, -50, -10):
                a = math.radians(angle)
                shape.open.append([(0.5 + 0.31 * math.cos(a), cy + 0.31 * math.sin(a)),
                                   (0.5 + 0.4 * math.cos(a), cy + 0.4 * math.sin(a))])
        anchors = {"sides": [[BOTTOM, [[point(0.5, 0.9)]]]], "output": None, "body": [0.26, 0.18, 0.48, 0.72]}
    return shape, anchors


# --- Output ---------------------------------------------------------------------------------------------

def color(text):
    if text == "none":
        return None
    text = text.lstrip("#")
    if len(text) == 6:
        text += "ff"
    return tuple(int(text[i:i + 2], 16) for i in range(0, 8, 2))


def render(shape, size, o, on):
    factor = supersample(size)
    big = size * factor
    image = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    stroke = max(o.stroke * size, o.min_stroke) * factor
    scale = lambda line: [(x * big, y * big) for x, y in line]
    fill = color(o.fill)
    ink = color(o.on_color if on else o.color)

    if fill is not None:
        for line in shape.closed:
            draw.polygon(scale(line), fill=fill)
    for line in shape.solid:
        draw.polygon(scale(line), fill=color(o.on_color))
    for line, closed in [(l, True) for l in shape.closed] + [(l, False) for l in shape.open]:
        points = scale(line + [line[0]] if closed else line)
        draw.line(points, fill=ink, width=round(stroke))
        # Round joins and caps.
        for x, y in points:
            draw.ellipse((x - stroke / 2, y - stroke / 2, x + stroke / 2, y + stroke / 2), fill=ink)
    return image.resize((size, size), Image.LANCZOS)


def svg(shape, o, on):
    def path(line, closed):
        d = "M " + " L ".join(f"{x * 100:.2f} {y * 100:.2f}" for x, y in line)
        return d + (" Z" if closed else "")

    ink = (o.on_color if on else o.color)
    fill = "none" if o.fill == "none" else o.fill
    parts = [f'<path d="{path(l, True)}" fill="{fill}"/>' for l in shape.closed]
    parts += [f'<path d="{path(l, True)}" fill="{o.on_color}" stroke="none"/>' for l in shape.solid]
    parts += [f'<path d="{path(l, False)}" fill="none"/>' for l in shape.open]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
            f'<g stroke="{ink}" stroke-width="{o.stroke * 100:.2f}" stroke-linejoin="round" stroke-linecap="round">'
            + "".join(parts) + "</g></svg>\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", default="out", help="output folder (default: out)")
    parser.add_argument("--sizes", default="32,64,128", help="pixel sizes, comma separated (default: 32,64,128)")
    parser.add_argument("--gates", default="all",
                        help=f"comma separated, from {','.join(GATES + DEVICES)}; 'all' or 'gates' or 'devices'")
    parser.add_argument("--stroke", type=float, default=0.06, help="line width, as a fraction of the size (default 0.06)")
    parser.add_argument("--min-stroke", type=float, default=1.6, help="thinnest line, in pixels, for small sizes (default 1.6)")
    parser.add_argument("--color", default="#ffffff", help="line color (default white, so the engine's tint colors it)")
    parser.add_argument("--fill", default="none", help="body fill color, or none (default none)")
    parser.add_argument("--on-color", default="#ffd24a", help="color of a device that is on (default #ffd24a)")
    parser.add_argument("--margin", type=float, default=0.12, help="empty border, fraction of the size (default 0.12)")
    parser.add_argument("--height", type=float, default=0.56, help="gate body height, fraction of the size (default 0.56)")
    parser.add_argument("--bubble", type=float, default=0.06, help="radius of the inverting bubble (NAND, NOR, XNOR, NOT; default 0.06)")
    parser.add_argument("--xor-gap", type=float, default=0.08, help="gap between XOR's two back curves (default 0.08)")
    parser.add_argument("--back-curve", type=float, default=0.18, help="how deep OR's back curves in, fraction of its width (default 0.18)")
    parser.add_argument("--svg", action="store_true", help="also write an SVG per sprite")
    parser.add_argument("--sheet", action="store_true", help="also write sheet.png: every sprite at every size on a dark background")
    o = parser.parse_args()

    names = {"all": GATES + DEVICES, "gates": GATES, "devices": DEVICES}.get(o.gates, o.gates.split(","))
    sizes = [int(s) for s in o.sizes.split(",")]
    out = Path(o.out)
    out.mkdir(parents=True, exist_ok=True)

    anchors = {}
    rendered = []
    for name in names:
        shape, anchors[name] = (gate if name in GATES else device)(name, o)
        stem = f"gate-{name}" if name in GATES else name
        # The files of this sprite: {size} stands for each of options.sizes.
        anchors[name] = {"png": f"{stem}-{{size}}.png", "svg": f"{stem}.svg", **anchors[name]}
        on = name.endswith("-on")
        row = []
        for size in sizes:
            image = render(shape, size, o, on)
            image.save(out / f"{stem}-{size}.png")
            row.append(image)
        rendered.append(row)
        if o.svg:
            (out / f"{stem}.svg").write_text(svg(shape, o, on), encoding="utf-8")

    (out / "gates.json").write_text(json.dumps({
        "about": "Anchors in unit coordinates of the sprite (0 to 1, y down), the same at every size. "
                 "sides: [side, sets] with side 0 top, 1 left, 2 bottom, 3 right; for a side that takes inputs, "
                 "sets[n - 1] holds the n points where n input pins meet the body; [side, []] is the side of the "
                 "one output. A side that is not listed has no pins. output: where the output pin starts. "
                 "body: the body's box [x, y, width, height]. png and svg: the sprite's files, {size} standing "
                 "for each of options.sizes. Rotating or mirroring a sprite moves its anchors "
                 "with it: transform them as the sprite is transformed.",
        "options": {k: v for k, v in vars(o).items() if k not in ("out", "sheet", "svg")},
        "sprites": anchors}, indent=2) + "\n", encoding="utf-8")

    if o.sheet:
        gap = 12
        width = sum(sizes) + gap * (len(sizes) + 1)
        height = sum(max(sizes) + gap for _ in rendered) + gap
        sheet = Image.new("RGBA", (width, height), (9, 11, 19, 255))
        y = gap
        for row in rendered:
            x = gap
            for image in row:
                sheet.alpha_composite(image, (x, y + (max(sizes) - image.height) // 2))
                x += image.width + gap
            y += max(sizes) + gap
        sheet.save(out / "sheet.png")

    print(f"{len(names)} sprites x {len(sizes)} sizes -> {out.resolve()}")


if __name__ == "__main__":
    main()
