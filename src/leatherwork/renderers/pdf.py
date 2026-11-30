"""Printable PDFs: an assembly diagram, then the Pattern's Pieces at 1:1 on A4 or Letter sheets.

A Piece that fits the printed area is placed whole; one that does not is tiled over sheets
of its own with alignment marks. Checks read the sheets back from the PDF bytes.

Written by hand rather than via Inkscape: Inkscape 1.4 rounds page sizes to whole points,
scales content by ~0.1 %, and stamps a CreationDate, so its output is neither 1:1 nor
deterministic. Output here is uncompressed, with fixed formatting and no dates or IDs.
"""

import math
import re
import xml.etree.ElementTree as ET
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import Enum

from leatherwork.design import Design, Pocket, Point, Seam
from leatherwork.geometry import (
    ArcTo,
    arc_center,
    bounds,
    direction_along,
    edge_path,
    interior_side,
    inward_normal,
    outline_path,
    path_bounds,
    path_length,
    point_along,
)
from leatherwork.renderers.numbers import number
from leatherwork.renderers.svg import LAYERS, PieceDrawing, piece_drawings
from leatherwork.tolerances import ANGLE_RAD, LENGTH_MM
from leatherwork.wrapping import Marks

PT_PER_MM = 72 / 25.4
SHEET_MARGIN_MM = 10.0
FOOTER_MM = 35.0
OVERLAP_MM = 15.0
MARK_ARM_MM = 4.0
MARK_SPACING_MM = 40.0
PIECE_GAP_MM = 5.0
FONT_MM = 3.0
LINE_MM = FONT_MM * 1.4
SQUARE_GAP_MM = 5.0
SQUARE_LABEL_INSET_MM = (2.0, 5.0)
"""Where a test square's label starts, in from its top-left corner."""
SQUARE_TO_TEXT_MM = 2.0
DIAGRAM_SCALE_MAX = 0.5
DIAGRAM_TITLE_FONT_MM = 6.0
TITLE_TO_INTRO_MM = 2.0
DIAGRAM_HEADER_MM = 22.0
"""From the top margin to where the diagram's content starts, below the title lines."""
DIAGRAM_FOOTER_MM = 12.0
DIAGRAM_GAP_MM = 10.0
DIAGRAM_BLOCK_GAP_MM = 4.0
SEAM_MARK_INSET_MM = 3.0
LAYER_BAR_MM = 4.0
"""Room under a layer's name for its bar in the cross-section."""
LAYER_BAR_WIDTH_MM = 0.8

HELVETICA_CAP_HEIGHT = 0.718
HELVETICA_WIDTHS = (
    *(278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278),
    *(556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556),
    *(1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778),
    *(667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556),
    *(333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556),
    *(556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584),
)
"""Advance widths of printable ASCII (from ' ') in Helvetica, per 1000 units of font size, from
Adobe's Core 14 AFM metrics."""
HELVETICA_OTHER_WIDTH = 556
"""Width assumed for any other character: the AFM's default, also the width of '?'."""


@dataclass(frozen=True)
class ScaleSquare:
    """A square printed on every sheet so the maker can check the print scale."""

    label: str
    """Printed inside the square."""
    size_mm: float
    stated: str
    """Its size as the maker reads it off a rule."""


SCALE_SQUARES = (ScaleSquare("25 mm", 25.0, "25.00 mm"), ScaleSquare("1 in", 25.4, "1 in"))
"""One per unit a maker measures in, smallest first."""


class PageKind(Enum):
    """What a PDF page is for; the value prefixes its page label, such as "Sheet 2"."""

    DIAGRAM = "Diagram "
    SHEET = "Sheet "


@dataclass(frozen=True)
class Pdf:
    data: bytes
    pages: tuple[PageKind, ...]
    """What each page is, in page order."""


_SVG_NS = "{http://www.w3.org/2000/svg}"
_CONTAINERS = {f"{_SVG_NS}svg", f"{_SVG_NS}g"}


@dataclass(frozen=True)
class Paper:
    name: str
    width_mm: float
    height_mm: float

    @property
    def window(self) -> tuple[float, float]:
        """Size of the area on each sheet that shows the Pattern."""
        return (
            self.width_mm - 2 * SHEET_MARGIN_MM,
            self.height_mm - 2 * SHEET_MARGIN_MM - FOOTER_MM,
        )


A4 = Paper("A4", 210.0, 297.0)
LETTER = Paper("Letter", 215.9, 279.4)
PAPERS = (A4, LETTER)


