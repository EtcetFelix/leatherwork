"""Geometry: turns Design outlines into drawable paths in mm."""

import itertools
import math
from dataclasses import dataclass

from leatherwork.design import Arc, Outline, Point, corner_setback

CLOSE_TOLERANCE_MM = 1e-6


@dataclass(frozen=True)
class LineTo:
    to: Point


@dataclass(frozen=True)
class ArcTo:
    """Minor circular arc; `clockwise` as drawn with y growing downwards."""

    to: Point
    radius: float
    clockwise: bool


PathOp = LineTo | ArcTo


@dataclass(frozen=True)
class Path:
    """A closed-or-open run of path operations starting at `start`."""

    start: Point
    ops: list[PathOp]


def is_closed(outline: Outline) -> bool:
    return math.dist(outline.start, outline.segments[-1].to) <= CLOSE_TOLERANCE_MM


def _fillet(previous: Point, corner: Point, following: Point, radius: float) -> tuple[Point, ArcTo]:
    """Where the fillet leaves the incoming line, and the arc round the corner."""
    t = corner_setback(previous, corner, following, radius)
    a, b = math.dist(previous, corner), math.dist(corner, following)
    ux, uy = (corner[0] - previous[0]) / a, (corner[1] - previous[1]) / a
    vx, vy = (following[0] - corner[0]) / b, (following[1] - corner[1]) / b
    enter = (corner[0] - ux * t, corner[1] - uy * t)
    leave = (corner[0] + vx * t, corner[1] + vy * t)
    return enter, ArcTo(leave, radius, clockwise=ux * vy - uy * vx > 0)


def outline_path(outline: Outline) -> Path:
    """The outline as lines and arcs, with every corner_radius turned into a fillet arc."""
    ops: list[PathOp] = []
    for i, segment in enumerate(outline.segments):
        corner = outline.rounded_corner(i)
        if isinstance(segment, Arc):
            ops.append(ArcTo(segment.to, segment.radius, segment.clockwise))
        elif corner is None:
            ops.append(LineTo(segment.to))
        else:
            enter, arc = _fillet(*corner)
            ops += [LineTo(enter), arc]
    last_corner = outline.rounded_corner(len(outline.segments) - 1)
    start = ops[-1].to if last_corner else outline.start
    return Path(start, ops)


def arc_center(start: Point, arc: ArcTo) -> Point:
    (sx, sy), (ex, ey) = start, arc.to
    chord = math.dist(start, arc.to)
    h = math.sqrt(max(arc.radius**2 - (chord / 2) ** 2, 0.0))
    side = 1 if arc.clockwise else -1
    wx, wy = (ex - sx) / chord, (ey - sy) / chord
    return (sx + ex) / 2 - side * h * wy, (sy + ey) / 2 + side * h * wx


def _arc_extremes(start: Point, arc: ArcTo) -> list[Point]:
    """Points where the arc reaches its furthest left, right, top or bottom."""
    cx, cy = arc_center(start, arc)
    a0 = math.atan2(start[1] - cy, start[0] - cx)
    a1 = math.atan2(arc.to[1] - cy, arc.to[0] - cx)
    if not arc.clockwise:
        a0, a1 = a1, a0
    span = (a1 - a0) % (2 * math.pi)
    return [
        (cx + arc.radius * math.cos(q * math.pi / 2), cy + arc.radius * math.sin(q * math.pi / 2))
        for q in range(4)
        if (q * math.pi / 2 - a0) % (2 * math.pi) <= span
    ]


def path_bounds(path: Path) -> tuple[float, float, float, float]:
    """(min_x, min_y, max_x, max_y), including how far arcs bulge."""
    points = [path.start]
    current = path.start
    for op in path.ops:
        if isinstance(op, ArcTo):
            points += _arc_extremes(current, op)
        points.append(op.to)
        current = op.to
    return bounds(points)


def bounds(points: list[Point]) -> tuple[float, float, float, float]:
    """(min_x, min_y, max_x, max_y)."""
    xs = [x for x, _ in points]
    ys = [y for _, y in points]
    return min(xs), min(ys), max(xs), max(ys)


def area_mm2(outline: Outline) -> float:
    """Enclosed area of a closed outline: shoelace over the path's vertices, plus each arc's
    circular segment. Signed area is positive for clockwise travel (y down), and a clockwise
    arc bulges to the left of travel, so it adds area on a clockwise outline."""
    path = outline_path(outline)
    points = [path.start, *(op.to for op in path.ops)]
    twice = sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in itertools.pairwise(points))
    segments = 0.0
    for start, op in zip(points, path.ops, strict=False):
        if isinstance(op, ArcTo):
            angle = 2 * math.asin(min(1.0, math.dist(start, op.to) / (2 * op.radius)))
            segment = op.radius**2 / 2 * (angle - math.sin(angle))
            segments += segment if op.clockwise else -segment
    return abs(twice / 2 + segments)
