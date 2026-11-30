"""Master SVG Pattern: true scale, 1 user unit = 1 mm, laser-friendly named layers.

Output must be byte-identical for the same Design: fixed element order, fixed number
formatting, no timestamps or generated IDs.
"""

import math
from collections.abc import Mapping
from dataclasses import dataclass
from xml.sax.saxutils import escape

from leatherwork.design import Design, Piece, Point
from leatherwork.geometry import ArcTo, Path, arc_angles, arc_center, outline_path, path_bounds
from leatherwork.renderers.numbers import number
from leatherwork.stitching import allowance_lines, holes_by_piece
from leatherwork.wrapping import Marks, Tick

LAYERS = ("CUT", "SCORE", "ENGRAVE", "GUIDE")
MARGIN_MM = 10.0
LABEL_FONT_MM = 4.0
TICK_MM = 8.0
"""Length of an orientation tick, from the edge into the Piece: clear of the Stitch Line."""
TICK_FONT_MM = 3.0
CAPITAL_WIDTH_EM = 0.7
"""About a sans-serif capital's width, for placing a tick's label without font metrics."""
START_RING_RADIUS_MM = 1.2
ARROW_HEAD_MM = 1.5
HOLE_MARK_RADIUS_MM = 0.5


def fmt(value: float) -> str:
    """SVG coordinates to 0.001 mm."""
    return number(value, 3)


def _xy(point: Point, dx: float, dy: float) -> str:
    return f"{fmt(point[0] + dx)} {fmt(point[1] + dy)}"


def _path_d(path: Path, dx: float, dy: float, closed: bool = True) -> str:
    commands = [f"M {_xy(path.start, dx, dy)}"]
    current = path.start
    for op in path.ops:
        if isinstance(op, ArcTo):
            r, sweep = fmt(op.radius), int(op.clockwise)
            # Near 180 degrees, rounded endpoints and radius move an SVG arc's centre a lot,
            # so wide arcs are written as two halves.
            a0, span = arc_angles(current, op)
            if abs(span) > math.pi / 2:
                cx, cy = arc_center(current, op)
                mid = a0 + span / 2
                middle = (cx + op.radius * math.cos(mid), cy + op.radius * math.sin(mid))
                commands.append(f"A {r} {r} 0 0 {sweep} {_xy(middle, dx, dy)}")
            commands.append(f"A {r} {r} 0 0 {sweep} {_xy(op.to, dx, dy)}")
        else:
            commands.append(f"L {_xy(op.to, dx, dy)}")
        current = op.to
    return " ".join([*commands, "Z"] if closed else commands)


def _grain_arrow(piece: Piece, x: float, y: float, w: float, h: float) -> str:
    """Double-headed arrow across the middle 60% of the Piece, a quarter of the way in."""
    k = ARROW_HEAD_MM
    if piece.grain == "vertical":
        ax, a, b = x + w / 4, y + h * 0.2, y + h * 0.8
        lines = [[(ax, a), (ax, b)], [(ax - k, a + k), (ax, a), (ax + k, a + k)]]
        lines.append([(ax - k, b - k), (ax, b), (ax + k, b - k)])
    else:
        ay, a, b = y + h / 4, x + w * 0.2, x + w * 0.8
        lines = [[(a, ay), (b, ay)], [(a + k, ay - k), (a, ay), (a + k, ay + k)]]
        lines.append([(b - k, ay - k), (b, ay), (b - k, ay + k)])
    d = " ".join(
        " ".join(f"{'L' if i else 'M'} {_xy(p, 0, 0)}" for i, p in enumerate(line))
        for line in lines
    )
    return f'    <path d="{d}" fill="none" stroke="#0000ff" stroke-width="0.2"/>'


def _label(piece: Piece, x: float, y: float, w: float, h: float) -> list[str]:
    """Name, cut quantity and grain arrow, drawn on GUIDE."""
    # Start-anchored, right of a vertical grain arrow, so the PDF needs no font metrics.
    tx, ty = fmt(x + w / 4 + LABEL_FONT_MM), y + h / 2
    texts = [(escape(piece.name), ty), (f"Cut {piece.quantity}", ty + LABEL_FONT_MM * 1.25)]
    return [
        *(
            f'    <text x="{tx}" y="{fmt(line_y)}" font-family="sans-serif"'
            f' font-size="{fmt(LABEL_FONT_MM)}" fill="#0000ff">{text}</text>'
            for text, line_y in texts
        ),
        _grain_arrow(piece, x, y, w, h),
    ]


def _circle(centre: Point, r: float, dx: float, dy: float, stroke: str, width: str) -> str:
    """A circle as two half arcs, which the PDF renderer already draws."""
    x, y = centre
    left, right = _xy((x - r, y), dx, dy), _xy((x + r, y), dx, dy)
    d = f"M {left} A {fmt(r)} {fmt(r)} 0 0 1 {right} A {fmt(r)} {fmt(r)} 0 0 1 {left} Z"
    return f'    <path d="{d}" fill="none" stroke="{stroke}" stroke-width="{width}"/>'


def _hole_mark(centre: Point, dx: float, dy: float) -> str:
    """A small circle centred on a stitch hole, for aligning the iron."""
    return _circle(centre, HOLE_MARK_RADIUS_MM, dx, dy, "#00a000", "0.1")