def _num(value: float) -> str:
    """PDF operands to 0.0001, finer than the SVG's 0.001 mm so mm-to-point scaling adds no
    visible rounding."""
    return number(value, 4)


def tile_count(length_mm: float, window_mm: float) -> int:
    """Sheets needed along one axis when neighbours overlap by OVERLAP_MM."""
    if length_mm <= window_mm:
        return 1
    return math.ceil((length_mm - window_mm) / (window_mm - OVERLAP_MM)) + 1


def _stroke_rgb(color: str) -> str:
    r, g, b = (int(color[i : i + 2], 16) / 255 for i in (1, 3, 5))
    return f"{_num(r)} {_num(g)} {_num(b)} RG"


def _arc_curves(start: Point, arc: ArcTo) -> list[str]:
    """A circular arc as cubic Béziers of at most 90 degrees each (error < 0.03 % of radius)."""
    cx, cy = arc_center(start, arc)
    a0 = math.atan2(start[1] - cy, start[0] - cx)
    a1 = math.atan2(arc.to[1] - cy, arc.to[0] - cx)
    sweep = (a1 - a0) % (2 * math.pi) if arc.clockwise else -((a0 - a1) % (2 * math.pi))
    pieces = max(1, math.ceil(abs(sweep) / (math.pi / 2) - ANGLE_RAD))
    step = sweep / pieces
    k = 4 / 3 * math.tan(step / 4) * arc.radius
    curves: list[str] = []
    for n in range(pieces):
        a, b = a0 + n * step, a0 + (n + 1) * step
        end = (
            arc.to
            if n == pieces - 1
            else (cx + arc.radius * math.cos(b), cy + arc.radius * math.sin(b))
        )
        points = [
            (
                cx + arc.radius * math.cos(a) - k * math.sin(a),
                cy + arc.radius * math.sin(a) + k * math.cos(a),
            ),
            (end[0] + k * math.sin(b), end[1] - k * math.cos(b)),
            end,
        ]
        curves.append(" ".join(f"{_num(x)} {_num(y)}" for x, y in points) + " c")
    return curves


def _path_ops(d: str) -> str:
    """SVG path data (absolute M/L/A/Z, as the SVG renderer writes it) to PDF path operators."""
    tokens = re.findall(r"[A-Za-z]|-?\d*\.?\d+(?:[eE][-+]?\d+)?", d)
    ops: list[str] = []
    command = ""
    current: Point = (0.0, 0.0)
    i = 0
    while i < len(tokens):
        if tokens[i].isalpha():
            command = tokens[i]
            i += 1
        if command in ("M", "L"):
            ops.append(f"{tokens[i]} {tokens[i + 1]} {'m' if command == 'M' else 'l'}")
            current = (float(tokens[i]), float(tokens[i + 1]))
            i += 2
            command = "L" if command == "M" else command
        elif command == "A":
            rx, ry, rotation, large, sweep, x, y = (float(t) for t in tokens[i : i + 7])
            if rx != ry or rotation != 0 or large != 0:
                raise ValueError("PDF renderer only supports circular minor arcs")
            arc = ArcTo((x, y), rx, clockwise=sweep == 1)
            ops += _arc_curves(current, arc)
            current = arc.to
            i += 7
        elif command == "Z":
            ops.append("h")
        else:
            raise ValueError(f"PDF renderer does not support SVG path command {command!r}")
    return "\n".join(ops)


def _pdf_string(text: str) -> str:
    """A PDF literal string in WinAnsi (cp1252); characters it lacks print as '?'."""
    raw = text.encode("cp1252", "replace").decode("latin-1")
    return "(" + raw.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") + ")"


def _text(x: float, y: float, size: float, text: str) -> str:
    """Helvetica text starting at (x, y); the flipped Tm keeps glyphs upright in y-down mm."""
    return f"BT /F1 {_num(size)} Tf 1 0 0 -1 {_num(x)} {_num(y)} Tm {_pdf_string(text)} Tj ET"


def _text_width(text: str, size: float) -> float:
    units = sum(
        HELVETICA_WIDTHS[ord(c) - 32] if 32 <= ord(c) < 127 else HELVETICA_OTHER_WIDTH for c in text
    )
    return units / 1000 * size


