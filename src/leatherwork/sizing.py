"""Hat sizing: how a head opening, the wrapped Piece standing in it and the brim round it
measure up to the head the Design states (docs/research/05 §3 and §7; rules R2-R5, R10, R11,
R14)."""

import math
from dataclasses import dataclass

from leatherwork.construction import Sweatband, sweatbands
from leatherwork.design import Design, Head
from leatherwork.geometry import (
    ArcTo,
    Path,
    distance_to_path,
    edge_path,
    interior_side,
    outline_path,
    path_bounds,
    path_length,
    point_along,
)
from leatherwork.rules import FIT_EASE, HEAD_OPENING_PER_INSET, REGULAR_OVAL
from leatherwork.stitching import SeamLayout, StitchLine, inset_length
from leatherwork.tolerances import MEET_MM
from leatherwork.wrapping import turning


def regular_oval(circumference: float) -> tuple[float, float]:
    """Length and width of the default head (R3): the ellipse of that circumference that is
    REGULAR_OVAL longer than wide. With half-axes a and b, Ramanujan's perimeter
    pi (3 (a + b) - sqrt((3 a + b) (a + 3 b))) is pi (3 m - sqrt(4 m^2 - d^2)) for m = a + b
    and d = a - b, a quadratic in m."""
    q, d = circumference / math.pi, REGULAR_OVAL.value / 2
    m = (6 * q + math.sqrt(16 * q**2 - 20 * d**2)) / 10
    return m + d, m - d


@dataclass(frozen=True)
class Closure:
    """A Seam joining an edge of the wrapped Piece to the Closed Edge that goes round it."""

    layout: SeamLayout
    own: StitchLine
    own_mm: float
    far: StitchLine
    far_mm: float

    @property
    def measured(self) -> str:
        """What each side's length is taken along: a fold-over Seam's sides meet on their
        Stitch Lines (the wrapped Piece's fold), the others edge to edge."""
        return "'s Stitch Line" if self.layout.seam.kind == "fold-over" else ""


@dataclass(frozen=True)
class HeadFit:
    """A head opening, and the wrapped Piece standing in it, against the head it is for."""

    design: Design
    head: Head
    band: Sweatband

    def _edge(self, line: StitchLine) -> Path:
        piece = self.design.piece(line.piece)
        return edge_path(piece.loop_of(line.edge), line.edge)

    @property
    def edge(self) -> Path:
        """The head opening's Closed Edge."""
        return self._edge(self.band.opening)

    @property
    def needed_round(self) -> float:
        """R2: the head meets the sweatband's inner face, and the opening is measured where
        the middle of the wrapped Piece's thickness stands."""
        return (
            self.head.circumference
            + HEAD_OPENING_PER_INSET.value * self.band.inset
            + FIT_EASE.value
        )

    @property
    def size(self) -> tuple[float, float]:
        """The opening's length and width, measured along the Design's axes: an oval drawn
        askew measures short of its length and fails as not an oval."""
        min_x, min_y, max_x, max_y = path_bounds(self.edge)
        width, length = sorted((max_x - min_x, max_y - min_y))
        return length, width

    @property
    def needed_size(self) -> tuple[float, float]:
        """The head's length and width, stated or the regular oval's, moved out like the
        perimeter: a loop moved out by e is 2 e longer and wider."""
        if self.head.length is not None and self.head.width is not None:
            length, width = self.head.length, self.head.width
        else:
            length, width = regular_oval(self.head.circumference)
        return length + 2 * self.band.inset, width + 2 * self.band.inset

    @property
    def radii(self) -> tuple[float, float]:
        """The opening's tightest and flattest arcs: an oval's end and side arcs."""
        radii = [op.radius for op in self.edge.ops if isinstance(op, ArcTo)]
        return min(radii, default=0.0), max(radii, default=0.0)

    def oval_fault(self) -> str | None:
        """Why the opening is not a four-arc oval (R4: 0 < r1 < b < a, k > 0, and the arcs
        meet tangent, which puts their centres r2 - r1 apart), or None when it is one."""
        if not all(isinstance(op, ArcTo) for op in self.edge.ops):
            return "it has straight segments; draw it as end arcs and flatter side arcs"
        (length, width), (r1, r2) = self.size, self.radii
        a, b = length / 2, width / 2
        if not (r1 < b < a and r2 > b):
            return (
                f"it has end arcs {r1:.2f} mm and side arcs {r2:.2f} mm in radius and is "
                f"{length:.2f} x {width:.2f} mm; the end arcs must be tighter than half its "
                "width, the side arcs flatter, and it must be longer than wide"
            )
        gap = abs(math.hypot(a - r1, r2 - b) - (r2 - r1))
        if gap > MEET_MM:
            return (
                f"its end arcs ({r1:.2f} mm) and side arcs ({r2:.2f} mm) are not the two radii "
                f"of one oval {length:.2f} x {width:.2f} mm: their centres are {gap:.3f} mm "
                "off where the arcs would meet tangent"
            )
        return None

    @property
    def closures(self) -> list[Closure]:
        """R10: the wrapped Piece's bottom edge round the opening, and each edge a flat Piece
        closes (a crown top)."""
        wrap = self.band.wrap
        found: list[Closure] = []
        for layout in (self.band.base, *wrap.carried):
            own = next(line for line in layout.lines if line.piece == wrap.piece)
            far = next(line for line in layout.lines if line.piece != wrap.piece)
            if layout.seam.kind == "fold-over":
                piece = self.design.piece(own.piece)
                lengths = inset_length(piece, own.edge, layout.offset), far.length
            else:
                lengths = path_length(self._edge(own)), path_length(self._edge(far))
            found.append(Closure(layout, own, lengths[0], far, lengths[1]))
        return found

    @property
    def crown(self) -> tuple[float, float]:
        """How high the wrapped Piece stands and how far in its top is from the opening. Its
        end edges are rulings, as long as its slant, leaning in by the angle whose sine is its
        bottom edge's turning on the flat Piece over 2 pi (`leatherwork.wrapping`)."""
        row = self.band.bottom
        slant = path_length(self._edge(self.band.wrap.ends.lines[0]))
        side = interior_side(self.design.piece(row.piece), row.edge)
        sin = turning(self._edge(row), side) / (2 * math.pi)
        return slant * math.sqrt(max(0.0, 1 - sin**2)), slant * sin

    @property
    def brim(self) -> tuple[float, float]:
        """The narrowest and widest the Piece round the opening is, from the opening out to
        its outline, measured every mm or closer round the opening."""
        edge, rim = self.edge, outline_path(self.design.piece(self.band.opening.piece).outline)
        length = path_length(edge)
        n = math.ceil(length)
        widths = [distance_to_path(rim, point_along(edge, length * k / n)) for k in range(n)]
        return min(widths), max(widths)


def head_fits(design: Design) -> list[HeadFit]:
    """One for each head opening, once the Design states the head."""
    if design.head is None:
        return []
    return [HeadFit(design, design.head, band) for band in sweatbands(design)]
