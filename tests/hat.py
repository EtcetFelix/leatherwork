"""Test Designs for the hat vocabulary: four-arc ovals (quadrarcs), a brim with a head-opening
cutout, a crown side band developed flat from its oval cone, and a crown top.

Geometry follows docs/research/05 §7: Rosin's quadrarc, the per-arc frustum development.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass

Point = tuple[float, float]


@dataclass(frozen=True)
class Oval:
    """A quadrarc centred on (0, 0), long axis along x: end arcs of radius r1 centred at
    (+-h, 0), side arcs of radius r2 centred at (0, -+k)."""

    a: float
    b: float
    r1: float

    @property
    def h(self) -> float:
        return self.a - self.r1

    @property
    def k(self) -> float:
        return (self.h**2 - (self.b - self.r1) ** 2) / (2 * (self.b - self.r1))

    @property
    def r2(self) -> float:
        return self.b + self.k

    @property
    def theta(self) -> float:
        """End-arc half angle."""
        return math.atan2(self.k, self.h)

    @property
    def perimeter(self) -> float:
        return 4 * (self.r1 * self.theta + self.r2 * (math.pi / 2 - self.theta))

    def scaled(self, factor: float) -> "Oval":
        return Oval(self.a * factor, self.b * factor, self.r1 * factor)

    def offset(self, distance: float) -> "Oval":
        """Parallel offset: same centres, every radius grown by `distance`."""
        return Oval(self.a + distance, self.b + distance, self.r1 + distance)

    def arcs(self) -> list[tuple[float, float]]:
        """(radius, sweep) of the five arcs from (a, 0) round, the end arc there split in two."""
        t = self.theta
        return [
            (self.r1, t),
            (self.r2, math.pi - 2 * t),
            (self.r1, 2 * t),
            (self.r2, math.pi - 2 * t),
            (self.r1, t),
        ]

    def segments(self, cx: float, cy: float, edge: str) -> str:
        """YAML segments for the oval, clockwise (y down) from (cx + a, cy), all named `edge`."""
        d = math.hypot(self.h, self.k)
        jx, jy = self.h + self.r1 * self.h / d, self.r1 * self.k / d
        points = [(jx, jy), (-jx, jy), (-jx, -jy), (jx, -jy), (self.a, 0.0)]
        radii = [self.r1, self.r2, self.r1, self.r2, self.r1]
        return "".join(
            f"        - {{type: arc, to: [{cx + x!r}, {cy + y!r}], radius: {r!r}, "
            f"clockwise: true, edge: {edge}}}\n"
            for (x, y), r in zip(points, radii, strict=True)
        )

    def start(self, cx: float, cy: float) -> str:
        return f"[{cx + self.a!r}, {cy!r}]"


REGULAR_OVAL = Oval(99.24, 81.78, 71.38)
"""The research's worked example for a 57 cm head (P = 570.0 mm)."""

HEAD_TO_BAND = 1.2 + 0.8 + 0.7
"""From the head out to the middle of `hat()`'s band: a 3 oz (1.2 mm) sweatband, the 0.8 mm
backing strip behind the brim Seam under its lower edge, and half the 3.5 oz (1.4 mm) band
(docs/research/05 §3.3)."""


def fitted_head(opening: Oval) -> str:
    """The Design's `head` for the head `opening` was drawn round: the opening moved in by
    HEAD_TO_BAND, its length and width stated so any oval is that head's."""
    return (
        f"{{circumference: {opening.perimeter - 2 * math.pi * HEAD_TO_BAND!r}, "
        f"length: {2 * (opening.a - HEAD_TO_BAND)!r}, width: {2 * (opening.b - HEAD_TO_BAND)!r}}}"
    )


def root(f: Callable[[float], float], low: float, high: float) -> float:
    """Where an increasing `f` crosses zero between `low` and `high`."""
    for _ in range(60):
        mid = (low + high) / 2
        low, high = (mid, high) if f(mid) < 0 else (low, mid)
    return (low + high) / 2


def regular_opening(head: float) -> Oval:
    """The head opening the research sizes for a head `head` mm round (docs/research/05 §3,
    §7.1): the head is as long and wide as the ellipse of its circumference (Ramanujan) that is
    35 mm longer than wide; the opening is that oval moved out by HEAD_TO_BAND, its end radius
    chosen so it is exactly 2 pi HEAD_TO_BAND longer round than the head."""

    def ellipse(b: float) -> float:
        a = b + 17.5
        return math.pi * (3 * (a + b) - math.sqrt((3 * a + b) * (a + 3 * b))) - head

    b = root(ellipse, 1, head) + HEAD_TO_BAND
    a = b + 17.5
    needed = head + 2 * math.pi * HEAD_TO_BAND
    return Oval(a, b, root(lambda r1: Oval(a, b, r1).perimeter - needed, 0.2 * b, 0.999 * b))


def oval_piece(name: str, oval: Oval, edge: str) -> str:
    return f"""\
  - name: {name}
    outline:
      start: {oval.start(0, 0)}
      segments:
{oval.segments(0, 0, edge)}"""


def brim(opening: Oval, width: float, name: str = "brim") -> str:
    """A flat ring: outer edge `rim`, the head opening a cutout whose edge is `opening`."""
    rim = opening.offset(width)
    return f"""\
  - name: {name}
    outline:
      start: {rim.start(0, 0)}
      segments:
{rim.segments(0, 0, "rim")}    cutouts:
      - start: {opening.start(0, 0)}
        segments:
{opening.segments(0, 0, "opening").replace("        - ", "          - ")}"""


