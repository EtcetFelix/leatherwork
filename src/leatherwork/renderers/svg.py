"""Master SVG Pattern: true scale, 1 user unit = 1 mm, laser-friendly named layers.

Output must be byte-identical for the same Design: fixed element order, fixed number
formatting, no timestamps or generated IDs.
"""

from leatherwork.design import Design, Point
from leatherwork.geometry import bounds, outline_points

LAYERS = ("CUT", "SCORE", "ENGRAVE", "GUIDE")
MARGIN_MM = 10.0


def fmt(value: float) -> str:
    return f"{round(value, 3) + 0.0:.3f}"


def _path_d(points: list[Point]) -> str:
    head, *rest = points
    commands = [f"M {fmt(head[0])} {fmt(head[1])}"]
    commands += [f"L {fmt(x)} {fmt(y)}" for x, y in rest]
    return " ".join([*commands, "Z"])


def render_svg(design: Design) -> str:
    """Lay Pieces out left to right, each `MARGIN_MM` apart, and draw outlines on CUT."""
    layer_content: dict[str, list[str]] = {layer: [] for layer in LAYERS}
    cursor_x = MARGIN_MM
    tallest = 0.0
    for piece in design.pieces:
        points = outline_points(piece.outline)
        min_x, min_y, max_x, max_y = bounds(points)
        placed = [(x - min_x + cursor_x, y - min_y + MARGIN_MM) for x, y in points]
        layer_content["CUT"].append(
            f'    <path d="{_path_d(placed)}" fill="none" stroke="#ff0000" stroke-width="0.1"/>'
        )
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
