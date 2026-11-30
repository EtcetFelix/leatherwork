"""Stitching: each Seam's Stitch Lines and the holes along them, derived from the Design.

A Design never lists holes. Each side of a Seam gets a Stitch Line: its edge moved inward by
the offset and stopped short of each corner where the neighbouring edge's inset meets it, so
every hole is the offset away from the whole outline.
"""

import itertools
import math
from dataclasses import dataclass, replace
from typing import Literal

from leatherwork.design import Design, Line, Outline, Piece, Point, Seam
from leatherwork.geometry import (
    ArcTo,
    LineTo,
    Path,
    PathOp,
    arc_center,
    direction_along,
    edge_path,
    interior_side,
    inward_normal,
    path_length,
    point_along,
    sub_path,
)
from leatherwork.rules import (
    BACKING_STRIP_WIDTH,
    BASEBALL_THREAD,
    HOLE_SPACING_TOLERANCE,
    OZ_TO_MM,
    SEAM_STRAIN_MAX,
    STITCH_OFFSET_MAX,
    STITCH_OFFSET_MIN,
    THREAD_LENGTH_MAX,
    THREAD_PASSES_PER_HOLE,
    THREAD_PER_SEAM_LENGTH,
    THREAD_TAIL_PER_RUN,
    Rule,
)
from leatherwork.tolerances import LENGTH_MM


@dataclass(frozen=True)
class StitchLine:
    """Where one side's stitches go, in its Piece's outline coordinates (mm)."""

    piece: str
    edge: str
    path: Path | None
    """Its lines and arcs; None when the edge is too short to leave any Stitch Line."""
    length: float
    closed: bool
    """The edge runs all the way round, so there is a gap after the last hole too."""
    holes: tuple[Point, ...]
    strain: float
    """How much longer or shorter the edge is than its inset at the Stitch Line, over the
    edge: what its Allowance takes up when lapped or turned (2 pi e / P round a Closed Edge)."""
    ring: float | None = None
    """On a Seam round a wrapped Piece's closed-up edge (`ring_sides`), the spacing its holes
    keep all the way round, the gap at the wrapped Piece's ends included; None otherwise."""

    @property
    def spacing(self) -> float | None:
        if self.ring is not None:
            return self.ring
        gaps = len(self.holes) - (0 if self.closed else 1)
        return self.length / gaps if gaps > 0 else None


@dataclass(frozen=True)
class SeamLayout:
    seam: Seam
    pitch: float
    offset: float
    stack_mm: float | None
    """Thickness the stitches pass through: all the layers stacked, or a butt Seam's thickest
    side; None if any layer's material is unset."""
    lines: tuple[StitchLine, ...]

    @property
    def stitchable(self) -> bool:
        return all(line.path is not None for line in self.lines)

    @property
    def reach(self) -> float:
        """The furthest apart two end holes can be for stitching to carry on from one to the
        other: one stitch."""
        return self.pitch * (1 + HOLE_SPACING_TOLERANCE.value / 100)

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
    def spacing_rule(self) -> Rule:
        """How far each side's spacing may stray from the Pitch. A butt Seam's sides are punched
        apart, and on a curve their Stitch Lines differ by the offset's strain (2 pi e round a
        closed curve), so each may stray further; stacked layers are punched together."""
        return HOLE_SPACING_TOLERANCE if self.sides_punched_together else SEAM_STRAIN_MAX

    @property
    def sides_punched_together(self) -> bool:
        return self.seam.kind in ("stacked", "lap")

    @property
    def baseball(self) -> bool:
        return self.seam.kind == "butt"

    @property
    def has_allowance(self) -> bool:
        """Its sides' Allowances are lapped or turned (ADR 0007)."""
        return self.seam.kind in ("lap", "fold-over", "sandwich")

    @property
    def strain_pct(self) -> float:
        """The largest strain any side's Allowance takes up."""
        return max(line.strain for line in self.lines) * 100

    @property
    def holes_at_pitch(self) -> bool:
        """Every side spaces its holes at the Pitch, and stacked layers alike, so holes punched
        through them together line up."""
        tolerance = self.spacing_rule.value
        alike = not self.sides_punched_together or self.apart_pct <= tolerance
        return self.stitchable and self.off_pitch_pct <= tolerance and alike

    @property
    def holes(self) -> int:
        """Holes punched: once through stacked layers, on each side of a butt Seam."""
        lines = self.lines[:1] if self.sides_punched_together else self.lines
        return sum(len(line.holes) for line in lines)

    @property
    def thread_rule(self) -> Rule:
        return BASEBALL_THREAD if self.baseball else THREAD_PER_SEAM_LENGTH

    @property
    def thread(self) -> float:
        """Thread for the Seam alone, without tails. A saddle stitch follows the longest side,
        so a slightly longer edge never runs short; a baseball stitch crosses the join at every
        hole pair."""
        if not self.baseball:
            return max(line.length for line in self.lines) * THREAD_PER_SEAM_LENGTH.value
        stitch = 4 * self.offset + self.pitch
        return len(self.lines[0].holes) * stitch * BASEBALL_THREAD.value


