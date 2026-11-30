import io
import math
import re
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass
from pathlib import Path

from hypothesis import strategies as st

from leatherwork.cli import main
from leatherwork.renderers.pdf import PageKind

SVG_NS = "{http://www.w3.org/2000/svg}"


@dataclass(frozen=True)
class Run:
    code: int
    out: str
    err: str


def run_cli(*args: str | Path) -> Run:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main([str(a) for a in args])
    return Run(code, out.getvalue(), err.getvalue())


def rectangle_design(width: float, height: float, name: str = "front") -> str:
    return f"""\
name: test item
pieces:
  - name: {name}
    outline:
      start: [0, 0]
      segments:
        - {{type: line, to: [{width}, 0]}}
        - {{type: line, to: [{width}, {height}]}}
        - {{type: line, to: [0, {height}]}}
        - {{type: line, to: [0, 0]}}
"""


def write_design(directory: Path, text: str) -> Path:
    path = directory / "design.yaml"
    path.write_text(text)
    return path


def mm(value: str) -> float:
    assert value.endswith("mm"), value
    return float(value.removesuffix("mm"))


def _arc_samples(
    start: tuple[float, float], end: tuple[float, float], radius: float, sweep: bool
) -> list[tuple[float, float]]:
    """Points along a circular minor arc, read per the SVG spec (sweep 1 = clockwise on screen)."""
    (sx, sy), (ex, ey) = start, end
    chord = math.dist(start, end)
    h = math.sqrt(max(radius**2 - (chord / 2) ** 2, 0.0))
    wx, wy = (ex - sx) / chord, (ey - sy) / chord
    side = 1 if sweep else -1
    cx, cy = (sx + ex) / 2 - side * h * wy, (sy + ey) / 2 + side * h * wx
    a0, a1 = math.atan2(sy - cy, sx - cx), math.atan2(ey - cy, ex - cx)
    delta = (a1 - a0) % (2 * math.pi) if sweep else -((a0 - a1) % (2 * math.pi))
    steps = 2000
    return [
        (
            cx + radius * math.cos(a0 + delta * i / steps),
            cy + radius * math.sin(a0 + delta * i / steps),
        )
        for i in range(steps + 1)
    ]


@dataclass(frozen=True)
class ParsedPath:
    points: list[tuple[float, float]]
    closed: bool
    """True when the path ends with Z and its last drawn point is back at its start."""


def parse_path(d: str) -> ParsedPath:
    """Parse the absolute M/L/A/Z subset the renderer emits; arcs are densely sampled."""
    tokens: list[str] = re.findall(r"[MLAZ]|-?\d+(?:\.\d+)?", d)
    points: list[tuple[float, float]] = []
    i, ends_with_z = 0, False
    while i < len(tokens):
        cmd = tokens[i]
        if cmd in ("M", "L"):
            points.append((float(tokens[i + 1]), float(tokens[i + 2])))
            i += 3
        elif cmd == "A":
            rx, _ry, _rot, large, sweep, x, y = (float(t) for t in tokens[i + 1 : i + 8])
            assert large == 0, "renderer only emits minor arcs"
            points += _arc_samples(points[-1], (x, y), rx, sweep == 1)[1:]
            i += 8
        else:
            assert cmd == "Z" and i == len(tokens) - 1, d
            ends_with_z = True
            i += 1
    closed = ends_with_z and math.dist(points[0], points[-1]) < 0.002
    return ParsedPath(points, closed)


def layer_paths(svg_path: Path, layer: str) -> list[ParsedPath]:
    root = ET.parse(svg_path).getroot()
    group = next(g for g in root.iter(f"{SVG_NS}g") if g.attrib.get("id") == layer)
    return [parse_path(path.attrib["d"]) for path in group.iter(f"{SVG_NS}path")]


def layer_path_extents(svg_path: Path, layer: str) -> list[tuple[float, float]]:
    """(width, height) in mm of each path on the named layer, scaled via the SVG's viewBox."""
    root = ET.parse(svg_path).getroot()
    _, _, vb_w, vb_h = (float(v) for v in root.attrib["viewBox"].split())
    scale_x = mm(root.attrib["width"]) / vb_w
    scale_y = mm(root.attrib["height"]) / vb_h
    extents: list[tuple[float, float]] = []
    for path in layer_paths(svg_path, layer):
        xs = [x for x, _ in path.points]
        ys = [y for _, y in path.points]
        extents.append(((max(xs) - min(xs)) * scale_x, (max(ys) - min(ys)) * scale_y))
    return extents


PT_PER_MM = 72 / 25.4


@dataclass(frozen=True)
class PdfPage:
    width_mm: float
    height_mm: float
    # Each stroked subpath, as page points in mm, tagged with the marked-content name around it.
    paths: list[tuple[str | None, list[tuple[float, float]]]]
    texts: list[str]
    text_origins: list[tuple[str, tuple[float, float]]]
    """Each shown string with where its line starts on the page, in mm."""
    text_ends: list[float]
    """Where each shown string ends across the page in mm, by the Helvetica metrics in pypdf."""
    label: str
    """The page label a PDF viewer shows, such as "Sheet 2"."""


