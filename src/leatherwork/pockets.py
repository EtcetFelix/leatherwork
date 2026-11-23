"""Pockets: how much room each Pocket has inside its Stitch Lines, and how much it needs.

Room is measured in the opening's frame on the opening's Piece: across (along the opening
edge) and deep (away from it, into the Piece). Contents slide in from the opening, so the room
is the clear space a card-shaped rectangle hanging from the opening can fill without crossing a
Stitch Line, which tapered or curved sides narrow as they go down.
"""

import bisect
import itertools
import math
from dataclasses import dataclass

from leatherwork.design import Design, Pocket, Point
from leatherwork.geometry import edge_path, interior_side, inward_normal, point_along
from leatherwork.rules import (
    ID1_CARD_HEIGHT,
    ID1_CARD_THICKNESS,
    ID1_CARD_WIDTH,
    POCKET_CLEARANCE_DEPTH,
    POCKET_CLEARANCE_WIDTH,
    POCKET_STACK_WIDTH,
    Rule,
)
from leatherwork.stitching import SeamLayout, seam_layouts
from leatherwork.tolerances import LENGTH_MM

RULES: tuple[Rule, ...] = (
    ID1_CARD_WIDTH,
    ID1_CARD_HEIGHT,
    ID1_CARD_THICKNESS,
    POCKET_CLEARANCE_WIDTH,
    POCKET_CLEARANCE_DEPTH,
    POCKET_STACK_WIDTH,
)

SAMPLE_SPACING_MM = 0.25
"""How finely Stitch Lines are sampled when measuring a Pocket's room."""


@dataclass(frozen=True)
class PocketFit:
    pocket: Pocket
    stack_mm: float
    width: float
    """Clear room across, from the opening down to the needed depth (or the Pocket's bottom)."""
    depth: float
    """How deep a stack of the needed width (or the widest that fits) reaches from the opening."""
    needed_width: float
    needed_depth: float

    @property
    def fits(self) -> bool:
        wide = self.width >= self.needed_width - LENGTH_MM
        return wide and self.depth >= self.needed_depth - LENGTH_MM


class _Room:
    """Stitch Line samples as (across, deep) in the opening's frame."""

    def __init__(self, points: list[tuple[float, float]]) -> None:
        self.points = points
        self.left = min((u for u, _ in points), default=0.0)
        self.right = max((u for u, _ in points), default=0.0)
        self.depths = sorted({v for _, v in points if v > 0})

    def width(self, depth: float) -> float:
        """The widest gap between Stitch Lines that a rectangle `depth` deep can drop into."""
        across = sorted(u for u, v in self.points if 0 < v < depth)
        return max(b - a for a, b in itertools.pairwise([self.left, *across, self.right]))

    def depth(self, width: float) -> float:
        """How deep a rectangle `width` across can drop before it meets a Stitch Line."""
        # Wider room only ever narrows as it goes deeper, so search the sampled depths.
        fitting = bisect.bisect_left(self.depths, True, key=lambda d: self.width(d) < width)
        return self.depths[fitting - 1] if fitting else 0.0


@dataclass(frozen=True)
class OpeningFrame:
    """A Pocket's opening frame on its Piece, in that Piece's outline coordinates."""

    origin: Point
    across: Point
    """Unit direction along the opening edge."""
    inward: Point
    """Unit direction away from the opening, into the Piece."""

    def at(self, across: float, deep: float) -> Point:
        (ox, oy), (ux, uy), (nx, ny) = self.origin, self.across, self.inward
        return ox + ux * across + nx * deep, oy + uy * across + ny * deep


def _room(design: Design, pocket: Pocket) -> tuple[OpeningFrame, _Room]:
    piece = design.piece(pocket.opening.piece)
    opening = edge_path(piece.loop_of(pocket.opening.edge), pocket.opening.edge)
    (ax, ay), (bx, by) = opening.start, opening.ops[-1].to
    chord = math.dist((ax, ay), (bx, by))
    ux, uy = (bx - ax) / chord, (by - ay) / chord
    nx, ny = inward_normal(interior_side(piece, pocket.opening.edge), (ux, uy))
    points = [
        point_along(line.path, line.length * k / samples)
        for layout in seam_layouts(design)
        if layout.seam.name in pocket.seams
        for line in layout.lines
        if line.piece == piece.name and line.path is not None
        for samples in [max(1, math.ceil(line.length / SAMPLE_SPACING_MM))]
        for k in range(samples + 1)
    ]
    room = _Room(
        [((x - ax) * ux + (y - ay) * uy, (x - ax) * nx + (y - ay) * ny) for x, y in points]
    )
    return OpeningFrame((ax, ay), (ux, uy), (nx, ny)), room