def _wrap(text: str, size: float, width: float) -> list[str]:
    """Break text at spaces into lines no wider than `width`; a word wider than that is
    broken between characters."""
    words: list[str] = []
    for word in text.split(" "):
        while len(word) > 1 and _text_width(word, size) > width:
            fits = (n for n in range(len(word) - 1, 0, -1) if _text_width(word[:n], size) <= width)
            cut = next(fits, 1)
            words.append(word[:cut])
            word = word[cut:]
        words.append(word)
    lines: list[str] = []
    for word in words:
        joined = f"{lines[-1]} {word}" if lines else word
        if lines and _text_width(joined, size) <= width:
            lines[-1] = joined
        else:
            lines.append(word)
    return lines


def _to_page_mm(paper: Paper) -> str:
    """Make page space mm with y down, matching the SVG."""
    return f"q {_num(PT_PER_MM)} 0 0 {_num(-PT_PER_MM)} 0 {_num(paper.height_mm * PT_PER_MM)} cm"


def _page_content(
    paper: Paper, views: list[str], sheet: tuple[int, int], page: tuple[int, int], note: str
) -> str:
    """One 1:1 sheet: each placed Piece clipped to the window, then the frame, test squares and
    footer. `sheet` and `page` are (number, of how many): Pattern sheets and PDF pages."""
    win_w, win_h = paper.window
    m = SHEET_MARGIN_MM
    bottom = paper.height_mm - m
    squares: list[str] = []
    labels: list[str] = []
    x = m
    for square in SCALE_SQUARES:
        size = square.size_mm
        y = bottom - size
        squares.append(f"{_num(x)} {_num(y)} {_num(size)} {_num(size)} re S")
        dx, dy = SQUARE_LABEL_INSET_MM
        labels.append(_text(x + dx, y + dy, FONT_MM, square.label))
        x += size + SQUARE_GAP_MM
    footer = [
        f"{paper.name} Pattern sheet {sheet[0]} of {sheet[1]}, PDF page {page[0]} of {page[1]}."
        f"{note} Print at 100% / actual size.",
        "Check scale: each square must measure exactly what it is labelled. Line up the blue "
        "crosses where sheets overlap.",
    ]
    lines = [line for text in footer for line in _wrap(text, FONT_MM, win_w)]
    last = bottom - max(square.size_mm for square in SCALE_SQUARES) - SQUARE_TO_TEXT_MM
    first = last - LINE_MM * (len(lines) - 1)
    return "\n".join(
        [
            _to_page_mm(paper),
            f"q {_num(m)} {_num(m)} {_num(win_w)} {_num(win_h)} re W n",
            f"1 0 0 1 {_num(m)} {_num(m)} cm",
            *views,
            "Q",
            f"0.5 0.5 0.5 RG 0.1 w {_num(m)} {_num(m)} {_num(win_w)} {_num(win_h)} re S",
            "/TestSquare BMC",
            "0 0 0 RG 0.2 w",
            *squares,
            "EMC",
            "0 0 0 rg",
            *labels,
            *(_text(m, first + n * LINE_MM, FONT_MM, line) for n, line in enumerate(lines)),
            "Q",
        ]
    )


def _page_labels(kinds: list[PageKind]) -> str:
    """Each run of pages of one kind numbered from 1, prefixed by the kind."""
    starts = [i for i, kind in enumerate(kinds) if i == 0 or kinds[i - 1] != kind]
    ranges = " ".join(f"{i} << /S /D /P {_pdf_string(kinds[i].value)} >>" for i in starts)
    return f"<< /Nums [{ranges}] >>"


def _pdf_document(pages: list[tuple[PageKind, str]], paper: Paper) -> Pdf:
    """Assemble an uncompressed PDF; object numbers and byte layout depend only on input."""
    page_ids = [4 + 2 * i for i in range(len(pages))]
    media = f"[0 0 {_num(paper.width_mm * PT_PER_MM)} {_num(paper.height_mm * PT_PER_MM)}]"
    kinds = [kind for kind, _ in pages]
    objects = [
        f"<< /Type /Catalog /Pages 2 0 R /PageLabels {_page_labels(kinds)} >>",
        f"<< /Type /Pages /Kids [{' '.join(f'{p} 0 R' for p in page_ids)}] /Count {len(pages)} >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    for page_id, (_, content) in zip(page_ids, pages, strict=True):
        stream = content.encode("latin-1")
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox {media}"
            f" /Resources << /Font << /F1 3 0 R >> >> /Contents {page_id + 1} 0 R >>"
        )
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{content}\nendstream")
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: list[int] = []
    for object_number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{object_number} 0 obj\n{body}\nendobj\n".encode("latin-1")
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += "".join(f"{o:010d} 00000 n \n" for o in offsets).encode()
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )
    return Pdf(bytes(out), tuple(kinds))


