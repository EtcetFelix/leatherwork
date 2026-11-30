"""Wrapped Pieces: a flat band bent round until its two end edges meet.

The band stands in a Cutout: its bottom edge runs round the Cutout's Closed Edge, and it rises
as a constant-slope surface over that edge (docs/research/05 §7.2, an oval cone frustum arc by
arc). Each ruling, the straight line normal to the bottom edge on the flat band, leans in from
the vertical by one angle a; the bottom edge's total turning on the flat band is 2π sin a, so
the band alone sets the slope (0 for a straight strip, a cylinder). Lengths along and across
the rulings are kept: the bend is an isometry, as bending leather is.

The band's grain side (the face the Pattern draws) faces out. 2D points are in the Design frame
(y down); 3D points are in the world frame (x, -y, z), as in `leatherwork.scene`.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass
from functools import cached_property

from leatherwork.design import Point
from leatherwork.geometry import (
    ArcTo,
    Path,
    arc_angles,
    direction_along,
    inward_normal,
    path_length,
    point_along,
)

Point3 = tuple[float, float, float]

MIN_RULING_MM = 0.1
"""A ray crossing the polygon closer than this is still on the edge it starts from."""
STEP_MM = 1.0
"""Longest distance between rulings, and between samples of the bottom edge."""


class WrapError(ValueError):
    """A band that can't be bent round the edge it stands on; the message says why."""


Surface = Callable[[float, float], tuple[Point3, Point3]]
"""A band's shape at one moment of the build: the world point `v` up the ruling `u` along
its bottom edge, on its mid-surface, and the unit normal out of its grain side there.
`Bend.at` is the bent band; `Bend.stood`, `rolled` and `turned` are the shapes on the way."""


BACK = "BACK"
"""Marks where a wrapped Piece's ends land: on a hat, the back (docs/research/05 §2)."""
FRONT = "FRONT"
"""Marks the point half-way round from BACK."""


@dataclass(frozen=True)
class Tick:
    """A labelled point on a Piece's edge that meets the same label on the Piece it joins."""

    label: str
    at: Point
    inward: Point
    """Unit direction from `at` into the leather."""


@dataclass(frozen=True)
class Marks:
    """What the Pattern draws on one Piece so a maker can put a wrapped Item together the one
    way the scene does (Piece's Design frame)."""

    ticks: tuple[Tick, ...] = ()
    start_holes: tuple[Point, ...] = ()
    """Stitch holes a butt Seam's stitching starts at; the one on each side are partners."""


def turning(path: Path, side: int) -> float:
    """Total turning of `path` towards `side` (an `interior_side`: 1 is right of travel), in
    radians; a clockwise arc (y down) turns right."""
    total, current = 0.0, path.start
    for op in path.ops:
        if isinstance(op, ArcTo):
            total += arc_angles(current, op)[1] * side
        current = op.to
    return total


def _dot(a: Point, b: Point) -> float:
    return a[0] * b[0] + a[1] * b[1]