def _tick(tick: Tick, dx: float, dy: float) -> list[str]:
    """A stroke from the edge into the Piece, and its label just beyond the stroke's end."""
    (x, y), (ix, iy) = tick.at, tick.inward
    end = (x + ix * TICK_MM, y + iy * TICK_MM)
    # The label's box, centred on the tick's line, 1 mm beyond its end whichever way it points.
    w, h = len(tick.label) * CAPITAL_WIDTH_EM * TICK_FONT_MM, TICK_FONT_MM
    reach = 1 + abs(ix) * w / 2 + abs(iy) * h / 2
    cx, cy = end[0] + ix * reach, end[1] + iy * reach
    return [
        f'    <path d="M {_xy(tick.at, dx, dy)} L {_xy(end, dx, dy)}"'
        ' fill="none" stroke="#0000ff" stroke-width="0.3"/>',
        f'    <text x="{fmt(cx - w / 2 + dx)}" y="{fmt(cy + h * 0.35 + dy)}"'
        f' font-family="sans-serif" font-size="{fmt(TICK_FONT_MM)}" fill="#0000ff">'
        f"{escape(tick.label)}</text>",
    ]


@dataclass(frozen=True)
class PieceDrawing:
    """One Piece's marks per layer, as SVG elements placed with (0, 0) at its top-left."""

    name: str
    width: float
    height: float
    layers: dict[str, list[str]]


def _draw(
    piece: Piece, holes: list[Point], allowances: list[Path], marks: Marks, x: float, y: float
) -> PieceDrawing:
    """The Piece with its bounding box's top-left at (x, y): outline and cutouts on CUT, stitch
    holes on SCORE, label, Allowance lines (dashed) and orientation marks on GUIDE."""
    path = outline_path(piece.outline)
    min_x, min_y, max_x, max_y = path_bounds(path)
    dx, dy = x - min_x, y - min_y
    width, height = max_x - min_x, max_y - min_y
    layers: dict[str, list[str]] = {layer: [] for layer in LAYERS}
    layers["CUT"] += [
        f'    <path d="{_path_d(cut, dx, dy)}" fill="none" stroke="#ff0000" stroke-width="0.1"/>'
        for cut in [path, *(outline_path(cutout) for cutout in piece.cutouts)]
    ]
    layers["SCORE"] += [_hole_mark(h, dx, dy) for h in holes]
    layers["GUIDE"] += _label(piece, x, y, width, height)
    layers["GUIDE"] += [
        f'    <path d="{_path_d(line, dx, dy, closed=False)}" fill="none" stroke="#0000ff"'
        ' stroke-width="0.2" stroke-dasharray="2 1"/>'
        for line in allowances
    ]
    layers["GUIDE"] += [line for tick in marks.ticks for line in _tick(tick, dx, dy)]
    layers["GUIDE"] += [
        _circle(hole, START_RING_RADIUS_MM, dx, dy, "#0000ff", "0.3") for hole in marks.start_holes
    ]
    return PieceDrawing(piece.name, width, height, layers)


def piece_drawings(design: Design, marks: Mapping[str, Marks]) -> list[PieceDrawing]:
    """Each Piece drawn on its own, for placing on printed sheets."""
    holes = holes_by_piece(design)
    allowances = allowance_lines(design)
    return [
        _draw(
            piece,
            holes.get(piece.name, []),
            allowances.get(piece.name, []),
            marks.get(piece.name, Marks()),
            0,
            0,
        )
        for piece in design.pieces
    ]


@dataclass(frozen=True)
class HideLayout:
    """Where the Pattern lays each Piece: Design point (x, y) is drawn at (x + dx, y + dy)."""

    offsets: dict[str, Point]
    width: float
    height: float


def hide_layout(design: Design) -> HideLayout:
    """Pieces left to right, each `MARGIN_MM` apart, their tops `MARGIN_MM` down."""
    offsets: dict[str, Point] = {}
    cursor_x = MARGIN_MM
    tallest = 0.0
    for piece in design.pieces:
        min_x, min_y, max_x, max_y = path_bounds(outline_path(piece.outline))
        offsets[piece.name] = (cursor_x - min_x, MARGIN_MM - min_y)
        cursor_x += max_x - min_x + MARGIN_MM
        tallest = max(tallest, max_y - min_y)
    return HideLayout(offsets, cursor_x, tallest + 2 * MARGIN_MM)


def render_svg(design: Design, marks: Mapping[str, Marks]) -> str:
    """`marks`: each Piece's orientation marks (`leatherwork.scene.orientation`)."""
    layer_content: dict[str, list[str]] = {layer: [] for layer in LAYERS}
    holes = holes_by_piece(design)
    allowances = allowance_lines(design)
    layout = hide_layout(design)
    for piece in design.pieces:
        min_x, min_y, _, _ = path_bounds(outline_path(piece.outline))
        dx, dy = layout.offsets[piece.name]
        own = marks.get(piece.name, Marks())
        drawing = _draw(
            piece,
            holes.get(piece.name, []),
            allowances.get(piece.name, []),
            own,
            min_x + dx,
            min_y + dy,
        )
        for layer in LAYERS:
            layer_content[layer] += drawing.layers[layer]

    width = fmt(layout.width)
    height = fmt(layout.height)
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg"'
        ' xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"'
        f' width="{width}mm" height="{height}mm" viewBox="0 0 {width} {height}">',
    ]
    for layer in LAYERS:
        lines.append(f'  <g id="{layer}" inkscape:label="{layer}" inkscape:groupmode="layer">')
        lines.extend(layer_content[layer])
        lines.append("  </g>")
    lines.append("</svg>")
    return "\n".join(lines) + "\n"