def _text_ops(element: ET.Element) -> str:
    """Start-anchored SVG <text> in Helvetica; the flipped Tm keeps glyphs upright in y-down mm."""
    if element.attrib.get("text-anchor", "start") != "start":
        raise ValueError("PDF renderer only supports start-anchored SVG text")
    fill = _stroke_rgb(element.attrib.get("fill", "#000000")).removesuffix("RG") + "rg"
    x, y = float(element.attrib["x"]), float(element.attrib["y"])
    size = float(element.attrib["font-size"])
    return f"{fill}\n{_text(x, y, size, ''.join(element.itertext()))}"


def _pattern_ops(root: ET.Element) -> str:
    ops: list[str] = []
    for element in root.iter():
        if element.tag in _CONTAINERS:
            continue
        if element.tag == f"{_SVG_NS}text":
            ops.append(_text_ops(element))
            continue
        if element.tag != f"{_SVG_NS}path":
            raise ValueError(f"PDF renderer does not support SVG element {element.tag!r}")
        ops.append(_stroke_rgb(element.attrib.get("stroke", "#000000")))
        ops.append(f"{element.attrib.get('stroke-width', '0.1')} w")
        dash = element.attrib.get("stroke-dasharray")
        stroke = _path_ops(element.attrib["d"]) + "\nS"
        ops.append(f"[{dash}] 0 d\n{stroke}\n[] 0 d" if dash else stroke)
    return "\n".join(ops)


def _cross(x: float, y: float) -> str:
    a = MARK_ARM_MM
    return (
        f"{_num(x - a)} {_num(y)} m {_num(x + a)} {_num(y)} l S\n"
        f"{_num(x)} {_num(y - a)} m {_num(x)} {_num(y + a)} l S"
    )


def _mark_positions(length: float) -> list[float]:
    """Every MARK_SPACING_MM along a strip, or its middle when the Piece is narrower."""
    count = math.ceil(length / MARK_SPACING_MM - 0.5)
    return [MARK_SPACING_MM * (k + 0.5) for k in range(count)] or [length / 2]


def _alignment_marks(width: float, height: float, cols: int, rows: int, paper: Paper) -> str:
    """Crosses down the middle of every overlap strip; each shows on both neighbouring sheets."""
    win_w, win_h = paper.window
    marks: list[str] = []
    for c in range(1, cols):
        x = c * (win_w - OVERLAP_MM) + OVERLAP_MM / 2
        marks += [_cross(x, y) for y in _mark_positions(height)]
    for r in range(1, rows):
        y = r * (win_h - OVERLAP_MM) + OVERLAP_MM / 2
        marks += [_cross(x, y) for x in _mark_positions(width)]
    if not marks:
        return ""
    return "/AlignmentMarks BMC\n0 0 1 RG 0.2 w\n" + "\n".join(marks) + "\nEMC"


@dataclass(frozen=True)
class View:
    """A Piece placed on a sheet: its drawing's top-left lands at (x, y) in the window."""

    piece: int
    """Index of the Piece in the Design."""
    x: float
    y: float
    tile: tuple[int, int, int, int] | None = None
    """(row, column, rows, columns) when the Piece is too big for a sheet and is tiled."""


def layout_sheets(drawings: list[PieceDrawing], paper: Paper) -> list[list[View]]:
    """Place each Piece that fits the window whole, packing them in rows across sheets; tile
    each one that does not over sheets of its own, neighbours overlapping by OVERLAP_MM."""
    win_w, win_h = paper.window
    sheets: list[list[View]] = []
    packing: list[View] | None = None
    x = y = row_height = 0.0
    for i, drawing in enumerate(drawings):
        w, h = drawing.width, drawing.height
        if w > win_w or h > win_h:
            cols, rows = tile_count(w, win_w), tile_count(h, win_h)
            sheets += [
                [View(i, -c * (win_w - OVERLAP_MM), -r * (win_h - OVERLAP_MM), (r, c, rows, cols))]
                for r in range(rows)
                for c in range(cols)
            ]
            continue
        if packing is not None and x + w > win_w:
            x, y, row_height = 0.0, y + row_height + PIECE_GAP_MM, 0.0
        if packing is None or y + h > win_h:
            packing = []
            sheets.append(packing)
            x = y = row_height = 0.0
        packing.append(View(i, x, y))
        x += w + PIECE_GAP_MM
        row_height = max(row_height, h)
    return sheets


