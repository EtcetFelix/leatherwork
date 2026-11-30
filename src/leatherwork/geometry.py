"""Geometry: turns Design outlines into drawable paths in mm."""

import itertools
import math
from dataclasses import dataclass, replace

from leatherwork.design import Arc, Outline, Piece, Point, corner_setback
from leatherwork.tolerances import LENGTH_MM, MEET_MM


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


def corner_fillet(
    previous: Point, corner: Point, following: Point, radius: float
) -> tuple[Point, ArcTo]:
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
            enter, arc = corner_fillet(*corner)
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
    """The named edge as drawn: its arcs and lines, the end lines trimmed where rounded corners
    take over."""
    span = outline.edge_span(name)
    assert span is not None, name
    first, last = span
    ops: list[PathOp] = [
        ArcTo(s.to, s.radius, s.clockwise) if isinstance(s, Arc) else LineTo(s.to)
        for s in outline.segments[first : last + 1]
    ]
    path = Path(outline.segment_start(first), ops)
    if outline.edge_closed(name):
        return path
    before = outline.rounded_corner(first - 1) if isinstance(ops[0], LineTo) else None
    after = outline.rounded_corner(last) if isinstance(ops[-1], LineTo) else None
    t0 = corner_setback(*before) if before else 0.0
    t1 = corner_setback(*after) if after else 0.0
    return sub_path(path, t0, path_length(path) - t1)


def _op_length(start: Point, op: PathOp) -> float:
    if isinstance(op, ArcTo):
        return op.radius * abs(arc_angles(start, op)[1])
    return math.dist(start, op.to)


def _along_op(start: Point, op: PathOp, distance: float) -> tuple[Point, Point]:
    """The point `distance` along one op from `start`, and the unit direction of travel there."""
    if isinstance(op, LineTo):
        length = math.dist(start, op.to)
        ux, uy = (op.to[0] - start[0]) / length, (op.to[1] - start[1]) / length
        return (start[0] + ux * distance, start[1] + uy * distance), (ux, uy)
    cx, cy = arc_center(start, op)
    a0, sweep = arc_angles(start, op)
    angle = a0 + math.copysign(distance / op.radius, sweep)
    turn = math.copysign(1, sweep)
    return (
        (cx + op.radius * math.cos(angle), cy + op.radius * math.sin(angle)),
        (-math.sin(angle) * turn, math.cos(angle) * turn),
    )


def _locate(path: Path, distance: float) -> tuple[Point, PathOp, float]:
    """The op `distance` along the path falls in: its start, the op, and how far into it."""
    current = path.start
    for op in path.ops:
        length = _op_length(current, op)
        if distance <= length or op is path.ops[-1]:
            return current, op, min(distance, length)
        distance -= length
        current = op.to
    raise ValueError("an empty path has no points")


def point_along(path: Path, distance: float) -> Point:
    return _along_op(*_locate(path, distance))[0]


def direction_along(path: Path, distance: float) -> Point:
    """Unit direction of travel `distance` along the path."""
    return _along_op(*_locate(path, distance))[1]


def sub_path(path: Path, begin: float, end: float) -> Path:
    """The stretch of `path` from `begin` to `end` along it."""
    ops: list[PathOp] = []
    current, travelled = path.start, 0.0
    start = point_along(path, begin)
    for op in path.ops:
        length = _op_length(current, op)
        if travelled + length > begin + LENGTH_MM / 2 and travelled < end - LENGTH_MM / 2:
            to = op.to if travelled + length <= end else _along_op(current, op, end - travelled)[0]
            ops.append(LineTo(to) if isinstance(op, LineTo) else replace(op, to=to))
        travelled += length
        current = op.to
    return Path(start, ops)


def reversed_path(path: Path) -> Path:
    """The same path travelled from its end back to its start."""
    starts = [path.start, *(op.to for op in path.ops[:-1])]
    ops: list[PathOp] = [
        LineTo(start) if isinstance(op, LineTo) else ArcTo(start, op.radius, not op.clockwise)
        for start, op in zip(reversed(starts), reversed(path.ops), strict=True)
    ]
    return Path(path.ops[-1].to, ops)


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
        total += _op_length(current, op)
        current = op.to
    return total


def bounds(points: list[Point]) -> tuple[float, float, float, float]:
    """(min_x, min_y, max_x, max_y)."""
    xs = [x for x, _ in points]
    ys = [y for _, y in points]
    return min(xs), min(ys), max(xs), max(ys)


def area_mm2(outline: Outline) -> float:
    return abs(signed_area_mm2(outline))


def piece_area_mm2(piece: Piece) -> float:
    """The leather left once the outline and every cutout are cut."""
    return area_mm2(piece.outline) - sum(area_mm2(cutout) for cutout in piece.cutouts)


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


def interior_side(piece: Piece, edge: str) -> int:
    """1 when the Piece lies to the right of travel along its named edge (y down), else -1.
    The Piece lies outside a cutout, so on the other side of it from its own winding."""
    loop = piece.loop_of(edge)
    side = 1 if signed_area_mm2(loop) > 0 else -1
    return side if loop is piece.outline else -side


def inward_normal(side: int, direction: Point) -> Point:
    """The unit normal to a unit `direction` along an edge that points into the Piece, given
    the edge's `interior_side`."""
    return -direction[1] * side, direction[0] * side


ARC_STEP_MM = 1.0
"""Arcs are walked in steps of at most this when an outline is turned into a polygon."""


def walked(path: Path) -> list[Point]:
    """The path as a line of points from its start to its end, arcs walked in steps of at
    most ARC_STEP_MM."""
    points, current = [path.start], path.start
    for op in path.ops:
        if isinstance(op, ArcTo):
            cx, cy = arc_center(current, op)
            a0, sweep = arc_angles(current, op)
            n = max(2, math.ceil(abs(sweep) * op.radius / ARC_STEP_MM))
            points += [
                (
                    cx + op.radius * math.cos(a0 + sweep * k / n),
                    cy + op.radius * math.sin(a0 + sweep * k / n),
                )
                for k in range(1, n)
            ]
        points.append(op.to)
        current = op.to
    return points


def sampled(outline: Outline) -> list[Point]:
    """The outline as a closed polygon, its start not repeated: corners rounded, arcs walked in
    steps of at most ARC_STEP_MM."""
    points = walked(outline_path(outline))
    if math.dist(points[0], points[-1]) <= LENGTH_MM:
        points.pop()
    return points


def _inside(outline: Outline, point: Point) -> bool:
    """Whether a ray from the point crosses the outline's polygon an odd number of times."""
    ring = sampled(outline)
    x, y = point
    crossings = sum(
        1
        for (ax, ay), (bx, by) in zip(ring, ring[1:] + ring[:1], strict=True)
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay)
    )
    return crossings % 2 == 1


def covers(piece: Piece, point: Point) -> bool:
    """Whether the point lies on the Piece's leather, clear of its edges: a point on an edge,
    flush with it, is not covered."""
    if any(distance_to_path(outline_path(loop), point) <= MEET_MM for loop in piece.loops):
        return False
    return _inside(piece.outline, point) and not any(_inside(c, point) for c in piece.cutouts)