@dataclass(frozen=True)
class Bend:
    """A band bent round `base`. `bottom` is the band's edge standing on it (band's Design
    frame), with the band on `side` of it; `base` is the Cutout's Closed Edge (the assembled
    frame), travelled with the opening on that same `side`; `z` is the world height of the
    bottom edge."""

    bottom: Path
    side: int
    base: Path
    z: float

    @cached_property
    def length(self) -> float:
        return path_length(self.bottom)

    @cached_property
    def sin(self) -> float:
        return turning(self.bottom, self.side) / (2 * math.pi)

    @cached_property
    def _frames(self) -> dict[tuple[bool, float], tuple[Point, Point]]:
        """Frames worked out so far, on the flat bottom edge (False) and on the base edge: the
        build asks for the same rulings at every moment."""
        return {}

    def check(self) -> None:
        if abs(self.sin) >= 1:
            raise WrapError(
                f"its bottom edge turns {math.degrees(turning(self.bottom, self.side)):.0f} "
                "degrees on the flat Piece; a band that stands up turns less than 360"
            )

    def _samples(self) -> list[tuple[float, Point]]:
        n = max(2, math.ceil(self.length / STEP_MM))
        return [
            (self.length * k / n, point_along(self.bottom, self.length * k / n))
            for k in range(n + 1)
        ]

    def frame(self, u: float) -> tuple[Point, Point]:
        """Point on the flat bottom edge `u` along it, and the unit ruling direction there."""
        if (False, u) not in self._frames:
            self._frames[False, u] = (
                point_along(self.bottom, u),
                inward_normal(self.side, direction_along(self.bottom, u)),
            )
        return self._frames[False, u]

    def uv(
        self, point: Point, samples: list[tuple[float, Point]] | None = None
    ) -> tuple[float, float]:
        """How far along the bottom edge `point`'s ruling starts, and how far up it it lies."""
        samples = samples or self._samples()
        u = min(samples, key=lambda sample: math.dist(point, sample[1]))[0]
        for _ in range(3):
            foot = point_along(self.bottom, u)
            along = direction_along(self.bottom, u)
            u = min(
                self.length, max(0.0, u + _dot((point[0] - foot[0], point[1] - foot[1]), along))
            )
        foot, ruling = self.frame(u)
        return u, _dot((point[0] - foot[0], point[1] - foot[1]), ruling)

    def on_base(self, u: float) -> tuple[Point, Point]:
        """Where the ruling `u` along the bottom edge stands on the base edge (the assembled
        frame), and the unit direction into the opening there."""
        if (True, u) not in self._frames:
            s = u * path_length(self.base) / self.length
            self._frames[True, u] = (
                point_along(self.base, s),
                inward_normal(self.side, direction_along(self.base, s)),
            )
        return self._frames[True, u]

    def at(self, u: float, v: float) -> tuple[Point3, Point3]:
        """World point `v` up the ruling `u` along the bottom edge, on the band's mid-surface,
        and the unit normal out of its grain side."""
        q, (nx, ny) = self.on_base(u)
        sin = self.sin
        cos = math.sqrt(1 - sin**2)
        point = (q[0] + v * sin * nx, -(q[1] + v * sin * ny), self.z + v * cos)
        return point, (-cos * nx, cos * ny, sin)

    def uvs(self, points: list[Point]) -> list[tuple[float, float]]:
        samples = self._samples()
        return [self.uv(p, samples) for p in points]

    def place(self, points: list[Point]) -> list[tuple[Point3, Point3]]:
        return [self.at(u, v) for u, v in self.uvs(points)]

    def _foot(self, u: float) -> tuple[Point3, Point3, Point3]:
        """The bent band where ruling `u` stands on the base edge: its foot, the unit direction
        its bottom edge runs there, and the unit ruling."""
        q, (nx, ny) = self.on_base(u)
        dx, dy = ny * self.side, -nx * self.side
        sin = self.sin
        cos = math.sqrt(1 - sin**2)
        return (q[0], -q[1], self.z), (dx, -dy, 0.0), (sin * nx, -sin * ny, cos)

    def _laid(self, u0: float, foot: Point3, along: Point3, up: Point3) -> Surface:
        """The band flat, as cut, moved as one rigid sheet: the foot of ruling `u0` at `foot`,
        its bottom edge running `along` there and that ruling pointing `up` (unit, square)."""
        origin, ruling = self.frame(u0)
        tangent = direction_along(self.bottom, u0)
        normal = (
            self.side * (up[1] * along[2] - up[2] * along[1]),
            self.side * (up[2] * along[0] - up[0] * along[2]),
            self.side * (up[0] * along[1] - up[1] * along[0]),
        )

        def surface(u: float, v: float) -> tuple[Point3, Point3]:
            (fx, fy), (rx, ry) = self.frame(u)
            d = (fx + rx * v - origin[0], fy + ry * v - origin[1])
            a, b = _dot(d, tangent), _dot(d, ruling)
            return (
                foot[0] + a * along[0] + b * up[0],
                foot[1] + a * along[1] + b * up[1],
                foot[2] + a * along[2] + b * up[2],
            ), normal

        return surface

    def stood(self, t: float) -> Surface:
        """The band still flat, on its way from lying as the Design draws it, level at the
        bent bottom edge's height (t = 0), to standing against the bent band's middle ruling
        (t = 1): it swings round and tips up as one rigid sheet."""
        half = self.length / 2
        (fx, fy), _ = self.frame(half)
        tx, ty = direction_along(self.bottom, half)
        foot, (dx, dy, _), _ = self._foot(half)
        dy = -dy
        heading = math.atan2(ty, tx) + t * math.atan2(tx * dy - ty * dx, tx * dx + ty * dy)
        nx, ny = inward_normal(self.side, (math.cos(heading), math.sin(heading)))
        lean = math.pi / 2 + t * (math.asin(self.sin) - math.pi / 2)
        return self._laid(
            half,
            (fx + t * (foot[0] - fx), -fy + t * (foot[1] + fy), self.z),
            (math.cos(heading), -math.sin(heading), 0.0),
            (math.sin(lean) * nx, -math.sin(lean) * ny, math.cos(lean)),
        )

    def rolled(self, reach: float) -> Surface:
        """The band bent as far as `reach` either side of its middle ruling. Beyond that each
        end is still flat, in the plane touching the bent band where the bending stops, so it
        carries on from the bent middle without a crease and every length is kept: the band
        rolls round until, at half its length, its ends meet."""
        half = self.length / 2
        low, high = half - reach, half + reach
        before, after = self._laid(low, *self._foot(low)), self._laid(high, *self._foot(high))

        def surface(u: float, v: float) -> tuple[Point3, Point3]:
            return before(u, v) if u < low else after(u, v) if u > high else self.at(u, v)

        return surface

    def turned(self, fold: float) -> Surface:
        """The bent band part-way inside out, as when its far edge is pushed down through its
        bottom edge: the first `fold` mm up every ruling hangs below the bottom edge, grain
        side in (the bent band mirrored in the bottom edge's plane); the rest stands as bent,
        lowered by twice `fold`. Each part keeps every length and they meet along the crease.
        0 is the bent band; at the rulings' length it is inside out."""
        drop = 2 * fold * math.sqrt(1 - self.sin**2)

        def surface(u: float, v: float) -> tuple[Point3, Point3]:
            (x, y, z), (nx, ny, nz) = self.at(u, v)
            if v <= fold:
                return (x, y, 2 * self.z - z), (-nx, -ny, nz)
            return (x, y, z - drop), (nx, ny, nz)

        return surface

    def rulings(self, outline: list[Point], ends: list[Path]) -> list[tuple[float, float]]:
        """(distance along the bottom edge, length) of rulings at most STEP_MM apart, from one
        end edge to the other. The first and last are the end edges themselves (`ends`, square
        to the bottom edge: `end_ruling`); each one between runs up the band until it leaves
        `outline` (a closed polygon)."""
        reaches = sorted(end_ruling(self.bottom, self.side, end)[::2] for end in ends)
        n = max(2, math.ceil(self.length / STEP_MM))
        inner = [(u, self.reach(outline, u)) for k in range(1, n) for u in [self.length * k / n]]
        return [(0.0, reaches[0][1]), *inner, (self.length, reaches[-1][1])]

    def reach(self, outline: list[Point], u: float) -> float:
        """Length of the ruling `u` along the bottom edge (not at an end, where the ruling is
        the end edge): how far up the band it runs before it leaves `outline`."""
        return ray_reach(outline, *self.frame(u))