def band(base: Oval, height: float, inset: float, name: str = "band") -> str:
    """The crown side band developed flat: each plan arc of the base oval is a piece of a
    circular frustum with slant s, laid out as an annular sector of radii s*rho/d and s*rho/d - s
    turning by sweep*d/s. Edges: `top`, `bottom` (multi-segment arcs), `left` and `right` (the
    back seam's two ends)."""
    s = math.hypot(height, inset)
    bottoms: list[Point] = [(0.0, s)]
    tops: list[Point] = [(0.0, 0.0)]
    radii: list[float] = []
    beta = 0.0
    for rho, sweep in base.arcs():
        radius = s * rho / inset
        cx, cy = bottoms[-1][0] - radius * math.sin(beta), bottoms[-1][1] - radius * math.cos(beta)
        beta += sweep * inset / s
        bottoms.append((cx + radius * math.sin(beta), cy + radius * math.cos(beta)))
        top = radius - s
        tops.append((cx + top * math.sin(beta), cy + top * math.cos(beta)))
        radii.append(radius)
    lines = [
        f"        - {{type: arc, to: [{x!r}, {y!r}], radius: {r - s!r}, clockwise: false, "
        "edge: top}\n"
        for (x, y), r in zip(tops[1:], radii, strict=True)
    ]
    lines.append(
        f"        - {{type: line, to: [{bottoms[-1][0]!r}, {bottoms[-1][1]!r}], edge: right}}\n"
    )
    lines += [
        f"        - {{type: arc, to: [{x!r}, {y!r}], radius: {r!r}, clockwise: true, "
        "edge: bottom}\n"
        for (x, y), r in zip(reversed(bottoms[:-1]), reversed(radii), strict=True)
    ]
    lines.append("        - {type: line, to: [0.0, 0.0], edge: left}\n")
    return f"""\
  - name: {name}
    outline:
      start: [0.0, 0.0]
      segments:
{"".join(lines)}"""


def hat(
    opening: Oval = REGULAR_OVAL,
    height: float = 110,
    inset: float = 10,
    brim_width: float = 90,
    kind: str = "butt",
    pitch: float = 3.85,
    head: str | None = None,
    crown_inset: float | None = None,
) -> str:
    """The MVP wide-brim hat: brim, crown side band, crown top, three butt Seams. `head` is the
    Design's `head` mapping, or `fitted_head(opening)` when left out. The crown top is the
    opening moved in by `crown_inset`, or by the band's `inset` (so they meet) when left out."""
    crown = oval_piece(
        "crown", opening.offset(-(inset if crown_inset is None else crown_inset)), "edge"
    )
    return f"""\
name: test hat
head: {head or fitted_head(opening)}
material: {{tannage: vegetable, weight_oz: 3.5, temper: firm}}
pieces:
{brim(opening, brim_width)}{band(opening, height, inset)}{crown}stitching:
  pitch: {pitch}
  seams:
    - name: back
      kind: {kind}
      edges: [{{piece: band, edge: left}}, {{piece: band, edge: right}}]
    - name: crown
      kind: {kind}
      edges: [{{piece: band, edge: top}}, {{piece: crown, edge: edge}}]
    - name: brim
      kind: {kind}
      edges: [{{piece: band, edge: bottom}}, {{piece: brim, edge: opening}}]
"""


def allowance_hat(opening: Oval = REGULAR_OVAL, height: float = 110, inset: float = 10) -> str:
    """`hat()` built with the lapped and turned Seams (ADR 0007): the band's ends lapped, its
    top folded over onto the crown, its bottom a flange sandwiched in a doubled brim (two brim
    Pieces cut alike, stacked at the rim)."""
    crown = oval_piece("crown", opening.offset(-inset), "edge")
    flange = (
        "{piece: band, edge: bottom}, {piece: brim, edge: opening}, "
        "{piece: brim-under, edge: opening}"
    )
    return f"""\
name: test hat
head: {fitted_head(opening)}
material: {{tannage: vegetable, weight_oz: 3.5, temper: firm}}
pieces:
{brim(opening, 90)}{brim(opening, 90, "brim-under")}{band(opening, height, inset)}{crown}stitching:
  pitch: 3.85
  seams:
    - name: back
      kind: lap
      edges: [{{piece: band, edge: left}}, {{piece: band, edge: right}}]
    - name: crown
      kind: fold-over
      edges: [{{piece: band, edge: top}}, {{piece: crown, edge: edge}}]
    - name: brim
      kind: sandwich
      edges: [{flange}]
    - name: rim
      edges: [{{piece: brim, edge: rim}}, {{piece: brim-under, edge: rim}}]
"""


FOLD_OFFSET = 3.2
"""The fold-over crown Seam's offset `fold_hat()` takes by default: its Allowance, and how far
the crown's edge stands outside the band."""


def fold_hat(
    opening: Oval = REGULAR_OVAL,
    height: float = 110,
    inset: float = 10,
    offset: float = FOLD_OFFSET,
) -> str:
    """`hat()` with its crown sewn on by a fold-over Seam (docs/research/05 §2: the band's
    damp top rim folds over onto the crown top). The band folds at its Stitch Line, `offset`
    below its top edge along each ruling, so once bent the fold runs round the opening moved in
    by inset * (slant - offset) / slant; the crown's Stitch Line lies on it, so the crown is
    that oval moved out by `offset` (research §7.4: the stitch target plus the offset)."""
    slant = math.hypot(height, inset)
    fold = inset * (slant - offset) / slant
    return hat(opening, height, inset, crown_inset=fold - offset).replace(
        "    - name: crown\n      kind: butt\n",
        f"    - name: crown\n      kind: fold-over\n      offset: {offset!r}\n",
    )
