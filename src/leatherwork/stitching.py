"""Stitching: each Seam's Stitch Lines and the holes along them, derived from the Design.

A Design never lists holes. Each side of a Seam gets a Stitch Line: its edge moved inward by
the offset and stopped short of each corner where the neighbouring edge's inset meets it, so
every hole is the offset away from the whole outline.
"""

import itertools
import math
from dataclasses import dataclass, replace

from leatherwork.design import Design, Line, Outline, Point, Seam
from leatherwork.geometry import (
    ArcTo,
    LineTo,
    Path,
    arc_angles,
    arc_center,
    edge_path,
    interior_side,
    inward_normal,
)
from leatherwork.rules import (
    HOLE_SPACING_TOLERANCE,
    OZ_TO_MM,
    STITCH_OFFSET_MAX,
    STITCH_OFFSET_MIN,
    THREAD_PER_SEAM_LENGTH,
    THREAD_TAIL_PER_RUN,
)
from leatherwork.tolerances import LENGTH_MM


@dataclass(frozen=True)
class StitchLine:
    """Where one side's stitches go, in its Piece's outline coordinates (mm)."""

    piece: str
    edge: str
    path: Path | None
    """One line or arc; None when the edge is too short to leave any Stitch Line."""
    length: float
    holes: tuple[Point, ...]

    @property
    def spacing(self) -> float | None:
        return self.length / (len(self.holes) - 1) if len(self.holes) > 1 else None


@dataclass(frozen=True)
class SeamLayout:
    seam: Seam
    pitch: float
    offset: float
    stack_mm: float | None
    """Total thickness of the layers sewn together; None if any layer's material is unset."""
    lines: tuple[StitchLine, ...]

    @property
    def stitchable(self) -> bool:
        return all(line.path is not None for line in self.lines)

    @property
    def spacings(self) -> list[float]:
        return [line.spacing or 0.0 for line in self.lines]

    @property
    def off_pitch_pct(self) -> float:
        """How far the side furthest from the Pitch spaces its holes off it."""
        return max(abs(s / self.pitch - 1) for s in self.spacings) * 100

    @property
    def apart_pct(self) -> float:
        """How much wider the widest side's hole spacing is than the narrowest side's."""
        return (max(self.spacings) / min(self.spacings) - 1) * 100

    @property
    def holes_at_pitch(self) -> bool:
        """Every side spaces its holes at the Pitch, and alike, so layers punched together
        line up."""
        tolerance = HOLE_SPACING_TOLERANCE.value
        return self.stitchable and self.off_pitch_pct <= tolerance and self.apart_pct <= tolerance


def _stack_mm(design: Design, seam: Seam) -> float | None:
    materials = [design.material_for(design.piece(ref.piece)) for ref in seam.edges]
    if any(m is None for m in materials):
        return None
    return sum(m.weight_oz * OZ_TO_MM.value for m in materials if m)


def default_offset(stack_mm: float | None) -> float:
    """Stohlman's offset = stack thickness, kept inside Weaver's groover range."""
    if stack_mm is None:
        return STITCH_OFFSET_MIN.value
    return min(STITCH_OFFSET_MAX.value, max(STITCH_OFFSET_MIN.value, stack_mm))


def _tangent(outline: Outline, index: int, at_end: bool) -> Point:
    """Unit direction of travel along segment `index` at its start or end."""
    segment = outline.segments[index]
    start = outline.segment_start(index)
    if isinstance(segment, Line):
        length = math.dist(start, segment.to)
        return (segment.to[0] - start[0]) / length, (segment.to[1] - start[1]) / length
    cx, cy = arc_center(start, ArcTo(segment.to, segment.radius, segment.clockwise))
    px, py = segment.to if at_end else start
    rx, ry = (px - cx) / segment.radius, (py - cy) / segment.radius
    return (-ry, rx) if segment.clockwise else (ry, -rx)


def _corner_trim(outline: Outline, corner: int, offset: float, inward: int) -> float:
    """How far the Stitch Line stops short of the corner after segment `corner`, so the end hole
    lands where the two edges' insets meet: `offset` from both, clear of any rounding."""
    following = (corner + 1) % len(outline.segments)
    ux, uy = _tangent(outline, corner, at_end=True)
    vx, vy = _tangent(outline, following, at_end=False)
    cross = ux * vy - uy * vx
    if cross * inward <= 0:
        return 0.0  # straight on, or turning away from the Piece: nothing to collide with
    turn = math.atan2(abs(cross), ux * vx + uy * vy)
    rounded = outline.rounded_corner(corner)
    radius = rounded[3] if rounded else 0.0
    return max(0.0, offset - radius) * math.tan(turn / 2)


def _inset_edge(outline: Outline, name: str, offset: float) -> tuple[Path | None, float]:
    """The named edge moved `offset` into the Piece and trimmed short of both corners."""
    index = next(i for i, s in enumerate(outline.segments) if s.edge == name)
    edge = edge_path(outline, name)
    [op] = edge.ops
    inward = interior_side(outline)
    if isinstance(op, LineTo):
        nx, ny = inward_normal(outline, _tangent(outline, index, at_end=False))
        nx, ny = nx * offset, ny * offset
        (ax, ay), (bx, by) = edge.start, op.to
        full = Path((ax + nx, ay + ny), [LineTo((bx + nx, by + ny))])
        length = math.dist(edge.start, op.to)
    else:
        cx, cy = arc_center(edge.start, op)
        # A clockwise arc on a clockwise outline bulges outward, so its inset is a tighter circle.
        radius = op.radius - offset * inward * (1 if op.clockwise else -1)
        if radius <= 0:
            return None, 0.0
        scale = radius / op.radius
        a, b = edge.start, op.to
        full = Path(
            (cx + (a[0] - cx) * scale, cy + (a[1] - cy) * scale),
            [ArcTo((cx + (b[0] - cx) * scale, cy + (b[1] - cy) * scale), radius, op.clockwise)],
        )
        length = radius * abs(arc_angles(edge.start, op)[1])
    t0 = _corner_trim(outline, index - 1 if index else len(outline.segments) - 1, offset, inward)
    t1 = _corner_trim(outline, index, offset, inward)
    remaining = length - t0 - t1
    if remaining <= 0:
        return None, remaining
    [full_op] = full.ops
    end = point_along(full, length - t1)
    trimmed = LineTo(end) if isinstance(full_op, LineTo) else replace(full_op, to=end)
    return Path(point_along(full, t0), [trimmed]), remaining