def _stack_mm(design: Design, seam: Seam) -> float | None:
    """Thickness the stitches pass through: every layer stacked, or one side of a butt Seam."""
    materials = [design.material_for(design.piece(ref.piece)) for ref in seam.edges]
    if any(m is None for m in materials):
        return None
    thicknesses = [m.weight_oz * OZ_TO_MM.value for m in materials if m]
    return max(thicknesses) if seam.kind == "butt" else sum(thicknesses)


def default_offset(stack_mm: float | None) -> float:
    """Stohlman's offset = stack thickness, kept inside Weaver's groover range."""
    if stack_mm is None:
        return STITCH_OFFSET_MIN.value
    return min(STITCH_OFFSET_MAX.value, max(STITCH_OFFSET_MIN.value, stack_mm))


@dataclass(frozen=True)
class _InsetLine:
    through: Point
    direction: Point


@dataclass(frozen=True)
class _InsetCircle:
    centre: Point
    radius: float


def _inset_shape(
    outline: Outline, index: int, offset: float, inward: int
) -> _InsetLine | _InsetCircle:
    """The line or circle segment `index` lies on once moved `offset` into the Piece."""
    segment = outline.segments[index]
    start = outline.segment_start(index)
    if isinstance(segment, Line):
        ux, uy = outline.tangent(index, at_end=False)
        nx, ny = inward_normal(inward, (ux, uy))
        return _InsetLine((start[0] + nx * offset, start[1] + ny * offset), (ux, uy))
    arc = ArcTo(segment.to, segment.radius, segment.clockwise)
    return _InsetCircle(
        arc_center(start, arc), arc.radius - offset * inward * (1 if arc.clockwise else -1)
    )


def _meet(a: _InsetLine | _InsetCircle, b: _InsetCircle) -> list[Point]:
    """Where a line or circle crosses circle `b`. Insets that only touch (a half-circle edge
    meeting a line square on) can miss each other by rounding; their closest approach stands in
    for the touching point."""
    (bx, by), r = b.centre, b.radius
    if isinstance(a, _InsetLine):
        (px, py), (ux, uy) = a.through, a.direction
        half = ux * (px - bx) + uy * (py - by)
        root = math.sqrt(max(half**2 - ((px - bx) ** 2 + (py - by) ** 2 - r**2), 0.0))
        return [(px + ux * t, py + uy * t) for t in (-half - root, -half + root)]
    (ax, ay), q = a.centre, a.radius
    d = math.dist(a.centre, b.centre)
    if d == 0:
        return []
    along = (d**2 + q**2 - r**2) / (2 * d)
    across = math.sqrt(max(q**2 - along**2, 0.0))
    ex, ey = (bx - ax) / d, (by - ay) / d
    mx, my = ax + ex * along, ay + ey * along
    return [(mx - ey * across, my + ex * across), (mx + ey * across, my - ex * across)]


