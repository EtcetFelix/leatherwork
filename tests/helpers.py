import io
import math
import re
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass
from pathlib import Path

from leatherwork.cli import main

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


def read_pdf(path: Path) -> list[PdfPage]:
    """Parse a PDF with pypdf, tracking the CTM so path points come back in page mm."""
    from pypdf import PdfReader
    from pypdf.generic import ContentStream

    reader = PdfReader(path)
    pages: list[PdfPage] = []
    for page in reader.pages:
        box = page.mediabox
        ctm = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
        stack: list[tuple[float, ...]] = []
        tag: str | None = None
        current: list[tuple[float, float]] = []
        paths: list[tuple[str | None, list[tuple[float, float]]]] = []
        texts: list[str] = []
        text_origins: list[tuple[str, tuple[float, float]]] = []
        tm = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)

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
            elif op == b"Tm":
                tm = tuple(nums)
            elif op == b"Td":
                a, b, c, d, e, f = tm
                tx, ty = nums
                tm = (a, b, c, d, a * tx + c * ty + e, b * tx + d * ty + f)
            elif op == b"Tj":
                texts.append(str(operands[0]))
                text_origins.append((str(operands[0]), to_mm(tm[4], tm[5], ctm)))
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
            )
        )
    return pages


def extent(points: list[tuple[float, float]]) -> tuple[float, float]:
    xs = [x for x, _ in points]
    ys = [y for _, y in points]
    return max(xs) - min(xs), max(ys) - min(ys)


def pattern_sheets(path: Path) -> list[PdfPage]:
    """The 1:1 Pattern sheets: every page after the assembly diagram on page 1."""
    return read_pdf(path)[1:]
