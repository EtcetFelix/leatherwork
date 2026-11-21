"""Master SVG Pattern: true scale, 1 user unit = 1 mm, laser-friendly named layers.

Output must be byte-identical for the same Design: fixed element order, fixed number
formatting, no timestamps or generated IDs.
"""

from xml.sax.saxutils import escape

from leatherwork.design import Design, Piece, Point
from leatherwork.geometry import ArcTo, Path, outline_path, path_bounds

LAYERS = ("CUT", "SCORE", "ENGRAVE", "GUIDE")
MARGIN_MM = 10.0
LABEL_FONT_MM = 4.0
ARROW_HEAD_MM = 1.5


def fmt(value: float) -> str:
    return f"{round(value, 3) + 0.0:.3f}"


def _xy(point: Point, dx: float, dy: float) -> str:
    return f"{fmt(point[0] + dx)} {fmt(point[1] + dy)}"


def _path_d(path: Path, dx: float, dy: float) -> str:
    commands = [f"M {_xy(path.start, dx, dy)}"]
    for op in path.ops:
        if isinstance(op, ArcTo):
            r, sweep = fmt(op.radius), int(op.clockwise)
            commands.append(f"A {r} {r} 0 0 {sweep} {_xy(op.to, dx, dy)}")
        else:
            commands.append(f"L {_xy(op.to, dx, dy)}")
    return " ".join([*commands, "Z"])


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


def render_svg(design: Design) -> str:
    """Lay Pieces out left to right, each `MARGIN_MM` apart: outlines on CUT, labels on GUIDE."""
    layer_content: dict[str, list[str]] = {layer: [] for layer in LAYERS}
    cursor_x = MARGIN_MM
    tallest = 0.0
    for piece in design.pieces:
        path = outline_path(piece.outline)
        min_x, min_y, max_x, max_y = path_bounds(path)
        d = _path_d(path, cursor_x - min_x, MARGIN_MM - min_y)
        layer_content["CUT"].append(
            f'    <path d="{d}" fill="none" stroke="#ff0000" stroke-width="0.1"/>'
        )
        layer_content["GUIDE"] += _label(piece, cursor_x, MARGIN_MM, max_x - min_x, max_y - min_y)
        cursor_x += (max_x - min_x) + MARGIN_MM
        tallest = max(tallest, max_y - min_y)

    width = fmt(cursor_x)
    height = fmt(tallest + 2 * MARGIN_MM)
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
