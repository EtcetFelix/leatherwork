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