def card_rest(design: Design, pocket: Pocket) -> tuple[OpeningFrame, Point]:
    """Where the contents settle: (across, deep) of the cards' centre in the opening frame,
    centred across the Pocket and resting on its bottom Stitch Line."""
    frame, room = _room(design, pocket)
    bottom = room.depth(ID1_CARD_WIDTH.value)
    return frame, ((room.left + room.right) / 2, bottom - ID1_CARD_HEIGHT.value / 2)


def measure_pocket(design: Design, pocket: Pocket) -> PocketFit:
    _, room = _room(design, pocket)
    stack = pocket.contents.count * ID1_CARD_THICKNESS.value
    needed_width = (
        ID1_CARD_WIDTH.value + stack * POCKET_STACK_WIDTH.value + POCKET_CLEARANCE_WIDTH.value
    )
    needed_depth = ID1_CARD_HEIGHT.value - pocket.reveal + POCKET_CLEARANCE_DEPTH.value
    deepest = room.depths[-1] if room.depths else 0.0
    return PocketFit(
        pocket,
        stack,
        room.width(min(needed_depth, deepest)),
        room.depth(min(needed_width, room.right - room.left)),
        needed_width,
        needed_depth,
    )


def pocket_fits(design: Design) -> list[PocketFit]:
    return [measure_pocket(design, pocket) for pocket in design.pockets]


@dataclass(frozen=True)
class Break:
    """A stretch of a Pocket's boundary, besides its opening, that its Seams leave unstitched:
    two neighbouring Stitch Lines on the opening's Piece stop more than a stitch apart."""

    before: str
    after: str
    """The Seams either side, in the order the Piece's outline runs."""
    start: Point
    end: Point
    """Where their Stitch Lines stop, in the Piece's outline coordinates."""
    gaps: tuple[str, ...]
    """The Pocket's declared Gap edges lying in it; none makes it an accident."""

    @property
    def length(self) -> float:
        return math.dist(self.start, self.end)


@dataclass(frozen=True)
class Closure:
    pocket: Pocket
    breaks: tuple[Break, ...]
    stray_gaps: tuple[str, ...]
    """Declared Gap edges that lie in no break: the Pocket is stitched shut there."""

    @property
    def closed(self) -> bool:
        return not self.stray_gaps and all(found.gaps for found in self.breaks)


def _closure(design: Design, pocket: Pocket, layouts: list[SeamLayout]) -> Closure:
    piece = design.piece(pocket.opening.piece)
    loop = piece.loop_of(pocket.opening.edge)
    first, _ = loop.edge_span(pocket.opening.edge) or (0, 0)

    def place(edge: str) -> int | None:
        """How many segments past the opening's start the edge starts, round its loop."""
        span = loop.edge_span(edge)
        return (span[0] - first) % len(loop.segments) if span else None

    sides = sorted(
        (
            (at, layout, line.path)
            for layout in layouts
            if layout.seam.name in pocket.seams
            for line in layout.lines
            if line.piece == piece.name and line.path is not None
            for at in [place(line.edge)]
            if at is not None
        ),
        key=lambda side: side[0],
    )
    gaps = {gap: place(gap) for gap in pocket.gaps}
    breaks = tuple(
        Break(
            a.seam.name,
            b.seam.name,
            a_path.ops[-1].to,
            b_path.start,
            tuple(gap for gap, at in gaps.items() if at is not None and i < at < j),
        )
        for (i, a, a_path), (j, b, b_path) in itertools.pairwise(sides)
        if math.dist(a_path.ops[-1].to, b_path.start) > a.reach
    )
    declared = {gap for found in breaks for gap in found.gaps}
    return Closure(pocket, breaks, tuple(gap for gap in pocket.gaps if gap not in declared))


def pocket_closures(design: Design) -> list[Closure]:
    """Each Pocket's Stitch Lines walked round its opening's Piece, from the opening back to
    it: where neighbours stop short of each other the Pocket is open."""
    layouts = seam_layouts(design)
    return [_closure(design, pocket, layouts) for pocket in design.pockets]
