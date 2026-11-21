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