def read_pdf(path: Path) -> list[PdfPage]:
    """Parse a PDF with pypdf, tracking the CTM so path points come back in page mm."""
    from pypdf import PdfReader
    from pypdf._codecs.core_font_metrics import CORE_FONT_METRICS
    from pypdf.generic import ContentStream

    widths = CORE_FONT_METRICS["Helvetica"].character_widths
    reader = PdfReader(path)
    pages: list[PdfPage] = []
    for page, label in zip(reader.pages, reader.page_labels, strict=True):
        box = page.mediabox
        ctm = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
        stack: list[tuple[float, ...]] = []
        tag: str | None = None
        current: list[tuple[float, float]] = []
        paths: list[tuple[str | None, list[tuple[float, float]]]] = []
        texts: list[str] = []
        text_origins: list[tuple[str, tuple[float, float]]] = []
        text_ends: list[float] = []
        tm = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
        font_size = 0.0

        def to_mm(x: float, y: float, m: tuple[float, ...]) -> tuple[float, float]:
            a, b, c, d, e, f = m
            return ((a * x + c * y + e) / PT_PER_MM, (b * x + d * y + f) / PT_PER_MM)

        content = ContentStream(page.get_contents(), reader)
        for operands, op in content.operations:
            nums = [float(v) for v in operands if isinstance(v, int | float)]
            if op == b"q":
                stack.append(ctm)
            elif op == b"Q":
                ctm = stack.pop()
            elif op == b"cm":
                a, b, c, d, e, f = nums
                A, B, C, D, E, F = ctm
                ctm = (
                    a * A + b * C,
                    a * B + b * D,
                    c * A + d * C,
                    c * B + d * D,
                    e * A + f * C + E,
                    e * B + f * D + F,
                )
            elif op == b"BMC":
                tag = str(operands[0]).lstrip("/")
            elif op == b"EMC":
                tag = None
            elif op == b"m":
                current = [to_mm(nums[0], nums[1], ctm)]
            elif op == b"l":
                current.append(to_mm(nums[0], nums[1], ctm))
            elif op == b"c":
                (x0, y0), (x1, y1), (x2, y2), (x3, y3) = [
                    current[-1],
                    *(to_mm(nums[i], nums[i + 1], ctm) for i in (0, 2, 4)),
                ]
                for t in (i / 200 for i in range(1, 201)):
                    u = 1 - t
                    w = (u**3, 3 * u * u * t, 3 * u * t * t, t**3)
                    current.append(
                        (
                            w[0] * x0 + w[1] * x1 + w[2] * x2 + w[3] * x3,
                            w[0] * y0 + w[1] * y1 + w[2] * y2 + w[3] * y3,
                        )
                    )
            elif op == b"Tf":
                font_size = nums[0]
            elif op == b"Tm":
                tm = tuple(nums)
            elif op == b"Td":
                a, b, c, d, e, f = tm
                tx, ty = nums
                tm = (a, b, c, d, a * tx + c * ty + e, b * tx + d * ty + f)
            elif op == b"Tj":
                text = str(operands[0])
                texts.append(text)
                origin = to_mm(tm[4], tm[5], ctm)
                text_origins.append((text, origin))
                advance = sum(widths.get(ch, widths["default"]) for ch in text) / 1000 * font_size
                vx, vy = advance * tm[0], advance * tm[1]
                text_ends.append(origin[0] + (ctm[0] * vx + ctm[2] * vy) / PT_PER_MM)
            elif op == b"re":
                x, y, w, h = nums
                corners = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
                current = [to_mm(px, py, ctm) for px, py in corners]
            elif op in (b"S", b"s"):
                paths.append((tag, current))
                current = []
            elif op == b"n":
                current = []
        pages.append(
            PdfPage(
                float(box.width) / PT_PER_MM,
                float(box.height) / PT_PER_MM,
                paths,
                texts,
                text_origins,
                text_ends,
                label,
            )
        )
    return pages


def extent(points: list[tuple[float, float]]) -> tuple[float, float]:
    xs = [x for x, _ in points]
    ys = [y for _, y in points]
    return max(xs) - min(xs), max(ys) - min(ys)


def pages_of_kind(path: Path, kind: PageKind) -> list[PdfPage]:
    return [page for page in read_pdf(path) if page.label.startswith(kind.value)]


def pattern_sheets(path: Path) -> list[PdfPage]:
    """The 1:1 Pattern sheets, by the page labels the writer gives them."""
    return pages_of_kind(path, PageKind.SHEET)


def diagram_pages(path: Path) -> list[PdfPage]:
    return pages_of_kind(path, PageKind.DIAGRAM)


def render_build_sheet(tmp_path: Path, design_text: str) -> str:
    out_dir = tmp_path / "out"
    result = run_cli("render", write_design(tmp_path, design_text), "-o", out_dir)
    assert result.code == 0, result.err
    return (out_dir / "build-sheet.md").read_text()


def section(sheet: str, heading: str) -> str:
    return sheet.split(f"## {heading}\n", 1)[1].split("\n## ", 1)[0]