def end_ruling(bottom: Path, side: int, end: Path) -> tuple[float, float, float]:
    """For an end edge of a band standing on `bottom`: the distance along `bottom` of the end
    it rises from (0 or its length), how far the edge strays sideways from the ruling there,
    and how far up that ruling it reaches. The ends of a band meet along their length only
    when each is that ruling, so its lean must be within MEET_MM."""
    length = path_length(bottom)
    end_points = (end.start, end.ops[-1].to)
    at_start = min(math.dist(p, bottom.start) for p in end_points)
    u = 0.0 if at_start <= min(math.dist(p, bottom.ops[-1].to) for p in end_points) else length
    origin, ruling = point_along(bottom, u), inward_normal(side, direction_along(bottom, u))
    n = max(2, math.ceil(path_length(end) / STEP_MM))
    offsets = [
        (q[0] - origin[0], q[1] - origin[1])
        for k in range(n + 1)
        for q in [point_along(end, path_length(end) * k / n)]
    ]
    lean = max(abs(ruling[0] * dy - ruling[1] * dx) for dx, dy in offsets)
    return u, lean, max(_dot(d, ruling) for d in offsets)


def ray_reach(polygon: list[Point], origin: Point, direction: Point) -> float:
    """How far a ray from `origin` (on the polygon) runs inside it before crossing it again."""
    nearest = math.inf
    for a, b in zip(polygon, polygon[1:] + polygon[:1], strict=True):
        ex, ey = b[0] - a[0], b[1] - a[1]
        denom = direction[0] * ey - direction[1] * ex
        if abs(denom) <= 1e-6 * math.hypot(ex, ey):
            continue
        wx, wy = a[0] - origin[0], a[1] - origin[1]
        t = (wx * ey - wy * ex) / denom
        along = (wx * direction[1] - wy * direction[0]) / denom
        if t > MIN_RULING_MM and -1e-9 <= along <= 1 + 1e-9:
            nearest = min(nearest, t)
    if nearest == math.inf:
        raise WrapError("a ruling from its bottom edge never reaches its far edge")
    return nearest