def _corner_trim(
    outline: Outline, corner: int, offset: float, inward: int, at_start: bool
) -> float:
    """How far the Stitch Line stops short of the corner after segment `corner`, so the end hole
    lands where the two edges' insets meet: `offset` from both, clear of any rounding. The edge
    is the segment after the corner when `at_start`, else segment `corner` itself."""
    following = (corner + 1) % len(outline.segments)
    ux, uy = outline.tangent(corner, at_end=True)
    vx, vy = outline.tangent(following, at_end=False)
    cross = ux * vy - uy * vx
    if cross * inward <= 0:
        return 0.0  # straight on, or turning away from the Piece: nothing to collide with
    turn = math.atan2(abs(cross), ux * vx + uy * vy)
    rounded = outline.rounded_corner(corner)
    if rounded or all(isinstance(outline.segments[i], Line) for i in (corner, following)):
        radius = rounded[3] if rounded else 0.0
        return max(0.0, offset - radius) * math.tan(turn / 2)
    ours, theirs = (following, corner) if at_start else (corner, following)
    mine = _inset_shape(outline, ours, offset, inward)
    other = _inset_shape(outline, theirs, offset, inward)
    if isinstance(other, _InsetCircle):
        crossings = _meet(mine, other)
    else:
        assert isinstance(mine, _InsetCircle), "two lines take the closed form above"
        crossings = _meet(other, mine)
    corner_point = outline.segments[corner].to
    if isinstance(mine, _InsetLine):
        nx, ny = inward_normal(inward, mine.direction)
        end = (corner_point[0] + nx * offset, corner_point[1] + ny * offset)
    else:
        (cx, cy), scale = mine.centre, mine.radius / math.dist(mine.centre, corner_point)
        end = (cx + (corner_point[0] - cx) * scale, cy + (corner_point[1] - cy) * scale)
    hole = min(crossings, key=lambda p: math.dist(p, end))
    if isinstance(mine, _InsetLine):
        return math.dist(hole, end)
    (cx, cy) = mine.centre
    angle = math.atan2(hole[1] - cy, hole[0] - cx) - math.atan2(end[1] - cy, end[0] - cx)
    return mine.radius * abs(math.remainder(angle, 2 * math.pi))


def _inset_op(start: Point, op: PathOp, offset: float, inward: int) -> tuple[Point, PathOp] | None:
    """One line or arc moved `offset` towards the Piece side `inward`; None if an arc closes up."""
    if isinstance(op, LineTo):
        nx, ny = inward_normal(inward, direction_along(Path(start, [op]), 0))
        shift = (nx * offset, ny * offset)
        return (start[0] + shift[0], start[1] + shift[1]), LineTo(
            (op.to[0] + shift[0], op.to[1] + shift[1])
        )
    cx, cy = arc_center(start, op)
    # An arc bulging away from the Piece (clockwise with the Piece on its right) insets to a
    # tighter circle.
    radius = op.radius - offset * inward * (1 if op.clockwise else -1)
    if radius <= 0:
        return None
    scale = radius / op.radius
    a, b = start, op.to
    return (cx + (a[0] - cx) * scale, cy + (a[1] - cy) * scale), ArcTo(
        (cx + (b[0] - cx) * scale, cy + (b[1] - cy) * scale), radius, op.clockwise
    )


def _full_inset(piece: Piece, name: str, offset: float) -> Path | None:
    """The named edge moved `offset` into the Piece, end to end; None if an arc closes up. Its
    segments meet smoothly, so their insets join end to end."""
    edge = edge_path(piece.loop_of(name), name)
    inward = interior_side(piece, name)
    ops: list[PathOp] = []
    start: Point | None = None
    current = edge.start
    for op in edge.ops:
        inset = _inset_op(current, op, offset, inward)
        if inset is None:
            return None
        start = start or inset[0]
        ops.append(inset[1])
        current = op.to
    assert start is not None
    return Path(start, ops)


def _strain(piece: Piece, name: str, offset: float) -> float:
    full = _full_inset(piece, name, offset)
    edge = path_length(edge_path(piece.loop_of(name), name))
    return 1.0 if full is None else abs(edge - path_length(full)) / edge


def inset_length(piece: Piece, name: str, offset: float) -> float:
    """How long the named edge is moved `offset` into the Piece, end to end, untrimmed: a
    wrapped Piece's fold line once its ends meet. 0 if an arc closes up."""
    full = _full_inset(piece, name, offset)
    return 0.0 if full is None else path_length(full)


def _inset_edge(piece: Piece, name: str, offset: float) -> tuple[Path | None, float, float]:
    """The named edge moved `offset` into the Piece and, unless closed, trimmed short of both
    corners; its length; and how far it is trimmed at its start."""
    outline = piece.loop_of(name)
    inward = interior_side(piece, name)
    full = _full_inset(piece, name, offset)
    if full is None:
        return None, 0.0, 0.0
    length = path_length(full)
    if outline.edge_closed(name):
        return full, length, 0.0
    first, last = outline.edge_span(name) or (0, 0)
    before = first - 1 if first else len(outline.segments) - 1
    t0 = _corner_trim(outline, before, offset, inward, at_start=True)
    t1 = _corner_trim(outline, last, offset, inward, at_start=False)
    remaining = length - t0 - t1
    if remaining <= 0:
        return None, remaining, t0
    return sub_path(full, t0, length - t1), remaining, t0


