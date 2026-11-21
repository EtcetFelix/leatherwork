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
from dataclasses import dataclass

from leatherwork.design import Design, Point
from leatherwork.geometry import (
    ArcTo,
    arc_angles,
    arc_center,
    bounds,
    edge_path,
    inward_normal,
    outline_path,
    path_bounds,
)
from leatherwork.renderers.numbers import number
from leatherwork.renderers.svg import LAYERS, PieceDrawing, piece_drawings
from leatherwork.tolerances import ANGLE_RAD, LENGTH_MM

PT_PER_MM = 72 / 25.4
SHEET_MARGIN_MM = 10.0
FOOTER_MM = 35.0
OVERLAP_MM = 15.0
TEST_SQUARES_MM = {"25 mm": 25.0, "1 in": 25.4}
"""Each printed sheet's scale-check squares by label, smallest first: one per unit a maker
measures in."""
MARK_ARM_MM = 4.0
MARK_SPACING_MM = 40.0
PIECE_GAP_MM = 5.0
DIAGRAM_SCALE_MAX = 0.5
DIAGRAM_FONT_MM = 3.0
DIAGRAM_GAP_MM = 10.0
SEAM_MARK_INSET_MM = 3.0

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
        ops.append(_path_ops(element.attrib["d"]) + "\nS")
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


def _page_content(paper: Paper, views: list[str], number: int, total: int, note: str) -> str:
    """One sheet: each placed Piece clipped to the window, then the frame, test square and
    footer. Page space is mm with y down, matching the SVG."""
    win_w, win_h = paper.window
    m = SHEET_MARGIN_MM
    bottom = paper.height_mm - m
    squares: list[str] = []
    labels: list[str] = []
    x = m
    for text, size in TEST_SQUARES_MM.items():
        y = bottom - size
        squares.append(f"{_num(x)} {_num(y)} {_num(size)} {_num(size)} re S")
        labels.append(f"1 0 0 -1 {_num(x + 2)} {_num(y + 5)} Tm {_pdf_string(text)} Tj")
        x += size + 5
    text_y = bottom - max(TEST_SQUARES_MM.values()) - 2
    label = f"{paper.name} sheet {number} of {total}.{note} Print at 100% / actual size."
    return "\n".join(
        [
            f"q {_num(PT_PER_MM)} 0 0 {_num(-PT_PER_MM)} 0 {_num(paper.height_mm * PT_PER_MM)} cm",
            f"q {_num(m)} {_num(m)} {_num(win_w)} {_num(win_h)} re W n",
            f"1 0 0 1 {_num(m)} {_num(m)} cm",
            *views,
            "Q",
            f"0.5 0.5 0.5 RG 0.1 w {_num(m)} {_num(m)} {_num(win_w)} {_num(win_h)} re S",
            "/TestSquare BMC",
            "0 0 0 RG 0.2 w",
            *squares,
            "EMC",
            "BT /F1 3 Tf",
            *labels,
            f"1 0 0 -1 {_num(m)} {_num(text_y - 4)} Tm",
            f"{_pdf_string(label)} Tj",
            "0 -4 Td (Check scale: each square must measure exactly what it is labelled."
            " Line up the blue crosses where sheets overlap.) Tj",
            "ET",
            "Q",
        ]
    )


def _pdf_document(pages: list[str], paper: Paper) -> bytes:
    """Assemble an uncompressed PDF; object numbers and byte layout depend only on input."""
    page_ids = [4 + 2 * i for i in range(len(pages))]
    media = f"[0 0 {_num(paper.width_mm * PT_PER_MM)} {_num(paper.height_mm * PT_PER_MM)}]"
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{' '.join(f'{p} 0 R' for p in page_ids)}] /Count {len(pages)} >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    for page_id, content in zip(page_ids, pages, strict=True):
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
    return bytes(out)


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
    outline = design.piece(piece_name).outline
    min_x, min_y, _, _ = path_bounds(outline_path(outline))
    path = edge_path(outline, edge)
    [op] = path.ops
    (sx, sy), (ex, ey) = path.start, op.to
    if isinstance(op, ArcTo):
        cx, cy = arc_center(path.start, op)
        a0, sweep = arc_angles(path.start, op)
        mid = a0 + sweep / 2
        mx, my = cx + op.radius * math.cos(mid), cy + op.radius * math.sin(mid)
    else:
        mx, my = (sx + ex) / 2, (sy + ey) / 2
    length = math.dist((sx, sy), (ex, ey))
    normal = inward_normal(outline, ((ex - sx) / length, (ey - sy) / length))
    return (mx - min_x, my - min_y), normal