def _drawing_ops(drawing: PieceDrawing) -> str:
    """The Piece's marks, each non-empty layer tagged with its name."""
    ops: list[str] = []
    for layer in LAYERS:
        elements = "".join(drawing.layers[layer])
        if elements:
            group = ET.fromstring(f'<g xmlns="http://www.w3.org/2000/svg">{elements}</g>')
            ops += [f"/{layer} BMC", _pattern_ops(group), "EMC"]
    return "\n".join(ops)


def _edge_middle(design: Design, piece_name: str, edge: str) -> tuple[Point, Point]:
    """Middle of a Piece's edge, relative to the Piece's top-left, and the unit normal into it."""
    piece = design.piece(piece_name)
    min_x, min_y, _, _ = path_bounds(outline_path(piece.outline))
    path = edge_path(piece.loop_of(edge), edge)
    half = path_length(path) / 2
    mx, my = point_along(path, half)
    normal = inward_normal(interior_side(piece, edge), direction_along(path, half))
    return (mx - min_x, my - min_y), normal


@dataclass(frozen=True)
class _Block:
    """A strip of the assembly diagram, kept whole on one page."""

    height: float
    draw: Callable[[float], list[str]]
    """Its operators, given the page y its top lands at."""


def _text_block(text: str, width: float, size: float = FONT_MM, rgb: str = "0 0 0") -> _Block:
    lines = _wrap(text, size, width)
    step = size * LINE_MM / FONT_MM

    def draw(y: float) -> list[str]:
        x = SHEET_MARGIN_MM
        return [f"{rgb} rg", *(_text(x, y + size + n * step, size, t) for n, t in enumerate(lines))]

    return _Block(len(lines) * step + DIAGRAM_BLOCK_GAP_MM / 2, draw)


def _seam_marks(
    design: Design, origins: dict[str, Point], scale: float, seam_number: int, seam: Seam
) -> list[str]:
    """The Seam's number, centred just inside the middle of each edge it joins."""
    label = str(seam_number)
    half_width = _text_width(label, FONT_MM) / 2
    half_height = HELVETICA_CAP_HEIGHT * FONT_MM / 2
    marks: list[str] = []
    for e in seam.edges:
        (mx, my), (nx, ny) = _edge_middle(design, e.piece, e.edge)
        ox, oy = origins[e.piece]
        x = ox + mx * scale + nx * SEAM_MARK_INSET_MM - half_width
        y = oy + my * scale + ny * SEAM_MARK_INSET_MM + half_height
        marks.append(_text(x, y, FONT_MM, label))
    return marks


def _pieces_block(
    design: Design, drawings: list[PieceDrawing], ops: list[str], width: float, height: float
) -> _Block:
    """Every Piece at reduced scale in one row, each Seam's number on the edges it joins."""
    gaps = DIAGRAM_GAP_MM * (len(drawings) - 1)
    tallest = max(d.height for d in drawings)
    scale = min(
        DIAGRAM_SCALE_MAX, (width - gaps) / sum(d.width for d in drawings), height / tallest
    )

    def draw(top: float) -> list[str]:
        body: list[str] = []
        origins: dict[str, Point] = {}
        x = SHEET_MARGIN_MM
        for drawing, piece_ops in zip(drawings, ops, strict=True):
            origins[drawing.name] = (x, top)
            body += [f"q {_num(scale)} 0 0 {_num(scale)} {_num(x)} {_num(top)} cm", piece_ops, "Q"]
            x += drawing.width * scale + DIAGRAM_GAP_MM
        body.append("0.85 0.35 0 rg")
        for seam_number, seam in enumerate(design.seams, start=1):
            body += _seam_marks(design, origins, scale, seam_number, seam)
        return body

    return _Block(tallest * scale + DIAGRAM_GAP_MM, draw)


def _layer_row(name: str, number: int, span: tuple[float, float], width: float) -> _Block:
    label = _text_block(f"layer {number}: {name}", width)
    start, end = span

    def draw(y: float) -> list[str]:
        bar_y = y + label.height + LAYER_BAR_MM / 2
        return [
            *label.draw(y),
            f"0.3 0.3 0.3 RG {_num(LAYER_BAR_WIDTH_MM)} w",
            f"{_num(start)} {_num(bar_y)} m {_num(end)} {_num(bar_y)} l S",
        ]

    return _Block(label.height + LAYER_BAR_MM, draw)