def ring_sides(design: Design, seam: Seam) -> tuple[int, int] | None:
    """For a Seam joining an edge of a wrapped Piece (not one of its ends) to a Closed Edge:
    which side is the wrapped Piece's and which the Closed Edge. Bent round, the wrapped
    Piece's edge closes up into a ring too, so its holes are placed as a ring's (`_ring`)."""
    if len(seam.edges) != 2:
        return None
    for own, far in ((0, 1), (1, 0)):
        ref, other = seam.edges[own], seam.edges[far]
        ends = design.wrap_seam(ref.piece)
        if (
            ends is not None
            and ends is not seam
            and ref not in ends.edges
            and other.piece != ref.piece
            and design.piece(other.piece).loop_of(other.edge).edge_closed(other.edge)
        ):
            return own, far
    return None


def _ring(
    rounds: list[float], lead: float, tail: float, pitch: float
) -> tuple[int, list[list[float]]]:
    """Where a ring Seam's holes go along each side's Stitch Line. `rounds`: each side's Stitch
    Line all the way round (the wrapped Piece's untrimmed, as it closes up once bent), the
    wrapped Piece's first. Every side spaces its holes evenly round its own ring, half a space
    either side of where the wrapped Piece's ends meet (the start of a Closed Edge, BACK), so
    the sides' holes pair up hole for hole once it is bent, whichever way each runs. Holes
    falling short of the wrapped Piece's trimmed Stitch Line (within `lead` or `tail` of its
    ends) are left out on every side: the gap the ends' own Seam runs up through. Returns
    the spaces round the ring, and each side's holes as distances along it."""
    gaps = max(1, round(sum(rounds) / len(rounds) / pitch))
    wrapped = rounds[0]
    kept = [
        k
        for k in range(gaps)
        if lead - LENGTH_MM <= wrapped * (k + 0.5) / gaps <= wrapped - tail + LENGTH_MM
    ]
    return gaps, [[length * (k + 0.5) / gaps for k in kept] for length in rounds]


def seam_layout(design: Design, seam: Seam, pitch: float) -> SeamLayout:
    stack = _stack_mm(design, seam)
    offset = seam.offset or default_offset(stack)
    insets: list[tuple[str, str, Path | None, float, bool]] = []
    strains: list[float] = []
    leads: list[float] = []
    for ref in seam.edges:
        piece = design.piece(ref.piece)
        path, length, lead = _inset_edge(piece, ref.edge, offset)
        closed = piece.loop_of(ref.edge).edge_closed(ref.edge)
        insets.append((ref.piece, ref.edge, path, length, closed))
        strains.append(_strain(piece, ref.edge, offset))
        leads.append(lead)
    ring = ring_sides(design, seam)
    if ring and all(path for _, _, path, _, _ in insets):
        own, far = ring
        ref = seam.edges[own]
        round_own = inset_length(design.piece(ref.piece), ref.edge, offset)
        lead, length = leads[own], insets[own][3]
        gaps, along = _ring([round_own, insets[far][3]], lead, round_own - lead - length, pitch)
        rounds = {own: round_own, far: insets[far][3]}
        shifts = {own: lead, far: 0.0}
        lines = tuple(
            StitchLine(
                piece,
                edge,
                path,
                length,
                closed,
                tuple(point_along(path, s - shifts[i]) for s in along[0 if i == own else 1])
                if path
                else (),
                strain,
                rounds[i] / gaps,
            )
            for i, ((piece, edge, path, length, closed), strain) in enumerate(
                zip(insets, strains, strict=True)
            )
        )
        return SeamLayout(seam, pitch, offset, stack, lines)
    # Every side gets the same hole count, chosen from the sides' mean length; each side spreads
    # those holes evenly over its own Stitch Line, so a longer side gets wider spacing. A closed
    # side has a gap after its last hole too; with one, every side carries that many holes.
    count = 0
    if all(path for _, _, path, _, _ in insets):
        gaps = max(1, round(sum(length for *_, length, _ in insets) / len(insets) / pitch))
        count = gaps if any(closed for *_, closed in insets) else gaps + 1
    lines = tuple(
        StitchLine(
            piece,
            edge,
            path,
            length,
            closed,
            tuple(
                point_along(path, length * k / (count - (0 if closed else 1))) for k in range(count)
            )
            if path
            else (),
            strain,
        )
        for (piece, edge, path, length, closed), strain in zip(insets, strains, strict=True)
    )
    return SeamLayout(seam, pitch, offset, stack, lines)