def _diagram_page(
    design: Design, drawings: list[PieceDrawing], ops: list[str], paper: Paper
) -> str:
    """Page 1: every Piece at reduced scale in one row, each Seam's number marked on the edges
    it joins, and a key listing each Seam's layers. No test square: it is not for cutting."""
    win_w, _ = paper.window
    m = SHEET_MARGIN_MM
    gaps = DIAGRAM_GAP_MM * (len(drawings) - 1)
    scale = min(DIAGRAM_SCALE_MAX, (win_w - gaps) / sum(d.width for d in drawings))
    top = m + 22
    body = [
        "0 0 0 rg",
        _text(m, m + 6, 6, "Assembly diagram - NOT TO SCALE"),
        _text(
            m,
            m + 13,
            DIAGRAM_FONT_MM,
            "An overview of the whole Item. Do not cut from this page: cut from the 1:1 sheets"
            " that follow.",
        ),
    ]
    origins: dict[str, Point] = {}
    x = m
    for drawing, piece_ops in zip(drawings, ops, strict=True):
        origins[drawing.name] = (x, top)
        body += [f"q {_num(scale)} 0 0 {_num(scale)} {_num(x)} {_num(top)} cm", piece_ops, "Q"]
        x += drawing.width * scale + DIAGRAM_GAP_MM
    y = top + max(d.height for d in drawings) * scale + 12
    if design.seams:
        body += [
            "0 0 0 rg",
            _text(m, y, DIAGRAM_FONT_MM * 1.2, "Seams (orange numbers on the Pieces above)"),
            _text(
                m,
                y + 5,
                DIAGRAM_FONT_MM,
                "Number, name, then the layers it stitches together, in the order the Design"
                " lists them.",
            ),
        ]
        y += 6
    for seam_number, seam in enumerate(design.seams, start=1):
        y += DIAGRAM_FONT_MM * 1.6
        layers = " / ".join(f"{e.piece} ({e.edge})" for e in seam.edges)
        line = f"{seam_number} {seam.name}, {len(seam.edges)} layers: {layers}"
        body += ["0 0 0 rg", _text(m, y, DIAGRAM_FONT_MM, line), "0.85 0.35 0 rg"]
        for e in seam.edges:
            (mx, my), (nx, ny) = _edge_middle(design, e.piece, e.edge)
            ox, oy = origins[e.piece]
            # Centre the digit on a point just inside the edge.
            px = ox + mx * scale + nx * SEAM_MARK_INSET_MM - DIAGRAM_FONT_MM * 0.28
            py = oy + my * scale + ny * SEAM_MARK_INSET_MM + DIAGRAM_FONT_MM * 0.36
            body.append(_text(px, py, DIAGRAM_FONT_MM, str(seam_number)))
    footer = (
        f"{paper.name} assembly diagram, not to scale. The 1:1 Pattern starts on the next page."
    )
    return "\n".join(
        [
            "/AssemblyDiagram BMC",
            f"q {_num(PT_PER_MM)} 0 0 {_num(-PT_PER_MM)} 0 {_num(paper.height_mm * PT_PER_MM)} cm",
            *body,
            "0 0 0 rg",
            _text(m, paper.height_mm - m - 15, DIAGRAM_FONT_MM, footer),
            "Q",
            "EMC",
        ]
    )


def render_pdf(design: Design, paper: Paper) -> bytes:
    """Print the assembly diagram, then the Pattern at 1:1 on sheets of `paper`."""
    drawings = piece_drawings(design)
    ops = [_drawing_ops(drawing) for drawing in drawings]
    sheets = layout_sheets(drawings, paper)
    pages: list[str] = [_diagram_page(design, drawings, ops, paper)]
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
        pages.append(_page_content(paper, placed, sheet_number, len(sheets), note))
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


def read_sheets(pdf: bytes) -> list[Sheet]:
    """Measure each 1:1 sheet's test square, alignment marks and placed Pieces from its content;
    the assembly diagram is not a sheet."""
    return [
        _SheetReader().read(raw.decode("latin-1"))
        for raw in _STREAM.findall(pdf)
        if b"/AssemblyDiagram BMC" not in raw
    ]