def _layer_blocks(design: Design, width: float) -> list[_Block]:
    """A cross-section in the Design's Layer Order, front layer at the top, each Pocket marked
    between the layers that hold it."""
    order = design.layer_order
    if order is None:
        return [
            _text_block(
                "Layer Order: not specified in the Design, so how the layers stack is not drawn. "
                "Set layer_order, every Piece from back to front, to draw it.",
                width,
            )
        ]
    spans: dict[str, tuple[float, float]] = {}
    for piece in design.pieces:
        _, min_y, _, max_y = path_bounds(outline_path(piece.outline))
        spans[piece.name] = (min_y, max_y)
    low = min(a for a, _ in spans.values())
    high = max(b for _, b in spans.values())
    scale = min(DIAGRAM_SCALE_MAX, width / (high - low))
    between: dict[int, list[Pocket]] = {}
    for pocket in design.pockets:
        opening = order.index(pocket.opening.piece)
        neighbour = opening - 1 if opening > 0 else opening + 1
        between.setdefault(max(opening, neighbour), []).append(pocket)
    blocks = [
        _text_block(
            "How the layers stack (Layer Order), front at the top: each bar spans its Piece "
            "from its top edge (left) to its bottom edge (right).",
            width,
        )
    ]
    for index in reversed(range(len(order))):
        a, b = spans[order[index]]
        x = SHEET_MARGIN_MM
        span = (x + (a - low) * scale, x + (b - low) * scale)
        blocks.append(_layer_row(order[index], index + 1, span, width))
        for pocket in between.get(index, []):
            text = (
                f"Pocket '{pocket.name}' ({pocket.contents.describe()}) lies here, between "
                f"{order[index - 1]} and {order[index]}; it opens at "
                f"{pocket.opening.piece}:{pocket.opening.edge}."
            )
            blocks.append(_text_block(text, width, rgb="0.85 0.35 0"))
    return blocks


def _key_blocks(design: Design, width: float) -> list[_Block]:
    """Each Seam's number, name and the layers it stitches together."""
    if not design.seams:
        return []
    blocks = [
        _text_block("Seams (orange numbers on the Pieces above)", width, FONT_MM * 1.2),
        _text_block(
            "Number, name, then the layers it stitches together, in the order the Design lists "
            "them.",
            width,
        ),
    ]
    for seam_number, seam in enumerate(design.seams, start=1):
        layers = " / ".join(f"{e.piece} ({e.edge})" for e in seam.edges)
        line = f"{seam_number} {seam.name}, {len(seam.edges)} layers: {layers}"
        blocks.append(_text_block(line, width))
    return blocks


def _paginate(blocks: list[_Block], top: float, bottom: float) -> list[list[str]]:
    """Fill pages from `top`, starting a new page where the next block would pass `bottom`."""
    pages: list[list[str]] = [[]]
    y = top
    for block in blocks:
        if pages[-1] and y + block.height > bottom:
            pages.append([])
            y = top
        pages[-1] += block.draw(y)
        y += block.height
    return pages


def _diagram_bodies(
    design: Design, drawings: list[PieceDrawing], ops: list[str], paper: Paper
) -> list[list[str]]:
    """The assembly diagram's content, split over as many pages as it needs."""
    width, _ = paper.window
    top = SHEET_MARGIN_MM + DIAGRAM_HEADER_MM
    bottom = paper.height_mm - SHEET_MARGIN_MM - DIAGRAM_FOOTER_MM
    blocks = [
        _pieces_block(design, drawings, ops, width, (bottom - top) / 2),
        *_layer_blocks(design, width),
        *_key_blocks(design, width),
    ]
    return _paginate(blocks, top, bottom)


def _diagram_title(paper: Paper, part: tuple[int, int]) -> list[str]:
    width, _ = paper.window
    m = SHEET_MARGIN_MM
    title = "Assembly diagram - NOT TO SCALE"
    if part[1] > 1:
        title += f" (part {part[0]} of {part[1]})"
    intro = (
        "An overview of the whole Item. Do not cut from this page: cut from the 1:1 sheets "
        "that follow."
    )
    lines = _wrap(intro, FONT_MM, width)
    return [
        "0 0 0 rg",
        _text(m, m + DIAGRAM_TITLE_FONT_MM, DIAGRAM_TITLE_FONT_MM, title),
        *(
            _text(
                m, m + DIAGRAM_TITLE_FONT_MM + (n + 1) * LINE_MM + TITLE_TO_INTRO_MM, FONT_MM, line
            )
            for n, line in enumerate(lines)
        ),
    ]


