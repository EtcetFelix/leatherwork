"""Printable PDFs: the master SVG Pattern tiled at 1:1 onto A4 or Letter sheets.

Written by hand rather than via Inkscape: Inkscape 1.4 rounds page sizes to whole points,
scales content by ~0.1 %, and stamps a CreationDate, so its output is neither 1:1 nor
deterministic. Output here is uncompressed, with fixed formatting and no dates or IDs.
"""

import math
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass

from leatherwork.design import Point
from leatherwork.geometry import ArcTo, arc_center
from leatherwork.tolerances import ANGLE_RAD

PT_PER_MM = 72 / 25.4
SHEET_MARGIN_MM = 10.0
FOOTER_MM = 35.0
OVERLAP_MM = 15.0
TEST_SQUARE_MM = 25.0
MARK_ARM_MM = 4.0
MARK_SPACING_MM = 40.0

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
    return f"{round(value, 4) + 0.0:.4f}"


def tile_count(length_mm: float, window_mm: float) -> int:
    """Sheets needed along one axis when neighbours overlap by OVERLAP_MM."""
    if length_mm <= window_mm:
        return 1
    return math.ceil((length_mm - window_mm) / (window_mm - OVERLAP_MM)) + 1


def _mm(value: str) -> float:
    if not value.endswith("mm"):
        raise ValueError(f"SVG size {value!r} is not in mm")
    return float(value.removesuffix("mm"))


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


def _text_ops(element: ET.Element) -> str:
    """Start-anchored SVG <text> in Helvetica; the flipped Tm keeps glyphs upright in y-down mm."""
    if element.attrib.get("text-anchor", "start") != "start":
        raise ValueError("PDF renderer only supports start-anchored SVG text")
    fill = _stroke_rgb(element.attrib.get("fill", "#000000")).removesuffix("RG") + "rg"
    x, y = float(element.attrib["x"]), float(element.attrib["y"])
    size = float(element.attrib["font-size"])
    text = _pdf_string("".join(element.itertext()))
    return f"{fill}\nBT /F1 {_num(size)} Tf 1 0 0 -1 {_num(x)} {_num(y)} Tm {text} Tj ET"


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


def _alignment_marks(width: float, height: float, cols: int, rows: int, paper: Paper) -> str:
    """Crosses down the middle of every overlap strip; each shows on both neighbouring sheets."""
    win_w, win_h = paper.window
    marks: list[str] = []
    for c in range(1, cols):
        x = c * (win_w - OVERLAP_MM) + OVERLAP_MM / 2
        y = MARK_SPACING_MM / 2
        while y < height:
            marks.append(_cross(x, y))
            y += MARK_SPACING_MM
    for r in range(1, rows):
        y = r * (win_h - OVERLAP_MM) + OVERLAP_MM / 2
        x = MARK_SPACING_MM / 2
        while x < width:
            marks.append(_cross(x, y))
            x += MARK_SPACING_MM
    if not marks:
        return ""
    return "/AlignmentMarks BMC\n0 0 1 RG 0.2 w\n" + "\n".join(marks) + "\nEMC"


def _page_content(
    paper: Paper, pattern: str, marks: str, col: int, row: int, cols: int, rows: int
) -> str:
    win_w, win_h = paper.window
    m = SHEET_MARGIN_MM
    origin_x = col * (win_w - OVERLAP_MM)
    origin_y = row * (win_h - OVERLAP_MM)
    square_y = paper.height_mm - m - TEST_SQUARE_MM
    label = (
        f"{paper.name} sheet {row * cols + col + 1} of {cols * rows} "
        f"(row {row + 1}, column {col + 1}). Print at 100% / actual size."
    )
    return "\n".join(
        [
            # Page space in mm with y down, matching the SVG.
            f"q {_num(PT_PER_MM)} 0 0 {_num(-PT_PER_MM)} 0 {_num(paper.height_mm * PT_PER_MM)} cm",
            f"q {_num(m)} {_num(m)} {_num(win_w)} {_num(win_h)} re W n",
            f"1 0 0 1 {_num(m - origin_x)} {_num(m - origin_y)} cm",
            pattern,
            marks,
            "Q",
            f"0.5 0.5 0.5 RG 0.1 w {_num(m)} {_num(m)} {_num(win_w)} {_num(win_h)} re S",
            "/TestSquare BMC",
            f"0 0 0 RG 0.2 w {_num(m)} {_num(square_y)} {_num(TEST_SQUARE_MM)}"
            f" {_num(TEST_SQUARE_MM)} re S",
            "EMC",
            f"BT /F1 3 Tf 1 0 0 -1 {_num(m + TEST_SQUARE_MM + 5)} {_num(square_y + 10)} Tm",
            f"({label}) Tj",
            "0 -5 Td (The square must measure 25.00 mm. Line up the blue crosses"
            " where sheets overlap.) Tj",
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
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n{body}\nendobj\n".encode("latin-1")
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += "".join(f"{o:010d} 00000 n \n" for o in offsets).encode()
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )
    return bytes(out)


def render_pdf(svg: str, paper: Paper) -> bytes:
    """Tile the master SVG Pattern at 1:1 across sheets of `paper`, left to right, top down."""
    root = ET.fromstring(svg)
    width, height = _mm(root.attrib["width"]), _mm(root.attrib["height"])
    if [float(v) for v in root.attrib["viewBox"].split()] != [0, 0, width, height]:
        raise ValueError("SVG viewBox must map 1 user unit to 1 mm")
    win_w, win_h = paper.window
    cols, rows = tile_count(width, win_w), tile_count(height, win_h)
    pattern = _pattern_ops(root)
    marks = _alignment_marks(width, height, cols, rows, paper)
    pages = [
        _page_content(paper, pattern, marks, col, row, cols, rows)
        for row in range(rows)
        for col in range(cols)
    ]
    return _pdf_document(pages, paper)


@dataclass(frozen=True)
class Sheet:
    """What a printed sheet carries, read back from the PDF bytes."""

    test_square_mm: tuple[float, float] | None
    has_alignment_marks: bool


_STREAM = re.compile(rb"stream\n(.*?)\nendstream", re.DOTALL)
_PAGE_SCALE = re.compile(r"^q (\S+) 0 0 (\S+) 0 \S+ cm")
_SQUARE = re.compile(r"/TestSquare BMC\n.* (\S+) (\S+) re S\nEMC")


def read_sheets(pdf: bytes) -> list[Sheet]:
    """Measure each sheet's test square in mm from its content stream."""
    sheets: list[Sheet] = []
    for raw in _STREAM.findall(pdf):
        content = raw.decode("latin-1")
        scale = _PAGE_SCALE.match(content)
        square = _SQUARE.search(content)
        size = None
        if scale and square:
            sx, sy = abs(float(scale[1])), abs(float(scale[2]))
            size = (
                float(square[1]) * sx / PT_PER_MM,
                float(square[2]) * sy / PT_PER_MM,
            )
        sheets.append(Sheet(size, "/AlignmentMarks BMC" in content))
    return sheets