@dataclass(frozen=True)
class ThreadLength:
    """One length of thread a run is sewn with."""

    holes: int
    """Holes it sews, a run's holes shared out between its lengths."""
    thread: float
    """Its thread, tails included."""


def thread_lengths(holes: int, thread: float, paired: bool) -> list[ThreadLength]:
    """A run of `holes` holes needing `thread` mm (one set of tails included) cut into the
    fewest lengths of at most THREAD_LENGTH_MAX, each with its own tails and an even share of the
    holes; a baseball stitch's holes are shared out in pairs, one on each side."""
    tail, most = THREAD_TAIL_PER_RUN.value, THREAD_LENGTH_MAX.value
    sewn = thread - tail
    units = holes // 2 if paired else holes
    per_unit = 2 if paired else 1
    for count in range(1, max(units, 1) + 1):
        base, extra = divmod(units, count)
        shares = [(base + (1 if i < extra else 0)) * per_unit for i in range(count)]
        shares[-1] += holes - sum(shares)
        lengths = [ThreadLength(share, sewn * share / holes + tail) for share in shares]
        if max(length.thread for length in lengths) <= most:
            return lengths
    return [ThreadLength(holes, thread)]


def _shortened(line: StitchLine, first: int, last: int) -> StitchLine:
    """`line` without its first `first` and last `last` holes, its Stitch Line stopping at the
    holes left, spaced as before."""
    spacing = line.spacing or 0.0
    assert line.path is not None and not line.closed
    begin, end = first * spacing, line.length - last * spacing
    return replace(
        line,
        path=sub_path(line.path, begin, end),
        length=end - begin,
        holes=line.holes[first : len(line.holes) - last],
    )


def _taken(line: StitchLine, hole: Point, others: list[StitchLine]) -> bool:
    """Another run has a hole where `line` has `hole`."""
    return any(
        other.piece == line.piece and any(_same_hole(hole, h) for h in other.holes)
        for other in others
    )


def _clear_of_other_runs(layouts: list[SeamLayout]) -> list[SeamLayout]:
    """A hole is cut for one stitch, so two Seams sewn as separate runs must not share one. Where
    a Seam whose every side has two ends would end on another run's corner hole on every side,
    it stops a stitch short there; a Seam running round a Closed Edge keeps its holes, since its
    count is fixed by the loop."""
    cleared: list[SeamLayout] = []
    for layout in layouts:
        others = [
            line
            for other in layouts
            if other is not layout
            and not (other.sides_punched_together and layout.sides_punched_together)
            for line in other.lines
        ]
        lines = layout.lines
        if layout.stitchable and not any(line.closed for line in lines):
            drops = [
                (
                    int(_taken(line, line.holes[0], others)),
                    int(_taken(line, line.holes[-1], others)),
                )
                for line in lines
            ]
            if any(sum(d) for d in drops) and len({sum(d) for d in drops}) == 1:
                lines = tuple(_shortened(line, *d) for line, d in zip(lines, drops, strict=True))
        cleared.append(replace(layout, lines=lines))
    return cleared


def seam_layouts(design: Design) -> list[SeamLayout]:
    if design.stitching is None:
        return []
    pitch = design.stitching.pitch
    return _clear_of_other_runs(
        [seam_layout(design, seam, pitch) for seam in design.stitching.seams]
    )


def _base_layout(design: Design, piece: str, layouts: list[SeamLayout]) -> SeamLayout | None:
    """The Seam joining wrapped Piece `piece` to a Cutout it stands in (a brim's head
    opening)."""
    for layout in layouts:
        sides = {line.piece == piece for line in layout.lines}
        far = [line for line in layout.lines if line.piece != piece]
        if sides == {True, False} and any(
            design.piece(line.piece).loop_of(line.edge) is not design.piece(line.piece).outline
            for line in far
        ):
            return layout
    return None