def _diagram_page(
    paper: Paper, body: list[str], part: tuple[int, int], page: tuple[int, int], first_sheet: int
) -> str:
    """One page of the assembly diagram. No test square: it is not for cutting."""
    width, _ = paper.window
    m = SHEET_MARGIN_MM
    footer = (
        f"{paper.name} assembly diagram, not to scale, PDF page {page[0]} of {page[1]}. "
        f"The 1:1 Pattern starts on PDF page {first_sheet}."
    )
    footer_top = paper.height_mm - m - DIAGRAM_FOOTER_MM + LINE_MM
    return "\n".join(
        [
            _to_page_mm(paper),
            *_diagram_title(paper, part),
            *body,
            "0 0 0 rg",
            *(
                _text(m, footer_top + n * LINE_MM, FONT_MM, line)
                for n, line in enumerate(_wrap(footer, FONT_MM, width))
            ),
            "Q",
        ]
    )


def render_pdf(design: Design, paper: Paper, orientation: Mapping[str, Marks]) -> Pdf:
    """Print the assembly diagram, then the Pattern at 1:1 on sheets of `paper`. `orientation`:
    each Piece's orientation marks (`leatherwork.scene.orientation`)."""
    drawings = piece_drawings(design, orientation)
    ops = [_drawing_ops(drawing) for drawing in drawings]
    sheets = layout_sheets(drawings, paper)
    bodies = _diagram_bodies(design, drawings, ops, paper)
    total = len(bodies) + len(sheets)
    pages = [
        (
            PageKind.DIAGRAM,
            _diagram_page(paper, body, (n, len(bodies)), (n, total), len(bodies) + 1),
        )
        for n, body in enumerate(bodies, start=1)
    ]
    for sheet_number, views in enumerate(sheets, start=1):
        placed: list[str] = []
        note = ""
        for view in views:
            drawing = drawings[view.piece]
            marks = ""
            if view.tile:
                row, col, rows, cols = view.tile
                marks = _alignment_marks(drawing.width, drawing.height, cols, rows, paper)
                note = (
                    f" Piece '{drawing.name}', part {row * cols + col + 1} of {rows * cols}"
                    f" (row {row + 1}, column {col + 1})."
                )
            placed += [
                f"/Piece << /Index {view.piece} >> BDC",
                f"q 1 0 0 1 {_num(view.x)} {_num(view.y)} cm",
                ops[view.piece],
                *([marks] if marks else []),
                "Q",
                "EMC",
            ]
        page = (len(bodies) + sheet_number, total)
        pages.append(
            (PageKind.SHEET, _page_content(paper, placed, (sheet_number, len(sheets)), page, note))
        )
    return _pdf_document(pages, paper)


Box = tuple[float, float, float, float]
"""(min_x, min_y, max_x, max_y) in mm on the page."""


@dataclass(frozen=True)
class PiecePrint:
    """Where a Piece's cut outline landed on a sheet, and whether the printed area shows all
    of it."""

    box: Box
    whole: bool


@dataclass(frozen=True)
class Sheet:
    """What a printed sheet carries, measured from the PDF's content stream."""

    test_squares_mm: tuple[tuple[float, float], ...]
    """Width and height of each test square, smallest first."""
    has_alignment_marks: bool
    pieces: dict[int, PiecePrint]
    """By Piece index in the Design."""


_STREAM = re.compile(rb"stream\n(.*?)\nendstream", re.DOTALL)
_TOKEN = re.compile(
    r"\((?:\\.|[^\\()])*\)|<<|>>|\[|\]|/[^\s/<>\[\]()]+|[-+]?(?:\d+\.?\d*|\.\d+)|[A-Za-z'\"*]+"
)
_BEZIER_SAMPLES = 16

Matrix = tuple[float, float, float, float, float, float]


def _union(a: Box | None, b: Box) -> Box:
    if a is None:
        return b
    return min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])


def _inside(inner: Box, outer: Box) -> bool:
    return (
        inner[0] >= outer[0] - LENGTH_MM
        and inner[1] >= outer[1] - LENGTH_MM
        and inner[2] <= outer[2] + LENGTH_MM
        and inner[3] <= outer[3] + LENGTH_MM
    )


