"""Line art for the site's pattern envelope, drawn from an Item's real Design.

view:   the Item as assembled, layers in Layer Order, cards at their Pocket depth.
pieces: each Piece on its own, numbered, as on an envelope's back panel.

Usage: uv run python site/scripts/envelope_art.py view|pieces <design.yaml> <out.svg> [--back]
"""

import argparse
import math
from itertools import pairwise
from pathlib import Path

from leatherwork.design import Design, Point, load_design
from leatherwork.geometry import LineTo, arc_angles, arc_center, outline_path, path_bounds
from leatherwork.geometry import Path as Outline
from leatherwork.stitching import holes_by_piece

CARD_W, CARD_H = 85.60, 53.98
STITCH_OFFSET, CLEARANCE = 3.2, 0.6
PAD, GAP = 4.0, 8.0


def polyline(path: Outline, step: float = 0.8) -> list[Point]:
    pts: list[Point] = [path.start]
    cur = path.start
    for op in path.ops:
        if isinstance(op, LineTo):
            pts.append(op.to)
        else:
            cx, cy = arc_center(cur, op)
            a0, sweep = arc_angles(cur, op)
            n = max(4, int(abs(sweep) * op.radius / step))
            for k in range(1, n + 1):
                a = a0 + sweep * k / n
                pts.append((cx + op.radius * math.cos(a), cy + op.radius * math.sin(a)))
        cur = op.to
    return pts


def path_d(pts: list[Point], dx: float = 0.0, dy: float = 0.0, mirror: float | None = None) -> str:
    def x(v: float) -> float:
        return 2 * mirror - v if mirror is not None else v

    moves = [
        f"{'M' if i == 0 else 'L'}{x(px) + dx:.2f},{py + dy:.2f}" for i, (px, py) in enumerate(pts)
    ]
    return " ".join(moves) + " Z"


def view(design: Design, back: bool) -> str:
    order = list(design.layer_order or [p.name for p in design.pieces])
    if back:
        order.reverse()
    holes = holes_by_piece(design)
    bounds = [path_bounds(outline_path(p.outline)) for p in design.pieces]
    x0, y0 = min(b[0] for b in bounds), min(b[1] for b in bounds)
    x1, y1 = max(b[2] for b in bounds), max(b[3] for b in bounds)
    cx = (x0 + x1) / 2
    mirror = cx if back else None
    card_bottom = y1 - STITCH_OFFSET - CLEARANCE
    cards = {p.opening.piece: (p.contents.count, p.name) for p in design.pockets}
    top = min(y0, card_bottom - CARD_H) - PAD
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0 - PAD:.2f} {top:.2f} '
        f'{x1 - x0 + 2 * PAD:.2f} {y1 + PAD - top:.2f}" aria-hidden="true">'
    ]
    for i, name in enumerate(order):
        count, pocket = cards.get(name, (0, ""))
        if count and (not back or i > 0):
            out.append(f'<g class="pocket" data-pocket="{pocket}">')
            for k in range(count):
                off = (count - 1 - k) * 1.6
                card_x, card_y = cx - CARD_W / 2 + off * 0.6, card_bottom - CARD_H - off
                out.append(
                    f'<rect class="card" x="{card_x:.2f}" y="{card_y:.2f}" '
                    f'width="{CARD_W}" height="{CARD_H}" rx="3.2"/>'
                )
            out.append("</g>")
        piece = design.piece(name)
        d = path_d(polyline(outline_path(piece.outline)), mirror=mirror)
        out.append(f'<path class="piece" d="{d}"/>')
        for hx, hy in holes.get(name, []):
            px = 2 * cx - hx if back else hx
            out.append(f'<circle class="hole" cx="{px:.2f}" cy="{hy:.2f}" r="0.55"/>')
    out.append("</svg>")
    return "\n".join(out)


def inside(pts: list[Point]) -> Point:
    """A point inside the outline: half-way between its top two crossings of its mid-width."""
    x = (min(px for px, _ in pts) + max(px for px, _ in pts)) / 2
    ys = sorted(
        ay + (by - ay) * (x - ax) / (bx - ax)
        for (ax, ay), (bx, by) in pairwise([*pts, pts[0]])
        if (ax <= x) != (bx <= x)
    )
    return x, (ys[0] + ys[1]) / 2


def pieces(design: Design) -> str:
    holes = holes_by_piece(design)
    boxes = [path_bounds(outline_path(piece.outline)) for piece in design.pieces]
    height = max(by1 - by0 for _, by0, _, by1 in boxes)
    gap, num = GAP * height / 62, max(12.0, height / 8)
    # a hole never wider than half the Pitch, so neighbours stay apart at any scale
    hole = min(gap / 16, design.stitching.pitch / 4) if design.stitching else gap / 16
    parts: list[str] = []
    x = 0.0
    for n, (piece, (bx0, by0, bx1, _)) in enumerate(zip(design.pieces, boxes, strict=True), 1):
        dx, dy = x - bx0, -by0
        loops = [polyline(outline_path(loop), gap / 10) for loop in piece.loops]
        d = " ".join(path_d(loop, dx, dy) for loop in loops)
        parts.append(f'<path class="piece" fill-rule="evenodd" d="{d}"/>')
        parts += [
            f'<circle class="hole" cx="{hx + dx:.2f}" cy="{hy + dy:.2f}" r="{hole:.2f}"/>'
            for hx, hy in holes.get(piece.name, [])
        ]
        label_x, label_y = inside(loops[0])
        parts.append(
            f'<text class="num" x="{label_x + dx:.2f}" y="{label_y + dy + num * 0.36:.2f}" '
            f'font-size="{num:.0f}" '
            f'text-anchor="middle">{n}</text>'
        )
        x += bx1 - bx0 + gap
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-2 -2 {x - gap + 4:.2f} '
        f'{height + 4:.2f}" aria-hidden="true">' + "".join(parts) + "</svg>"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("kind", choices=["view", "pieces"])
    parser.add_argument("design", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--back", action="store_true", help="draw the view from the back")
    args = parser.parse_args()
    design = load_design(args.design)
    svg = view(design, args.back) if args.kind == "view" else pieces(design)
    args.out.write_text(svg)


if __name__ == "__main__":
    main()
