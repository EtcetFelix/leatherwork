"""Geometry: turns Design outlines into drawable paths in mm."""

import itertools
import math
from dataclasses import dataclass

from leatherwork.design import Arc, Outline, Point, corner_setback
from leatherwork.tolerances import LENGTH_MM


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
    return math.dist(outline.start, outline.segments[-1].to) <= LENGTH_MM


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


def arc_angles(start: Point, arc: ArcTo) -> tuple[float, float]:
    """(start angle, signed sweep) in radians about the arc's centre; positive is clockwise."""
    cx, cy = arc_center(start, arc)
    a0 = math.atan2(start[1] - cy, start[0] - cx)
    a1 = math.atan2(arc.to[1] - cy, arc.to[0] - cx)
    sweep = (a1 - a0) % (2 * math.pi) if arc.clockwise else -((a0 - a1) % (2 * math.pi))
    return a0, sweep


def _on_arc(start: Point, arc: ArcTo, angle: float) -> bool:
    a0, sweep = arc_angles(start, arc)
    return ((angle - a0) * math.copysign(1, sweep)) % (2 * math.pi) <= abs(sweep)


def _arc_extremes(start: Point, arc: ArcTo) -> list[Point]:
    """Points where the arc reaches its furthest left, right, top or bottom."""
    cx, cy = arc_center(start, arc)
    return [
        (cx + arc.radius * math.cos(q * math.pi / 2), cy + arc.radius * math.sin(q * math.pi / 2))
        for q in range(4)
        if _on_arc(start, arc, q * math.pi / 2)
    ]


def distance_to_path(path: Path, point: Point) -> float:
    """Shortest distance from `point` to any line or arc of `path`."""
    nearest = math.inf
    current = path.start
    for op in path.ops:
        if isinstance(op, ArcTo):
            cx, cy = arc_center(current, op)
            if _on_arc(current, op, math.atan2(point[1] - cy, point[0] - cx)):
                d = abs(math.dist(point, (cx, cy)) - op.radius)
            else:
                d = min(math.dist(point, current), math.dist(point, op.to))
        else:
            (ax, ay), (bx, by) = current, op.to
            length2 = (bx - ax) ** 2 + (by - ay) ** 2
            t = ((point[0] - ax) * (bx - ax) + (point[1] - ay) * (by - ay)) / (length2 or 1)
            t = min(1.0, max(0.0, t))
            d = math.dist(point, (ax + t * (bx - ax), ay + t * (by - ay)))
        nearest = min(nearest, d)
        current = op.to
    return nearest


def edge_path(outline: Outline, name: str) -> Path:
    """The named edge as drawn: an arc, or a line trimmed where rounded corners take over."""
    i = next(i for i, s in enumerate(outline.segments) if s.edge == name)
    segment = outline.segments[i]
    start = outline.segment_start(i)
    if isinstance(segment, Arc):
        return Path(start, [ArcTo(segment.to, segment.radius, segment.clockwise)])
    end = segment.to
    length = math.dist(start, end)
    ux, uy = (end[0] - start[0]) / length, (end[1] - start[1]) / length
    before = outline.rounded_corner(i - 1)
    after = outline.rounded_corner(i)
    t0 = corner_setback(*before) if before else 0.0
    t1 = corner_setback(*after) if after else 0.0
    return Path(
        (start[0] + ux * t0, start[1] + uy * t0), [LineTo((end[0] - ux * t1, end[1] - uy * t1))]
    )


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


def path_length(path: Path) -> float:
    total, current = 0.0, path.start
    for op in path.ops:
        if isinstance(op, ArcTo):
            total += op.radius * abs(arc_angles(current, op)[1])
        else:
            total += math.dist(current, op.to)
        current = op.to
    return total


def bounds(points: list[Point]) -> tuple[float, float, float, float]:
    """(min_x, min_y, max_x, max_y)."""
    xs = [x for x, _ in points]
    ys = [y for _, y in points]
    return min(xs), min(ys), max(xs), max(ys)


def area_mm2(outline: Outline) -> float:
    return abs(signed_area_mm2(outline))


def signed_area_mm2(outline: Outline) -> float:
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
    return twice / 2 + segments


def interior_side(outline: Outline) -> int:
    """1 when the Piece lies to the right of travel along its outline (clockwise, y down), else
    -1."""
    return 1 if signed_area_mm2(outline) > 0 else -1


def inward_normal(outline: Outline, direction: Point) -> Point:
    """The unit normal to a unit `direction` along the outline that points into the Piece."""
    side = interior_side(outline)
    return -direction[1] * side, direction[0] * side
