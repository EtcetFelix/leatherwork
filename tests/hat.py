"""Test Designs for the hat vocabulary: four-arc ovals (quadrarcs), a brim with a head-opening
cutout, a crown side band developed flat from its oval cone, and a crown top.

Geometry follows docs/research/05 §7: Rosin's quadrarc, the per-arc frustum development.
"""

import math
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
) -> str:
    """The MVP wide-brim hat: brim, crown side band, crown top, three butt Seams."""
    crown = oval_piece("crown", opening.offset(-inset), "edge")
    return f"""\
name: test hat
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