def point_along(path: Path, distance: float) -> Point:
    [op] = path.ops
    if isinstance(op, LineTo):
        (ax, ay), (bx, by) = path.start, op.to
        t = distance / math.dist(path.start, op.to)
        return ax + t * (bx - ax), ay + t * (by - ay)
    cx, cy = arc_center(path.start, op)
    a0, sweep = arc_angles(path.start, op)
    angle = a0 + math.copysign(distance / op.radius, sweep)
    return cx + op.radius * math.cos(angle), cy + op.radius * math.sin(angle)


def seam_layout(design: Design, seam: Seam, pitch: float) -> SeamLayout:
    stack = _stack_mm(design, seam)
    offset = seam.offset or default_offset(stack)
    insets: list[tuple[str, str, Path | None, float]] = []
    for ref in seam.edges:
        outline = design.piece(ref.piece).outline
        path, length = _inset_edge(outline, ref.edge, offset)
        insets.append((ref.piece, ref.edge, path, length))
    # Every side gets the same hole count, chosen from the sides' mean length; each side spreads
    # those holes evenly, so a slightly longer edge gets slightly wider spacing than the Pitch.
    count = 0
    if all(path for _, _, path, _ in insets):
        mean = sum(length for *_, length in insets) / len(insets)
        count = max(2, round(mean / pitch) + 1)
    lines = tuple(
        StitchLine(
            piece,
            edge,
            path,
            length,
            tuple(point_along(path, length * k / (count - 1)) for k in range(count))
            if path
            else (),
        )
        for piece, edge, path, length in insets
    )
    return SeamLayout(seam, pitch, offset, stack, lines)


def seam_layouts(design: Design) -> list[SeamLayout]:
    if design.stitching is None:
        return []
    return [seam_layout(design, seam, design.stitching.pitch) for seam in design.stitching.seams]


def _same_hole(a: Point, b: Point) -> bool:
    return math.dist(a, b) <= LENGTH_MM


def holes_by_piece(design: Design) -> dict[str, list[Point]]:
    """Each Piece's stitch holes; a hole where two Seams meet is listed once."""
    holes: dict[str, list[Point]] = {}
    for layout in seam_layouts(design):
        for line in layout.lines:
            listed = holes.setdefault(line.piece, [])
            listed += [h for h in line.holes if not any(_same_hole(h, o) for o in listed)]
    return holes


def _junction(a: SeamLayout, b: SeamLayout) -> float | None:
    """How far apart two Seams' nearest end holes are on a Piece they both stitch, if close
    enough for the thread to carry on from one to the other: within a stitch, so they are one
    continuous run. Zero when they share the hole."""
    reach = a.pitch * (1 + HOLE_SPACING_TOLERANCE.value / 100)
    gaps = [
        math.dist(p, q)
        for x in a.lines
        for y in b.lines
        if x.piece == y.piece and x.holes and y.holes
        for p in (x.holes[0], x.holes[-1])
        for q in (y.holes[0], y.holes[-1])
    ]
    nearest = min(gaps, default=math.inf)
    if nearest <= LENGTH_MM:
        return 0.0
    return nearest if nearest <= reach else None


@dataclass(frozen=True)
class StitchRun:
    """Seams stitched end to end with one thread: they share a corner hole, or their end holes
    are a stitch apart (round a rounded corner)."""

    layouts: tuple[SeamLayout, ...]
    junctions: tuple[float, ...]
    """Gap between each meeting pair of Seams' end holes; 0 where they share the hole."""

    @property
    def name(self) -> str:
        return ", ".join(layout.seam.name for layout in self.layouts)

    @property
    def holes(self) -> int:
        """Distinct holes along the run; a shared hole counts once."""
        shared = sum(1 for gap in self.junctions if gap == 0)
        return sum(len(layout.lines[0].holes) for layout in self.layouts) - shared

    @property
    def length(self) -> float:
        """Stitch Line along the run, following each Seam's longest side and across the
        junctions."""
        lines = sum(max(line.length for line in layout.lines) for layout in self.layouts)
        return lines + sum(self.junctions)

    @property
    def thread(self) -> float:
        return self.length * THREAD_PER_SEAM_LENGTH.value + THREAD_TAIL_PER_RUN.value


def stitch_runs(layouts: list[SeamLayout]) -> list[StitchRun]:
    """Group Seams into runs, each listed in Design order, runs in order of their first Seam."""
    groups: list[list[int]] = []
    for i, layout in enumerate(layouts):
        meeting = [g for g in groups if any(_junction(layouts[j], layout) is not None for j in g)]
        merged = sorted([i, *(j for g in meeting for j in g)])
        groups = [g for g in groups if g not in meeting] + [merged]
    runs: list[StitchRun] = []
    for group in sorted(groups):
        members = [layouts[i] for i in group]
        junctions = (_junction(a, b) for a, b in itertools.combinations(members, 2))
        runs.append(StitchRun(tuple(members), tuple(j for j in junctions if j is not None)))
    return runs