@dataclass(frozen=True)
class SweatbandRow:
    """The row of holes a sweatband is sewn in by, on the wrapped Piece standing in a head
    opening: its own, clear of the Seam joining the two, so no hole carries two stitches."""

    base: SeamLayout
    """The Seam joining the wrapped Piece to the Cutout it stands in."""
    line: StitchLine
    """Parallel to the wrapped Piece's side of `base`, one Stitch Line offset above the backing
    strip's upright half, so it passes through the wrapped Piece and the sweatband only."""

    @property
    def above(self) -> float:
        """How far up from the wrapped Piece's bottom edge the row lies."""
        return self.base.offset + BACKING_STRIP_WIDTH.value / 2

    @property
    def thread(self) -> float:
        return self.line.length * THREAD_PER_SEAM_LENGTH.value + THREAD_TAIL_PER_RUN.value

    @property
    def lengths(self) -> list[ThreadLength]:
        return thread_lengths(len(self.line.holes), self.thread, False)


def sweatband_rows(design: Design, layouts: list[SeamLayout]) -> list[SweatbandRow]:
    """One for each wrapped Piece with a material standing in a Cutout: the hat's sweatband."""
    rows: list[SweatbandRow] = []
    for piece in design.pieces:
        if design.wrap_seam(piece.name) is None or design.material_for(piece) is None:
            continue
        base = _base_layout(design, piece.name, layouts)
        if base is None:
            continue
        own = next(line for line in base.lines if line.piece == piece.name)
        above = base.offset + BACKING_STRIP_WIDTH.value / 2
        path, length, _ = _inset_edge(piece, own.edge, above)
        count = max(1, round(length / base.pitch)) + 1 if path else 0
        holes = (
            tuple(point_along(path, length * k / (count - 1)) for k in range(count)) if path else ()
        )
        rows.append(
            SweatbandRow(base, StitchLine(piece.name, own.edge, path, length, False, holes, 0.0))
        )
    return rows


def allowance_depth(layout: SeamLayout) -> float:
    """How far in from the edge a lapped or turned side's Allowance line lies: on a lap, where
    the other side's edge lands; on a fold-over Seam's first side, the fold at its Stitch Line;
    on a sandwich Seam's flange, the fold where it leaves the layers' edges."""
    return layout.offset * (1 if layout.seam.kind == "fold-over" else 2)


def allowance_lines(design: Design) -> dict[str, list[Path]]:
    """Each Piece's Allowance lines (ADR 0007): both sides of a lap, the first side of a
    fold-over or sandwich Seam."""
    lines: dict[str, list[Path]] = {}
    for layout in seam_layouts(design):
        if not layout.has_allowance:
            continue
        refs = layout.seam.edges if layout.seam.kind == "lap" else layout.seam.edges[:1]
        for ref in refs:
            path, _, _ = _inset_edge(design.piece(ref.piece), ref.edge, allowance_depth(layout))
            if path:
                lines.setdefault(ref.piece, []).append(path)
    return lines


def _same_hole(a: Point, b: Point) -> bool:
    return math.dist(a, b) <= LENGTH_MM


def _distinct_holes(layouts: list[SeamLayout]) -> dict[str, list[Point]]:
    holes: dict[str, list[Point]] = {}
    for layout in layouts:
        for line in layout.lines:
            listed = holes.setdefault(line.piece, [])
            listed += [h for h in line.holes if not any(_same_hole(h, o) for o in listed)]
    return holes


def holes_by_piece(design: Design) -> dict[str, list[Point]]:
    """Each Piece's stitch holes, a sweatband's row among them; a hole where two Seams meet is
    listed once."""
    layouts = seam_layouts(design)
    holes = _distinct_holes(layouts)
    for row in sweatband_rows(design, layouts):
        holes.setdefault(row.line.piece, []).extend(row.line.holes)
    return holes


def _junction(a: SeamLayout, b: SeamLayout) -> float | None:
    """How far apart two Seams' nearest end holes are on a Piece they both stitch, if close
    enough for the thread to carry on from one to the other: within a stitch, so they are one
    continuous run. Zero when they share the hole."""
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
    return nearest if nearest <= a.reach else None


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
        return sum(layout.holes for layout in self.layouts) - shared

    @property
    def stitch(self) -> Literal["saddle", "baseball"]:
        return "baseball" if self.layouts[0].baseball else "saddle"

    @property
    def length(self) -> float:
        """Stitch Line along the run, following each Seam's longest side and across the
        junctions."""
        lines = sum(max(line.length for line in layout.lines) for layout in self.layouts)
        return lines + sum(self.junctions)

    @property
    def thread(self) -> float:
        across = sum(self.junctions) * THREAD_PER_SEAM_LENGTH.value
        return sum(layout.thread for layout in self.layouts) + across + THREAD_TAIL_PER_RUN.value

    @property
    def lengths(self) -> list[ThreadLength]:
        return thread_lengths(self.holes, self.thread, self.stitch == "baseball")


