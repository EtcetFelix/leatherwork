import io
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


def layer_path_extents(svg_path: Path, layer: str) -> list[tuple[float, float]]:
    """(width, height) in mm of each path on the named layer, scaled via the SVG's viewBox."""
    root = ET.parse(svg_path).getroot()
    _, _, vb_w, vb_h = (float(v) for v in root.attrib["viewBox"].split())
    scale_x = mm(root.attrib["width"]) / vb_w
    scale_y = mm(root.attrib["height"]) / vb_h
    group = next(g for g in root.iter(f"{SVG_NS}g") if g.attrib.get("id") == layer)
    extents: list[tuple[float, float]] = []
    for path in group.iter(f"{SVG_NS}path"):
        nums = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", path.attrib["d"])]
        xs, ys = nums[0::2], nums[1::2]
        extents.append(((max(xs) - min(xs)) * scale_x, (max(ys) - min(ys)) * scale_y))
    return extents


PT_PER_MM = 72 / 25.4


@dataclass(frozen=True)
class PdfPage:
    width_mm: float
    height_mm: float
    # Each stroked subpath, as page points in mm, tagged with the marked-content name around it.
    paths: list[tuple[str | None, list[tuple[float, float]]]]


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
            elif op == b"re":
                x, y, w, h = nums
                corners = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
                current = [to_mm(px, py, ctm) for px, py in corners]
            elif op in (b"S", b"s"):
                paths.append((tag, current))
                current = []
            elif op == b"n":
                current = []
        pages.append(PdfPage(float(box.width) / PT_PER_MM, float(box.height) / PT_PER_MM, paths))
    return pages


def extent(points: list[tuple[float, float]]) -> tuple[float, float]:
    xs = [x for x, _ in points]
    ys = [y for _, y in points]
    return max(xs) - min(xs), max(ys) - min(ys)