def step_blocks(sheet: str) -> list[tuple[str, str]]:
    """(title, heading line plus its actions) for each numbered step, in order."""
    blocks: list[tuple[str, str]] = []
    for line in section(sheet, "Steps").splitlines():
        if line[:1].isdigit():
            blocks.append((line.split("**")[1], line + "\n"))
        elif line.startswith("   - "):
            title, text = blocks[-1]
            blocks[-1] = (title, text + line + "\n")
    return blocks


def panel(name: str, width: float, height: float) -> str:
    return f"""\
  - name: {name}
    outline:
      start: [0, 0]
      segments:
        - {{type: line, to: [{width}, 0], edge: top}}
        - {{type: line, to: [{width}, {height}], edge: right}}
        - {{type: line, to: [0, {height}], edge: bottom}}
        - {{type: line, to: [0, 0], edge: left}}
"""


def card_slot(front_width: float = 100, pocket: str = "") -> str:
    """A front panel stitched to a back on three sides; the front's top edge is the opening."""
    seams = "".join(
        f"    - name: {side}\n"
        f"      edges: [{{piece: front, edge: {side}}}, {{piece: back, edge: {side}}}]\n"
        for side in ("left", "bottom", "right")
    )
    pocket = pocket or (
        "  - name: quick slot\n"
        "    opening: {piece: front, edge: top}\n"
        "    seams: [left, bottom, right]\n"
        "    contents: {type: id-1-card, count: 2}\n"
    )
    return f"""\
name: card slot
material: {{tannage: vegetable, weight_oz: 3, temper: firm}}
pieces:
{panel("front", front_width, 60)}{panel("back", front_width, 60)}stitching:
  pitch: 3.38
  seams:
{seams}pockets:
{pocket}"""


def piece(name: str, width: float, height: float, weight_oz: float | None = None) -> str:
    """A rectangle whose right edge is named `right` and left edge `left`."""
    material = (
        f"    material: {{tannage: vegetable, weight_oz: {weight_oz}, temper: firm}}\n"
        if weight_oz
        else ""
    )
    return f"""\
  - name: {name}
{material}    outline:
      start: [0, 0]
      segments:
        - {{type: line, to: [{width}, 0]}}
        - {{type: line, to: [{width}, {height}], edge: right}}
        - {{type: line, to: [0, {height}]}}
        - {{type: line, to: [0, 0], edge: left}}
"""


def two_piece_seam(seam_extra: str = "", front_height: float = 60, back_height: float = 60) -> str:
    return f"""\
name: test item
pieces:
{piece("front", 100, front_height, 3)}{piece("back", 100, back_height, 3)}stitching:
  pitch: 3.38
  seams:
    - name: side
      edges: [{{piece: front, edge: right}}, {{piece: back, edge: left}}]
{seam_extra}"""


def hole_centres(svg: Path) -> list[tuple[float, float]]:
    """Each stitch hole is a small circle on SCORE; its centre is the mean of its samples."""
    centres: list[tuple[float, float]] = []
    for path in layer_paths(svg, "SCORE"):
        xs, ys = [x for x, _ in path.points], [y for _, y in path.points]
        centres.append(((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2))
    return centres


@dataclass(frozen=True)
class GeneratedOutline:
    design: str
    width: float
    height: float


def _corner(radius: float) -> str:
    return f", corner_radius: {radius}" if radius else ""


@st.composite
def outlines(draw: st.DrawFn) -> GeneratedOutline:
    """A box whose corners may be rounded and whose top edge may bulge outward as an arc."""
    mm = st.floats(min_value=10, max_value=300).map(lambda v: round(v, 2))
    w, h = draw(mm), draw(mm)
    x0, y0 = (
        draw(st.floats(min_value=-500, max_value=500).map(lambda v: round(v, 2))) for _ in "xy"
    )
    radius = st.one_of(
        st.just(0.0), st.floats(min_value=0.5, max_value=min(w, h) / 2).map(lambda v: round(v, 2))
    )
    tr, br, bl, tl = (draw(radius) for _ in range(4))
    height = h
    if draw(st.booleans()):
        top_radius = draw(
            st.floats(min_value=w / 2 + 0.01, max_value=4 * w).map(lambda v: round(v, 2))
        )
        top = f"{{type: arc, to: [{x0 + w}, {y0}], radius: {top_radius}, clockwise: true}}"
        tr = tl = 0.0
        height += top_radius - math.sqrt(top_radius**2 - (w / 2) ** 2)
    else:
        top = f"{{type: line, to: [{x0 + w}, {y0}]{_corner(tr)}}}"
    design = f"""\
name: generated
pieces:
  - name: piece
    outline:
      start: [{x0}, {y0}]
      segments:
        - {top}
        - {{type: line, to: [{x0 + w}, {y0 + h}]{_corner(br)}}}
        - {{type: line, to: [{x0}, {y0 + h}]{_corner(bl)}}}
        - {{type: line, to: [{x0}, {y0}]{_corner(tl)}}}
"""
    return GeneratedOutline(design, w, height)