def stitch_runs(layouts: list[SeamLayout]) -> list[StitchRun]:
    """Group Seams into runs, each listed in Design order, runs in order of their first Seam.

    Stacked Seams whose end holes meet are one run. A butt Seam is a run of its own: its
    baseball stitch crosses that one join, so a maker sews each join separately.
    """
    groups: list[list[int]] = []
    for i, layout in enumerate(layouts):
        meeting = [
            g
            for g in groups
            if layout.sides_punched_together
            and all(layouts[j].sides_punched_together for j in g)
            and any(_junction(layouts[j], layout) is not None for j in g)
        ]
        merged = sorted([i, *(j for g in meeting for j in g)])
        groups = [g for g in groups if g not in meeting] + [merged]
    runs: list[StitchRun] = []
    for group in sorted(groups):
        members = [layouts[i] for i in group]
        junctions = (_junction(a, b) for a, b in itertools.combinations(members, 2))
        runs.append(StitchRun(tuple(members), tuple(j for j in junctions if j is not None)))
    return runs


def holes_to_punch(layouts: list[SeamLayout]) -> int:
    """How many holes the maker punches. Stacked layers are punched through together, so a
    run's holes count once; each side of a butt Seam is punched on its own, so every hole on
    every Piece counts, a hole two Seams share once."""
    stacked = [layout for layout in layouts if layout.sides_punched_together]
    apart = [layout for layout in layouts if not layout.sides_punched_together]
    return sum(run.holes for run in stitch_runs(stacked)) + sum(
        len(holes) for holes in _distinct_holes(apart).values()
    )


def holes_shared_between_runs(layouts: list[SeamLayout]) -> dict[str, int]:
    """Per Piece, the holes that two stitching runs both pass through (a corner hole ending one
    butt Seam and starting the next); Pieces with none are left out."""
    apart = [layout for layout in layouts if not layout.sides_punched_together]
    distinct = _distinct_holes(apart)
    listed: dict[str, int] = {}
    for layout in apart:
        for line in layout.lines:
            listed[line.piece] = listed.get(line.piece, 0) + len(line.holes)
    return {
        piece: n - len(distinct[piece]) for piece, n in listed.items() if n > len(distinct[piece])
    }


@dataclass(frozen=True)
class Overload:
    """Holes on one Piece that more stitching runs pass through than the hole is cut for."""

    piece: str
    holes: int
    passes: int
    runs: tuple[str, ...]


def hole_passes(design: Design) -> tuple[int, int, list[Overload]]:
    """How many distinct holes the Item has, the most thread passes any one carries (each run
    through a hole passes its two needles), and the holes carrying more than
    THREAD_PASSES_PER_HOLE, grouped by Piece and the runs sharing them."""
    layouts = seam_layouts(design)
    runs = [
        (run.name, [line for layout in run.layouts for line in layout.lines])
        for run in stitch_runs(layouts)
    ] + [("sweatband", [row.line]) for row in sweatband_rows(design, layouts)]
    found: dict[str, list[tuple[Point, list[str]]]] = {}
    for name, lines in runs:
        for line in lines:
            listed = found.setdefault(line.piece, [])
            for hole in line.holes:
                entry = next((e for e in listed if _same_hole(e[0], hole)), None)
                if entry is None:
                    listed.append((hole, [name]))
                elif name not in entry[1]:
                    entry[1].append(name)
    per_stitch = int(THREAD_PASSES_PER_HOLE.value)
    loads = [(piece, 2 * len(names), tuple(names)) for piece, e in found.items() for _, names in e]
    over: dict[tuple[str, int, tuple[str, ...]], int] = {}
    for load in loads:
        if load[1] > per_stitch:
            over[load] = over.get(load, 0) + 1
    most = max((passes for _, passes, _ in loads), default=0)
    return (
        len(loads),
        most,
        [Overload(piece, n, passes, names) for (piece, passes, names), n in over.items()],
    )