class _SheetReader:
    """Follows a content stream's transforms, clipping and marked content, so every stroke
    is measured where it lands on the page."""

    def __init__(self) -> None:
        self.ctm: Matrix = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
        self.clip: Box = (-math.inf, -math.inf, math.inf, math.inf)
        self.saved: list[tuple[Matrix, Box]] = []
        self.tags: list[tuple[str, int | None]] = []
        self.path: list[Point] = []
        self.pending_clip = False
        self.squares: list[Box] = []
        self.marks = False
        self.pieces: dict[int, Box] = {}
        self.cut_off: set[int] = set()

    def page_mm(self, x: float, y: float) -> Point:
        a, b, c, d, e, f = self.ctm
        return (a * x + c * y + e) / PT_PER_MM, (b * x + d * y + f) / PT_PER_MM

    def concat(self, m: list[float]) -> None:
        a, b, c, d, e, f = m
        ca, cb, cc, cd, ce, cf = self.ctm
        self.ctm = (
            a * ca + b * cc,
            a * cb + b * cd,
            c * ca + d * cc,
            c * cb + d * cd,
            e * ca + f * cc + ce,
            e * cb + f * cd + cf,
        )

    def bezier(self, nums: list[float]) -> None:
        x0, y0 = self.path[-1]
        (x1, y1), (x2, y2), (x3, y3) = (self.page_mm(nums[i], nums[i + 1]) for i in (0, 2, 4))
        for k in range(1, _BEZIER_SAMPLES + 1):
            t = k / _BEZIER_SAMPLES
            u = 1 - t
            w = (u**3, 3 * u * u * t, 3 * u * t * t, t**3)
            self.path.append(
                (
                    w[0] * x0 + w[1] * x1 + w[2] * x2 + w[3] * x3,
                    w[0] * y0 + w[1] * y1 + w[2] * y2 + w[3] * y3,
                )
            )

    def end_path(self, stroked: bool) -> None:
        if self.path:
            box = bounds(self.path)
            if self.pending_clip:
                self.clip = (
                    max(self.clip[0], box[0]),
                    max(self.clip[1], box[1]),
                    min(self.clip[2], box[2]),
                    min(self.clip[3], box[3]),
                )
            if stroked:
                self.stroke(box)
        self.path = []
        self.pending_clip = False

    def stroke(self, box: Box) -> None:
        names = [name for name, _ in self.tags]
        if "TestSquare" in names:
            self.squares.append(box)
        elif "AlignmentMarks" in names:
            self.marks = True
        elif "CUT" in names:
            piece = next((i for name, i in reversed(self.tags) if name == "Piece"), None)
            if piece is not None:
                self.pieces[piece] = _union(self.pieces.get(piece), box)
                if not _inside(box, self.clip):
                    self.cut_off.add(piece)

    def operator(self, op: str, operands: list[str]) -> None:
        nums = [float(t) for t in operands if t[0] not in "(/<>[]"]
        match op:
            case "q":
                self.saved.append((self.ctm, self.clip))
            case "Q":
                self.ctm, self.clip = self.saved.pop()
            case "cm":
                self.concat(nums)
            case "m" | "l":
                self.path.append(self.page_mm(nums[0], nums[1]))
            case "c":
                self.bezier(nums)
            case "re":
                x, y, w, h = nums
                corners = ((x, y), (x + w, y), (x + w, y + h), (x, y + h))
                self.path += [self.page_mm(px, py) for px, py in corners]
            case "W":
                self.pending_clip = True
            case "S" | "s":
                self.end_path(stroked=True)
            case "n":
                self.end_path(stroked=False)
            case "BMC":
                self.tags.append((operands[0].lstrip("/"), None))
            case "BDC":
                index = operands[operands.index("/Index") + 1] if "/Index" in operands else None
                self.tags.append((operands[0].lstrip("/"), None if index is None else int(index)))
            case "EMC":
                self.tags.pop()
            case _:
                pass

    def read(self, content: str) -> Sheet:
        operands: list[str] = []
        for token in _TOKEN.findall(content):
            if token[0].isalpha() or token[0] in "'\"":
                self.operator(token, operands)
                operands = []
            else:
                operands.append(token)
        return Sheet(
            tuple(sorted((b[2] - b[0], b[3] - b[1]) for b in self.squares)),
            self.marks,
            {i: PiecePrint(box, i not in self.cut_off) for i, box in self.pieces.items()},
        )


def read_sheets(pdf: Pdf) -> list[Sheet]:
    """Measure each 1:1 sheet's test squares, alignment marks and placed Pieces from its
    content."""
    return [
        _SheetReader().read(raw.decode("latin-1"))
        for raw, kind in zip(_STREAM.findall(pdf.data), pdf.pages, strict=True)
        if kind is PageKind.SHEET
    ]
