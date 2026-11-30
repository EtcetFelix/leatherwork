"""Scene: a Design's assembly as data, for rendering it in 3D (ADR 0003).

Two frames, both in mm. 2D points (outlines, holes) are in the Design frame: x right, y down,
as the Design and Pattern draw them. 3D points are in the world frame, right-handed with z up:
Design point (x, y) at height h is world (x, -y, h). Every Piece shares the Design frame when
assembled, so a Seam's holes line up through the stack.
"""

import itertools
import math
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Any, Literal, assert_never

from pydantic import BaseModel, ConfigDict, Field

from leatherwork.construction import (
    Close,
    Cut,
    Fill,
    Fold,
    FoldOn,
    Form,
    Line,
    Print,
    Punch,
    Sew,
    SewIn,
    Stack,
    Stand,
    Step,
    Sweatband,
    Turn,
    Work,
    construction_steps,
    sweatbands,
)
from leatherwork.design import Design, EdgeRef, Material, Piece, Point, Seam, Tannage
from leatherwork.geometry import (
    ARC_STEP_MM,
    LineTo,
    Path,
    direction_along,
    distance_to_path,
    edge_path,
    interior_side,
    inward_normal,
    path_length,
    point_along,
    reversed_path,
    sampled,
    walked,
)
from leatherwork.pockets import card_rest, pocket_reaches
from leatherwork.renderers.svg import hide_layout
from leatherwork.rules import (
    BACKING_STRIP_THICKNESS,
    HOLE_PAIR_TOLERANCE,
    ID1_CARD_HEIGHT,
    ID1_CARD_THICKNESS,
    ID1_CARD_WIDTH,
    OZ_TO_MM,
    SWEATBAND_WIDTH,
)
from leatherwork.stitching import (
    SeamLayout,
    StitchLine,
    StitchRun,
    allowance_depth,
    holes_by_piece,
    seam_layouts,
    stitch_runs,
)
from leatherwork.tolerances import LENGTH_MM, MEET_MM
from leatherwork.wrapping import (
    BACK,
    FRONT,
    STEP_MM,
    Bend,
    Marks,
    Surface,
    Tick,
    WrapError,
    end_ruling,
    ray_reach,
)

Point3 = tuple[float, float, float]

DIGITS = 4
"""Decimal places written, 0.1 micron: far below any tolerance, and keeps output stable."""

TANNAGE_COLOURS: dict[str, Point3] = {
    "vegetable": (0.42, 0.21, 0.08),
    "chrome": (0.10, 0.07, 0.05),
    "combination": (0.26, 0.13, 0.06),
}
COLOUR_WEIGHT_OZ = 2.0
"""The weight shown at the tannage's own colour; heavier leather is drawn darker."""
SUEDE_COLOUR: Point3 = (0.55, 0.40, 0.26)
CONTENT_COLOURS: list[Point3] = [
    (0.05, 0.2, 0.55),
    (0.6, 0.08, 0.1),
    (0.1, 0.45, 0.25),
    (0.75, 0.55, 0.1),
    (0.85, 0.85, 0.9),
    (0.15, 0.15, 0.17),
]
"""What a Pocket holds is drawn in one colour per Pocket, in Design order, so it shows
which contents sit where."""
"""A backing strip: the Build Sheet says suede, no tannage or weight."""
BENCH_CLEARANCE_MM = 20.0
"""How far clear of what lies below it a Piece is carried, and a Wrapped Piece is held
while it is closed, sewn and turned, even where it hangs inside out."""
MOMENT_STEP_MM = 4.0
"""About how far apart the rulings of a band's shapes through the steps are."""
STAND_MOMENTS = 3
"""Moments a Wrapped Piece takes to stand up from lying as cut."""
ROLL_MOMENTS = 8
"""Moments a Wrapped Piece takes to roll round from flat until its ends meet."""
FOLD_MOMENTS = 6
"""Moments a fold-over Allowance takes to turn right under its Piece."""
TURN_MOMENTS = 4
"""Moments a Wrapped Piece takes to turn inside out, or back; its shapes have a point
this many times up each ruling, where the crease stands at each."""


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Hide(_Model):
    """The Pattern's sheet laid on the hide: the Pattern SVG's page, in mm."""

    width: float
    height: float


class Flat(_Model):
    """Lies flat: Design point (x, y) spans world (x, -y, z) up to (x, -y, z + thickness). Over
    full Pockets its middle has risen to that height while its stitched edges stay where they
    were glued, `swell` lower."""

    form: Literal["flat"] = "flat"
    z: float = Field(description="Height of the Piece's bottom face in mm.")
    swell: float = Field(
        description="How far full Pockets under the Piece have lifted its middle to `z`."
    )
    rim: list[Point] = Field(
        description="The first loop of the Piece's `body` again, in points at most 1 mm "
        "apart. None when nothing lifts the Piece."
    )
    inside: list[Point] = Field(
        description="Where the Piece's middle begins, per point of `rim`: that point where "
        "the edge is free to rise, or the point square in from it on the Stitch Line where "
        "the edge is stitched down."
    )


class Wrapped(_Model):
    """Bent round until its end edges meet, standing in the Cutout its bottom edge is joined
    to (`leatherwork.wrapping`). The bent band is a strip of straight rulings, each running up
    from its bottom edge; `flat` and `bent` list the same rulings, from one end edge to the
    other. The steps' `bends` give the shapes it takes on the way there."""

    form: Literal["wrap"] = "wrap"
    ends: tuple[str, str] = Field(description="The two end edges that meet, closing the band.")
    flat: list[tuple[Point, Point]] = Field(
        description="Each ruling's bottom and top end on the flat Piece, in the Design frame."
    )
    bent: list[tuple[Point3, Point3]] = Field(
        description="The same rulings bent, in the world, on the Piece's mid-surface."
    )
    holes: list[Point3] = Field(
        description="The Piece's holes bent, in the world, on its mid-surface, in `holes` order."
    )


class Allowance(_Model):
    """The strip of a Piece beyond a fold-over Seam's Stitch Line, which a step turns under the
    Piece (ADR 0007). A band, like a wrapped Piece, in its Piece's own frame: Design point
    (x, y) at height h above the Piece's bottom face is (x, -y, h), so it moves with the Piece."""

    name: str
    rulings: list[list[Point3]] = Field(
        description="As cut, on its mid-surface: per ruling, the point on the fold, then the "
        "point on the edge."
    )


class ScenePiece(_Model):
    name: str
    outline: list[Point] = Field(
        description="Closed cut outline as a polygon in the Design frame; arcs sampled, "
        "the start point not repeated."
    )
    cutouts: list[list[Point]] = Field(description="Each Cutout as a polygon, like `outline`.")
    body: list[list[Point]] = Field(
        description="The leather that stays flat, as polygons like `outline` then `cutouts`: "
        "those, each Allowance (`allowances`) cut off at its fold."
    )
    allowances: list[Allowance]
    holes: list[Point] = Field(description="Stitch hole centres in the Design frame.")
    thickness: float
    colour: Point3 = Field(description="Linear RGB, 0-1, from the tannage and weight.")
    hide_offset: Point = Field(
        description="Where the Pattern draws the Piece on the hide: Design point (x, y) is at "
        "(x + dx, y + dy) on the Pattern SVG page."
    )
    assembled: Flat | Wrapped = Field(
        discriminator="form", description="The Piece's pose in the finished Item, by `form`."
    )


class SceneRun(_Model):
    """One continuous thread: Seams stitched end to end, holes in run order, a shared hole once."""

    name: str
    seams: list[str]
    stitch: Literal["saddle", "baseball"] = Field(
        description="saddle: through stacked layers. baseball: across a butt Seam's join, "
        "alternating sides, so `front` zigzags over it."
    )
    front: list[Point3] = Field(description="Thread on the top face of each hole's top layer.")
    back: list[Point3] = Field(description="Thread on the bottom face of each hole's bottom layer.")


class SceneContent(_Model):
    """One item of a Pocket's contents, as a box at its final pose."""

    pocket: str
    type: Literal["id-1-card"]
    size: Point3 = Field(description="Along `across`, along `inward`, and thickness, in mm.")
    centre: Point3
    across: Point3 = Field(description="Unit direction along the Pocket's opening.")
    inward: Point3 = Field(description="Unit direction the contents slide in, from the opening.")
    colour: Point3 = Field(description="Linear RGB, 0-1: one colour per Pocket.")


class Laid(_Model):
    """A flat Piece moving through a step, staying in the Design frame."""

    piece: str
    z: list[float] = Field(
        description="Height of its bottom face at each moment. The first time a Piece is laid "
        "it is brought from the hide: carried level at the first height, then set down "
        "through the rest."
    )


class Bent(_Model):
    """A band moving through a step: a wrapped Piece, or a supply glued to one."""

    name: str = Field(description="A wrapped Piece or a supply.")
    moments: list[list[list[Point3]]] = Field(
        description="Its mid-surface at each moment: per ruling, from one end of the band to "
        "the other, the points up it. A wrapped Piece's first moment of all is its shape as "
        "cut, in the Design frame, lifted level off the hide; a supply's is where it appears, "
        "once everything else in the step has moved, to go through the rest."
    )
    holes: list[list[Point3]] = Field(
        description="A wrapped Piece's holes on its mid-surface at each moment, in `holes` "
        "order; none for a supply."
    )


class Folded(_Model):
    """An Allowance turning through a step."""

    name: str
    moments: list[list[list[Point3]]] = Field(
        description="Its mid-surface at each moment, like the Allowance's `rulings`."
    )


class Sewn(_Model):
    """A stitching run's thread through a step."""

    run: str
    moments: list[list[Point3]] = Field(
        description="The thread on the faces where it shows, hole to hole, at each moment. "
        "The step a run first appears in sews it there."
    )


class Lift(_Model):
    piece: str
    swell: float = Field(
        description="How far the Piece's middle stands above where it was glued, once the "
        "Pocket is full."
    )


class Load(_Model):
    """A Pocket being filled: its contents go in, and the Pieces over it rise to make room,
    staying down along their stitched edges."""

    pocket: str
    lifts: list[Lift]
    threads: list[Sewn] = Field(
        description="Each stitching run's thread that has risen with them, once the Pocket "
        "is full: one moment."
    )


class Supply(_Model):
    """Leather a Build Sheet step adds that the Pattern does not draw: a backing strip, a
    sweatband. A band, like a wrapped Piece; a step's `bends` say where it goes."""

    name: str
    thickness: float
    colour: Point3


class Worked(_Model):
    """A Piece a step works where it lies: marks, skives, finishes or oils."""

    piece: str
    edges: list[list[Point]] = Field(
        description="Each edge the step works, as a line in the Design frame; none when it "
        "works the whole Piece."
    )


class SceneStep(_Model):
    """What one Build Sheet step does to the leather. Everything already in the build moves
    together through the step's evenly spaced moments (so those tracks have the same number of
    them), ending where the step leaves it; a Piece is brought in from the hide; then any
    supply the step adds appears and moves through its own moments, and any thread it adds is
    sewn, with one moment. One Build Sheet step may take several of these, one after another."""

    number: int = Field(description="The Build Sheet's number for the step.")
    title: str = Field(description="The Build Sheet's title for the step.")
    note: str | None = Field(description="What this part of the step does, for a caption.")
    seen_from: Literal["above", "overhead", "below"] = Field(
        description="Where what the step does shows from: above the Item and to one side, "
        "straight down from overhead (into a band standing open), or below it (inside a "
        "hat's crown, through its head opening)."
    )
    lays_out: bool = Field(description="The step lays the Pattern out on the hide.")
    cuts: bool = Field(description="The step cuts every Piece out.")
    punches: bool = Field(description="The step punches every Piece's stitch holes.")
    works: list[Worked] = Field(description="The Pieces the step works where they lie.")
    lays: list[Laid]
    bends: list[Bent]
    threads: list[Sewn]
    folds: list[Folded]
    fills: str | None = Field(
        description="The Pocket the step loads with its contents (its `loads` entry says how), "
        "seen from the face its opening is on; None for any other step."
    )


class BrimWidth(_Model):
    """How wide a brim is at one of its ticks, square out from its opening."""

    label: str = Field(
        description="BACK or FRONT: the tick it is measured from; SIDE: a quarter of the way "
        "round between them."
    )
    mm: float
    inner: Point = Field(description="On the opening, in the Design frame.")
    outer: Point = Field(description="On the brim's outline, in the Design frame.")


class Brim(_Model):
    """A Piece a wrapped Piece stands in, as it reads from above: its opening and its width."""

    piece: str
    opening: list[Point] = Field(description="The Cutout's outline, like `ScenePiece.cutouts`.")
    widths: list[BrimWidth]


class Scene(_Model):
    """An Item's assembly, derived from its Design. 2D points are in the Design frame (mm, y
    down); 3D points are in the world frame (mm, right-handed, z up): Design (x, y) at height h
    is world (x, -y, h)."""

    name: str
    pitch: float | None
    hide: Hide
    pieces: list[ScenePiece] = Field(description="In Design order, the order laid on the hide.")
    stitch_runs: list[SceneRun]
    contents: list[SceneContent]
    loads: list[Load] = Field(
        description="The Pockets in the order they are filled, lowest first, once the build "
        "is done."
    )
    supplies: list[Supply]
    brims: list[Brim] = Field(description="Each Piece a wrapped Piece stands in.")
    steps: list[SceneStep] = Field(
        description="The build: every step of the Build Sheet, in its order, some in several parts."
    )


class SceneError(Exception):
    """A Design that has no single assembly; the message says what to add."""


def _r(value: float) -> float:
    return round(value, DIGITS) + 0.0  # + 0.0 writes -0.0 as 0.0


def _p(point: Point) -> Point:
    return _r(point[0]), _r(point[1])


def _p3(x: float, y: float, z: float) -> Point3:
    return _r(x), _r(y), _r(z)


def _world(point: Point, z: float) -> Point3:
    return _p3(point[0], -point[1], z)


def _colour(tannage: Tannage, weight_oz: float) -> Point3:
    shade = math.sqrt(COLOUR_WEIGHT_OZ / weight_oz)
    r, g, b = (min(1.0, c * shade) for c in TANNAGE_COLOURS[tannage])
    return _p3(r, g, b)


def _materials(design: Design) -> dict[str, Material]:
    materials: dict[str, Material] = {}
    for piece in design.pieces:
        material = design.material_for(piece)
        if material is None:
            raise SceneError(
                f"Piece '{piece.name}' has no material; set its material (or the Item's) so "
                "the scene knows how thick it is"
            )
        materials[piece.name] = material
    return materials


def _layer_order(design: Design) -> list[str]:
    if design.layer_order is None:
        raise SceneError(
            "the Design has no layer_order; add layer_order listing every Piece once, from "
            "the back layer to the front one"
        )
    for seam in design.seams:
        if seam.kind == "butt":
            raise SceneError(
                f"Seam '{seam.name}' butt-joins flat Pieces; the scene lays butt Seams only "
                "round a wrapped Piece (one a Seam joins to itself), and stacks the rest"
            )
    return design.layer_order


@dataclass(frozen=True)
class _Rim:
    """A fold-over Seam's Allowance on a wrapped Piece's far edge, folded in at its Stitch
    Line (ADR 0007) under the flat Piece the Seam lays on it."""

    seam: str
    side: str
    """The wrapped Piece's edge it runs along, written `piece:edge`."""
    piece: str
    """The flat Piece laid on it."""
    depth: float
    """How far in from the edge it folds: the Seam's offset."""
    fold: tuple[tuple[float, float], ...]
    """The fold on the band, from one end edge to the other: (u, v) along its bottom edge and
    up the ruling there."""

    def at(self, u: float) -> float:
        """How far up the ruling `u` the fold is."""
        for (u0, v0), (u1, v1) in itertools.pairwise(self.fold):
            if u <= u1:
                return v0 if u1 == u0 else v0 + (v1 - v0) * (u - u0) / (u1 - u0)
        return self.fold[-1][1]


def _rim(bend: Bend, layout: SeamLayout) -> _Rim:
    line = layout.lines[0]
    assert line.path is not None, "the scene takes only stitchable Seams"
    length = path_length(line.path)
    n = max(2, math.ceil(length / STEP_MM))
    fold = sorted(bend.uvs([point_along(line.path, length * k / n) for k in range(n + 1)]))
    # The Stitch Line stops short of the end edges; the fold runs on to them, square to them.
    fold = [(0.0, fold[0][1]), *fold, (bend.length, fold[-1][1])]
    side = f"{line.piece}:{line.edge}"
    return _Rim(layout.seam.name, side, layout.lines[1].piece, layout.offset, tuple(fold))


def _turned_in(surface: Surface, rim: _Rim, bend: Bend, fraction: float) -> Surface:
    """`surface`, a shape of the bent band, with `rim`'s Allowance turned in about its fold
    `fraction` of the way to lying level, towards the middle. Each ruling past the fold turns
    as one rigid piece about the fold, so it keeps its length; along the band the Allowance's
    edge comes in, taking up its strain (2 pi e / P round a closed edge)."""

    def folded(u: float, v: float) -> tuple[Point3, Point3]:
        fold = rim.at(u)
        if v <= fold:
            return surface(u, v)
        p, n = surface(u, fold)
        below, _ = surface(u, fold - STEP_MM)
        r = _unit((p[0] - below[0], p[1] - below[1], p[2] - below[2]))
        _, (nx, ny) = bend.on_base(u)
        inward = (nx, -ny, 0.0)
        across = _dot3(inward, r)
        w = _unit(tuple(a - across * b for a, b in zip(inward, r, strict=True)))
        angle = fraction * math.acos(max(-1.0, min(1.0, across)))
        c, s = math.cos(angle), math.sin(angle)
        nr, nw = _dot3(n, r), _dot3(n, w)
        normal = tuple(
            a + (c - 1) * (nr * b + nw * d) + s * (nr * d - nw * b)
            for a, b, d in zip(n, r, w, strict=True)
        )
        out = v - fold
        x, y, z = (a + out * (c * b + s * d) for a, b, d in zip(p, r, w, strict=True))
        return (x, y, z), (normal[0], normal[1], normal[2])

    return folded


def _rim_meets(name: str, rim: _Rim, placed: list[Point3], layout: SeamLayout, bend: Bend) -> None:
    """The flat Piece's Stitch Line lies on the fold once the band is bent, and each of its
    holes on one of the band's, so the two are stitched through together (`placed`: the fold
    in the world)."""
    fold = Path((placed[0][0], -placed[0][1]), [LineTo((x, -y)) for x, y, _ in placed[1:]])
    own, top = layout.lines
    off = max(distance_to_path(fold, hole) for hole in top.holes)
    if off > MEET_MM:
        raise SceneError(
            f"Seam '{rim.seam}': {top.piece}:{top.edge}'s Stitch Line lies {off:.2f} mm off "
            f"{name}:{own.edge}'s fold once {name} is bent; the Allowance folds in at its "
            f"Stitch Line and {top.piece} lies on it, so draw {top.piece} with its Stitch Line "
            f"along the fold, its edge the {rim.depth:.2f} mm offset outside it"
        )
    bent = [(x, -y) for (x, y, _), _ in bend.place(list(own.holes))]
    apart = max(
        max(min(math.dist(a, b) for b in theirs) for a in ours)
        for ours, theirs in ((bent, top.holes), (top.holes, bent))
    )
    if len(bent) != len(top.holes) or apart > HOLE_PAIR_TOLERANCE.value:
        raise SceneError(
            f"Seam '{rim.seam}': once {name} is bent, {own.piece}:{own.edge}'s "
            f"{len(bent)} holes and {top.piece}:{top.edge}'s {len(top.holes)} lie up to "
            f"{apart:.2f} mm apart (allowed {HOLE_PAIR_TOLERANCE.value:g} mm), so they can't be "
            f"stitched through together; start {top.piece}'s outline where {name}'s ends meet "
            "(BACK)"
        )


def _dot3(a: tuple[float, ...], b: tuple[float, ...]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def _unit(a: tuple[float, ...]) -> Point3:
    size = math.sqrt(_dot3(a, a))
    return a[0] / size, a[1] / size, a[2] / size


@dataclass(frozen=True)
class _Stand:
    """How a wrapped Piece is built into the Item."""

    bend: Bend
    base: EdgeRef
    """The Cutout's Closed Edge it stands in."""
    carried: tuple[tuple[EdgeRef, EdgeRef], ...]
    """Each of its other joined edges, with the flat Piece's edge that lies on it."""
    rims: tuple[_Rim, ...]
    """The fold-over Allowances among those edges."""


def _wrapped_assembly(
    design: Design,
    wraps: dict[str, Seam],
    thickness: dict[str, float],
    layouts: list[SeamLayout],
) -> tuple[dict[str, float], dict[str, _Stand]]:
    """Each flat Piece's bottom-face height and how each wrapped Piece stands. A wrapped Piece
    stands in the one Cutout it is butt-joined to (that Piece lies at z = 0, the band's bottom
    edge at its mid-thickness); a flat Piece joined to another of its edges lies on that edge
    once it is bent, or on its Allowance folded in at the Stitch Line (fold-over)."""
    if design.pockets:
        raise SceneError("the scene places Pockets only between stacked layers, not on a wrap")
    layout_of = {layout.seam.name: layout for layout in layouts}
    for seam in design.seams:
        folds_on = (
            seam.kind == "fold-over"
            and seam.edges[0].piece in wraps
            and wraps[seam.edges[0].piece] is not seam
        )
        if seam.kind != "butt" and not folds_on:
            raise SceneError(
                f"Seam '{seam.name}' is a {seam.kind} Seam; on an Item with a wrapped Piece the "
                "scene lays only butt Seams, and fold-over Seams that fold a wrapped Piece's "
                "edge onto the flat Piece closing it (set kind: butt, or for fold-over list the "
                "wrapped Piece's edge first)"
            )
    z: dict[str, float] = {}
    stands: dict[str, _Stand] = {}
    for name, ends in wraps.items():
        band = design.piece(name)
        bases: list[tuple[EdgeRef, EdgeRef]] = []
        carried: list[tuple[EdgeRef, EdgeRef]] = []
        for seam in design.seams:
            if seam is ends or all(ref.piece != name for ref in seam.edges):
                continue
            others = [ref for ref in seam.edges if ref.piece != name]
            if len(seam.edges) != 2 or len(others) != 1 or others[0].piece in wraps:
                raise SceneError(
                    f"Seam '{seam.name}' joins wrapped Piece '{name}' to more than one flat "
                    "Piece; join each of its edges to one flat Piece"
                )
            own = next(ref for ref in seam.edges if ref.piece == name)
            other = design.piece(others[0].piece)
            on_cutout = other.loop_of(others[0].edge) is not other.outline
            if on_cutout and seam.kind != "butt":
                raise SceneError(
                    f"Seam '{seam.name}' folds wrapped Piece '{name}' onto a Cutout; the scene "
                    "stands a wrapped Piece in a Cutout only on a butt Seam (set kind: butt)"
                )
            (bases if on_cutout else carried).append((own, others[0]))
        if len(bases) != 1 or not design.piece(bases[0][1].piece).loop_of(
            bases[0][1].edge
        ).edge_closed(bases[0][1].edge):
            raise SceneError(
                f"wrapped Piece '{name}' must stand in one Cutout: butt-join one of its edges to "
                "a Cutout's Closed Edge (a brim's head opening)"
            )
        own, ref = bases[0]
        base = design.piece(ref.piece)
        side = interior_side(band, own.edge)
        base_path = edge_path(base.loop_of(ref.edge), ref.edge)
        if -interior_side(base, ref.edge) != side:
            base_path = reversed_path(base_path)
        bend = Bend(
            edge_path(band.loop_of(own.edge), own.edge), side, base_path, thickness[ref.piece] / 2
        )
        try:
            bend.check()
        except WrapError as exc:
            raise SceneError(f"wrapped Piece '{name}' can't stand up: {exc}") from exc
        z[ref.piece] = 0.0
        rims = tuple(
            _rim(bend, layout_of[seam.name])
            for seam in design.seams
            if seam.kind == "fold-over" and seam.edges[0].piece == name
        )
        stands[name] = _Stand(bend, ref, tuple(carried), rims)
        for own, ref in carried:
            rim = next((rim for rim in rims if rim.piece == ref.piece), None)
            if rim:
                placed = [bend.at(u, v)[0] for u, v in rim.fold]
                # It lies on the top face of the Allowance turned level at the fold.
                under = thickness[name] / 2
                _rim_meets(name, rim, placed, layout_of[rim.seam], bend)
            else:
                path = edge_path(band.loop_of(own.edge), own.edge)
                n = max(2, math.ceil(path_length(path) / STEP_MM))
                along = [point_along(path, path_length(path) * k / n) for k in range(n + 1)]
                placed = [point for point, _ in bend.place(along)]
                under = -thickness[ref.piece] / 2
            heights = [point[2] for point in placed]
            if max(heights) - min(heights) > MEET_MM:
                raise SceneError(
                    f"edge '{own.edge}' of wrapped Piece '{name}' is not level once bent, so "
                    f"Piece '{ref.piece}' can't lie flat on it"
                )
            z[ref.piece] = sum(heights) / len(heights) + under
    for piece in design.pieces:
        if piece.name not in z and piece.name not in stands:
            raise SceneError(
                f"Piece '{piece.name}' is not joined to a wrapped Piece, so the scene can't "
                "place it; butt-join it to one"
            )
    return z, stands


def _ticks(
    design: Design, name: str, ends: Seam, stand: _Stand, outline: list[Point]
) -> dict[str, list[Tick]]:
    """BACK and FRONT on the wrapped Piece `name` and on each Piece joined to it: BACK where
    its ends land, FRONT on the ruling half-way round. A tick on one Piece meets the same label
    on the next, because each is where that ruling of the Bend touches the Piece."""
    bend, band = stand.bend, design.piece(name)
    ticks: dict[str, list[Tick]] = {name: []}
    end_paths = [edge_path(band.loop_of(ref.edge), ref.edge) for ref in ends.edges]
    for ref, path in zip(ends.edges, end_paths, strict=True):
        middle = path_length(path) / 2
        inward = inward_normal(interior_side(band, ref.edge), direction_along(path, middle))
        ticks[name].append(Tick(BACK, point_along(path, middle), inward))
    half = bend.length / 2
    foot, ruling = bend.frame(half)
    ticks[name].append(Tick(FRONT, foot, ruling))
    try:
        reach = {
            BACK: min(end_ruling(bend.bottom, bend.side, end)[::2] for end in end_paths)[1],
            FRONT: bend.reach(outline, half),
        }
    except WrapError as exc:
        raise SceneError(f"wrapped Piece '{name}' can't stand up: {exc}") from exc
    if stand.carried:
        top = (foot[0] + ruling[0] * reach[FRONT], foot[1] + ruling[1] * reach[FRONT])
        ticks[name].append(Tick(FRONT, top, (-ruling[0], -ruling[1])))
    for label, u in ((BACK, 0.0), (FRONT, half)):
        at, (nx, ny) = bend.on_base(u)
        ticks.setdefault(stand.base.piece, []).append(Tick(label, at, (-nx, -ny)))
        for _, ref in stand.carried:
            rim = next((rim for rim in stand.rims if rim.piece == ref.piece), None)
            # A Piece laid on a folded Allowance has its edge the offset outside the fold.
            (x, y, _), _ = bend.at(u, rim.at(u) if rim else reach[label])
            out = rim.depth if rim else 0.0
            at = (x - nx * out, -y - ny * out)
            ticks.setdefault(ref.piece, []).append(Tick(label, at, (nx, ny)))
    return ticks


Faces = list[tuple[Point3, Point3]]
"""Per stitch hole: where the thread passes it on the Piece's outer face, and its inner face."""


FaceFinder = Callable[[list[Point]], Faces]
"""Where the thread passes each of a Piece's holes, given in its Design frame."""


def _face_finders(
    design: Design, z: dict[str, float], bends: dict[str, Bend], thickness: dict[str, float]
) -> dict[str, FaceFinder]:
    """Per Piece of a wrapped Item: flat at its height, or bent round."""

    def flat_faces(name: str) -> FaceFinder:
        return lambda points: [
            (_world(h, z[name] + thickness[name]), _world(h, z[name])) for h in points
        ]

    def bent_faces(name: str) -> FaceFinder:
        half = thickness[name] / 2

        def faces(points: list[Point]) -> Faces:
            placed = bends[name].place(points)
            return [
                (
                    (x + nx * half, y + ny * half, h + nz * half),
                    (x - nx * half, y - ny * half, h - nz * half),
                )
                for (x, y, h), (nx, ny, nz) in placed
            ]

        return faces

    return {
        p.name: bent_faces(p.name) if p.name in bends else flat_faces(p.name) for p in design.pieces
    }


def _partners(layout: SeamLayout, faces: dict[str, FaceFinder]) -> tuple[Faces, Faces, list[int]]:
    """A butt Seam's holes on its first side and on its second, and for each hole on the first
    the index of its partner on the second: the closest pairing in hole order."""
    a, b = layout.lines
    on_a, on_b = faces[a.piece](list(a.holes)), faces[b.piece](list(b.holes))
    n = len(on_b)
    pairings = [
        [order[(k + shift) % n] for k in range(n)]
        for order in (range(n), range(n - 1, -1, -1))
        for shift in (range(n) if a.closed or b.closed else [0])
    ]
    partners = min(
        pairings,
        key=lambda pairs: sum(
            math.dist(p[0], on_b[i][0]) for p, i in zip(on_a, pairs, strict=True)
        ),
    )
    return on_a, on_b, partners


def _baseball(run: StitchRun, on_a: Faces, on_b: Faces, partners: list[int]) -> SceneRun:
    """A butt Seam's thread: across the join from each hole on one side to its partner on the
    other, then on to the next hole."""
    hops = [hole for p, i in zip(on_a, partners, strict=True) for hole in (p, on_b[i])]
    return SceneRun(
        name=run.name,
        seams=[layout.seam.name for layout in run.layouts],
        stitch=run.stitch,
        front=[_p3(*f) for f, _ in hops],
        back=[_p3(*k) for _, k in hops],
    )


SIDE = "SIDE"
"""Marks the points a quarter of the way round from BACK, half-way to FRONT either way."""


def _brim(design: Design, stand: _Stand) -> Brim:
    """The Piece `stand`'s band stands in, its opening, and its width square out from the
    opening at the BACK and FRONT ticks (where the band's ends land, and half-way round) and
    at the SIDEs half-way between: round an opening symmetric front to back and side to side,
    a brim's widest and narrowest lie among them."""
    piece = design.piece(stand.base.piece)
    outline = sampled(piece.outline)
    widths: list[BrimWidth] = []
    whole = stand.bend.length
    marks = ((BACK, 0.0), (SIDE, whole / 4), (FRONT, whole / 2), (SIDE, whole * 3 / 4))
    for label, u in marks:
        (x, y), (nx, ny) = stand.bend.on_base(u)
        try:
            mm = ray_reach(outline, (x, y), (-nx, -ny))
        except WrapError as exc:
            raise SceneError(f"Piece '{piece.name}' has no rim round its opening: {exc}") from exc
        widths.append(
            BrimWidth(
                label=label, mm=_r(mm), inner=_p((x, y)), outer=_p((x - nx * mm, y - ny * mm))
            )
        )
    opening = sampled(piece.loop_of(stand.base.edge))
    return Brim(piece=piece.name, opening=[_p(q) for q in opening], widths=widths)


SWEATBAND_RUN = "sweatband"
"""The sweatband's stitching run, as the Build Sheet's Stitching table names it."""


def _sweatband_run(
    sweatband: Sweatband, bends: dict[str, Bend], thickness: dict[str, float]
) -> SceneRun:
    """The sweatband saddle stitched to the wrapped Piece through its own row: the thread on
    the wrapped Piece's grain side outside, and on the sweatband's face inside (the face the
    head meets); the row clears the backing strip, so it passes those two layers only."""
    name = sweatband.wrap.piece
    uvs = bends[name].uvs(list(sweatband.row.holes))
    return SceneRun(
        name=SWEATBAND_RUN,
        seams=[],
        stitch="saddle",
        front=[_on(bends[name].at, (u, v, thickness[name] / 2)) for u, v in uvs],
        back=[_on(bends[name].at, (u, v, -sweatband.inset)) for u, v in uvs],
    )


def _folded_run(run: StitchRun, on_a: Faces, on_b: Faces, partners: list[int]) -> SceneRun:
    """A fold-over Seam's thread on a wrapped Piece: on the flat Piece's top face over each of
    its holes, and under the wrapped Piece's fold, at its partner."""
    return SceneRun(
        name=run.name,
        seams=[layout.seam.name for layout in run.layouts],
        stitch=run.stitch,
        front=[_p3(*on_b[i][0]) for i in partners],
        back=[_p3(*inner) for _, inner in on_a],
    )


On = tuple[float, float, float]
"""A point carried by a wrapped Piece: how far along its bottom edge its ruling starts, how
far up that ruling it lies, and how far off the mid-surface, towards the grain side."""

Hop = tuple[str, Point]
"""A hole a thread passes: its Piece and where on it, in the Design frame; on a wrapped Piece,
how far along its bottom edge and up the ruling."""


def _on(surface: Surface, on: On) -> Point3:
    (x, y, z), (nx, ny, nz) = surface(on[0], on[1])
    return _p3(x + nx * on[2], y + ny * on[2], z + nz * on[2])


@dataclass
class _Band:
    """A wrapped Piece through the build, with what has been glued and sewn to it so far."""

    name: str
    bend: Bend
    """Assembled."""
    work: Bend
    """Lifted to where it is closed, sewn and turned."""
    height: float
    """Its longest ruling: how far it hangs below its bottom edge when inside out."""
    half: float
    """Half its thickness."""
    grid: list[list[On]]
    holes: list[On]
    z: dict[str, float]
    """Every flat Piece's assembled bottom-face height."""
    thickness: dict[str, float]
    strips: dict[str, list[list[On]]] = field(default_factory=dict[str, list[list[On]]])
    riders: list[str] = field(default_factory=list[str])
    """Flat Pieces sewn to its far edge, which move with that edge."""
    threads: dict[str, tuple[list[Hop], bool]] = field(
        default_factory=dict[str, tuple[list[Hop], bool]]
    )
    """Per run sewn so far: its holes in order, and whether it shows on the flesh side."""
    rims: tuple[_Rim, ...] = ()
    """Its fold-over Allowances, which fold in at its far edge."""
    turned_in: float = 0.0
    """How far they have turned in so far: 0 standing as cut, 1 lying level."""

    def rise(self, surface: Surface) -> float:
        """How far above its assembled height the far edge is (the fold, on a band with a
        fold-over Allowance)."""
        u, v, _ = self.grid[0][-2 if self.rims else -1]
        return surface(u, v)[0][2] - self.bend.at(u, v)[0][2]

    def folding(self, surface: Surface, fraction: float) -> Surface:
        """`surface` with every fold-over Allowance turned in `fraction` of the way."""
        for rim in self.rims if fraction else ():
            surface = _turned_in(surface, rim, self.bend, fraction)
        return surface

    def bent(self, rulings: list[list[On]], name: str, surfaces: list[Surface]) -> Bent:
        shapes = [self.folding(s, self.turned_in) for s in surfaces]
        return Bent(
            name=name,
            moments=[[[_on(s, on) for on in ruling] for ruling in rulings] for s in shapes],
            holes=[[_on(s, on) for on in self.holes] if name == self.name else [] for s in shapes],
        )

    def sewn(self, run: str, surfaces: list[Surface]) -> Sewn:
        hops, inside = self.threads[run]
        return Sewn(
            run=run,
            moments=[
                [
                    _on(self.folding(s, self.turned_in), (*at, -self.half if inside else self.half))
                    if piece == self.name
                    else _world(
                        at,
                        self.z[piece]
                        + (self.rise(s) if piece in self.riders else 0.0)
                        + (0.0 if inside else self.thickness[piece]),
                    )
                    for piece, at in hops
                ]
                for s in surfaces
            ],
        )

    def moved(self, surfaces: list[Surface]) -> tuple[list[Laid], list[Bent], list[Sewn]]:
        """The band and everything on it at each of `surfaces`."""
        return (
            [
                Laid(piece=p, z=[_r(self.z[p] + self.rise(s)) for s in surfaces])
                for p in self.riders
            ],
            [
                self.bent(self.grid, self.name, surfaces),
                *(self.bent(rulings, name, surfaces) for name, rulings in self.strips.items()),
            ],
            [self.sewn(run, surfaces) for run in self.threads],
        )

    def seam_strip(self, width: float) -> list[list[On]]:
        """A strip `width` wide on the flesh side, centred on the join of the band's two ends:
        on the flat band, half of it runs up beside each end edge."""
        bend, top = self.bend, self.grid[0][-1][1]
        n = max(1, math.ceil(top / MOMENT_STEP_MM))
        heights = [top * k / n for k in range(n + 1)]
        off = -(self.half + BACKING_STRIP_THICKNESS.value / 2)

        def beside(u: float, by: float) -> list[tuple[float, float]]:
            (fx, fy), (rx, ry) = bend.frame(u)
            tx, ty = direction_along(bend.bottom, u)
            return bend.uvs([(fx + rx * v + tx * by, fy + ry * v + ty * by) for v in heights])

        sides = zip(beside(bend.length, -width / 2), heights, beside(0.0, width / 2), strict=True)
        return [[(*a, off), (bend.length, v, off), (*b, off)] for a, v, b in sides]

    def base_strip(self, width: float, under: float) -> list[list[Point3]]:
        """A strip `width` wide centred on the join to the Piece the band stands in: half up
        the band's flesh side, half out under that Piece, whose bottom face is at `under`."""
        off = -(self.half + BACKING_STRIP_THICKNESS.value / 2)
        z = under - BACKING_STRIP_THICKNESS.value / 2
        rulings: list[list[Point3]] = []
        for ruling in self.grid:
            u = ruling[0][0]
            (qx, qy), (nx, ny) = self.bend.on_base(u)
            x, y, _ = _on(self.bend.at, (u, 0.0, off))
            rulings.append(
                [
                    _on(self.bend.at, (u, width / 2, off)),
                    _p3(x, y, z),
                    _world((qx - nx * width / 2, qy - ny * width / 2), z),
                ]
            )
        return rulings


def _rulings(
    design: Design, name: str, ends: Seam, bend: Bend, outline: list[Point]
) -> list[tuple[float, float]]:
    band = design.piece(name)
    paths = [edge_path(band.loop_of(ref.edge), ref.edge) for ref in ends.edges]
    try:
        return bend.rulings(outline, paths)
    except WrapError as exc:
        raise SceneError(f"wrapped Piece '{name}' can't stand up: {exc}") from exc


def _band(
    name: str,
    stand: _Stand,
    rulings: list[tuple[float, float]],
    holes: list[Point],
    z: dict[str, float],
    thickness: dict[str, float],
) -> _Band:
    every = max(1, round(MOMENT_STEP_MM / STEP_MM))
    height = max(length for _, length in rulings)
    bench = z[stand.base.piece] + thickness[stand.base.piece] + height + BENCH_CLEARANCE_MM
    return _Band(
        name=name,
        bend=stand.bend,
        work=replace(stand.bend, z=bench),
        height=height,
        half=thickness[name] / 2,
        grid=[
            # With a fold-over Allowance, a point on the fold, then one on the edge past it.
            [(u, wall * k / TURN_MOMENTS, 0.0) for k in range(TURN_MOMENTS + 1)]
            + ([(u, length, 0.0)] if stand.rims else [])
            for u, length in [*rulings[:-1:every], rulings[-1]]
            for wall in [stand.rims[0].at(u) if stand.rims else length]
        ],
        holes=[(u, v, 0.0) for u, v in stand.bend.uvs(holes)],
        z=z,
        thickness=thickness,
        rims=stand.rims,
    )


def _hops(layout: SeamLayout, partners: list[int], bands: dict[str, _Band]) -> list[Hop]:
    """A butt Seam's holes in the order its thread passes them: each on its first side, then
    that hole's partner on the second."""

    def on(line: StitchLine, holes: list[Point]) -> list[Point]:
        return bands[line.piece].bend.uvs(holes) if line.piece in bands else holes

    a, b = layout.lines
    pairs = zip(on(a, list(a.holes)), on(b, [b.holes[i] for i in partners]), strict=True)
    return [hop for first, second in pairs for hop in ((a.piece, first), (b.piece, second))]


NOTE_CHARS = 60
"""About how many characters of a step's note fit on a caption line."""


def _worked(
    design: Design, bent: set[str], pieces: tuple[str, ...], edges: tuple[str, ...]
) -> tuple[str | None, list[Worked]]:
    """What a step works where it lies, as the Build Sheet names it (`piece:edge`), for a
    caption and to mark: each edge as a line on its Piece, or the Piece whole. A wrapped
    Piece already `bent` is marked whole, its flat edges being no longer where it is."""
    lines: dict[str, list[list[Point]]] = {name: [] for name in pieces}
    for written in edges:
        piece = next(p for p in design.pieces if written.startswith(f"{p.name}:"))
        edge = written.removeprefix(f"{piece.name}:")
        line = [] if piece.name in bent else walked(edge_path(piece.loop_of(edge), edge))
        lines.setdefault(piece.name, []).append([_p(q) for q in line])
    works = [
        Worked(piece=piece.name, edges=[line for line in lines[piece.name] if line])
        for piece in design.pieces
        if piece.name in lines
    ]
    named = ", ".join(edges)
    if len(named) > NOTE_CHARS:
        named = f"edges of {', '.join(work.piece for work in works)}"
    return named or None, works


def _steps(
    design: Design,
    z: dict[str, float],
    thickness: dict[str, float],
    bands: dict[str, _Band],
    hops: dict[str, list[Hop]],
    sewn: dict[str, list[Point3]],
    folded: list[Folded],
) -> tuple[list[Supply], list[SceneStep]]:
    """What every Build Sheet step does in 3D, in the Build Sheet's order and under its numbers
    and titles (some in several parts), and the leather those steps add. `z`: each flat Piece's
    bottom face as it is glued or joined; `sewn`: each stitching run's thread as it is sewn."""
    supplies: list[Supply] = []
    steps: list[SceneStep] = []
    bent: set[str] = set()

    def show(
        at: tuple[int, Step],
        note: str | None = None,
        lays: list[Laid] | None = None,
        bends: list[Bent] | None = None,
        threads: list[Sewn] | None = None,
        works: list[Worked] | None = None,
        seen_from: Literal["above", "overhead", "below"] = "above",
        fills: str | None = None,
    ) -> None:
        number, step = at
        steps.append(
            SceneStep(
                number=number,
                title=step.title,
                note=note,
                seen_from=seen_from,
                lays_out=isinstance(step.shows, Print),
                cuts=isinstance(step.shows, Cut),
                punches=isinstance(step.shows, Punch),
                works=works or [],
                lays=lays or [],
                bends=bends or [],
                threads=threads or [],
                folds=folded if isinstance(step.shows, Fold) else [],
                fills=fills,
            )
        )

    faces = {reach.pocket.name: reach.face for reach in pocket_reaches(design)}

    for at in enumerate(construction_steps(design), start=1):
        match at[1].shows:
            case Print():
                show(at, "the Pattern printed on paper")
            case Cut():
                pieces = ", ".join(piece.name for piece in design.pieces)
                show(at, f"the Pattern laid on the leather and traced, then cut: {pieces}")
            case Work(pieces=pieces, edges=edges):
                note, works = _worked(design, bent, pieces, edges)
                show(at, note, works=works)
            case Stack():
                carry = max(z[name] + thickness[name] for name in z) + BENCH_CLEARANCE_MM
                order = sorted(z, key=lambda name: z[name])
                show(at, lays=[Laid(piece=name, z=[_r(carry), _r(z[name])]) for name in order])
            case Fold(edges=edges):
                show(at, works=_worked(design, bent, (), edges)[1])
            case Punch(holes=holes):
                named = [f"{name} {count}" for name, count in holes if name]
                counts = [count for _, count in holes]
                pitch = design.stitching.pitch if design.stitching else 0.0
                show(
                    at,
                    (
                        f"{sum(counts)} stitch holes: {', '.join(named)}"
                        if named
                        else f"{' + '.join(map(str, counts))} stitch holes through the glued layers"
                    )
                    + f", {pitch:g} mm Pitch",
                )
            case Sew():
                show(at, threads=[Sewn(run=run, moments=[front]) for run, front in sewn.items()])
            case Close(piece=name, seam=seam, backing=width):
                band = bands[name]
                half = band.work.length / 2
                stand = [band.work.stood(k / STAND_MOMENTS) for k in range(STAND_MOMENTS + 1)]
                roll = [
                    band.work.rolled(half * k / ROLL_MOMENTS) for k in range(1, ROLL_MOMENTS + 1)
                ]
                show(at, None, *band.moved([*stand, *roll]))
                bent.add(name)
                strip = f"{seam} backing strip"
                supplies.append(
                    Supply(name=strip, thickness=BACKING_STRIP_THICKNESS.value, colour=SUEDE_COLOUR)
                )
                band.strips[strip] = band.seam_strip(width)
                band.threads[seam] = (hops[seam], False)
                show(
                    at,
                    f"a backing strip glued behind Seam '{seam}', then stitched",
                    bends=[band.bent(band.strips[strip], strip, [band.work.at])],
                    threads=[band.sewn(seam, [band.work.at])],
                )
            case SewIn(piece=top, into=name, seam=seam):
                band = bands[name]
                folds = [
                    band.work.turned(band.height * k / TURN_MOMENTS)
                    for k in range(1, TURN_MOMENTS + 1)
                ]
                show(at, f"{name} turned inside out, grain side in", *band.moved(folds))
                band.riders.append(top)
                band.threads[seam] = (hops[seam], True)
                carry = band.work.z + BENCH_CLEARANCE_MM
                sunk = z[top] + band.rise(folds[-1])
                show(
                    at,
                    f"{top} set into {name} grain to grain, then stitched",
                    lays=[Laid(piece=top, z=[_r(carry), _r(sunk)])],
                    threads=[band.sewn(seam, [folds[-1]])],
                    seen_from="overhead",
                )
            case FoldOn(piece=top, into=name, seam=seam):
                band = bands[name]
                [rim] = [rim for rim in band.rims if rim.seam == seam]
                turning = [
                    band.folding(band.work.at, k / FOLD_MOMENTS) for k in range(1, FOLD_MOMENTS + 1)
                ]
                show(
                    at, f"{rim.side}'s {rim.depth:.2f} mm Allowance folded in", *band.moved(turning)
                )
                band.turned_in = 1.0
                band.riders.append(top)
                band.threads[seam] = (hops[seam], False)
                laid = z[top] + band.rise(band.work.at)
                show(
                    at,
                    f"{top} laid on it, then stitched",
                    lays=[Laid(piece=top, z=[_r(laid + BENCH_CLEARANCE_MM), _r(laid)])],
                    threads=[band.sewn(seam, [band.work.at])],
                    seen_from="overhead",
                )
            case Turn(piece=name):
                band = bands[name]
                folds = [
                    band.work.turned(band.height * k / TURN_MOMENTS)
                    for k in range(TURN_MOMENTS - 1, 0, -1)
                ]
                show(at, None, *band.moved([*folds, band.work.at]))
            case Stand(piece=name, on=base, seam=seam, backing=width):
                band = bands[name]
                show(at, f"{base} laid grain side up", lays=[Laid(piece=base, z=[_r(z[base])])])
                lays, bends, threads = band.moved([band.bend.at])
                strip = f"{seam} backing strip"
                supplies.append(
                    Supply(name=strip, thickness=BACKING_STRIP_THICKNESS.value, colour=SUEDE_COLOUR)
                )
                under = Bent(name=strip, moments=[band.base_strip(width, z[base])], holes=[[]])
                show(
                    at,
                    f"{name} stood in {base}, backed with a strip, then stitched",
                    lays,
                    [*bends, under],
                    [*threads, Sewn(run=seam, moments=[sewn[seam]])],
                )
            case Form(piece=piece, lift=lift):
                if lift:
                    raise SceneError(
                        f"the Build Sheet wet-forms Piece '{piece}' with {lift:g} mm of lift at "
                        "its rim, a shape the scene can't draw yet; teach the scene that shape"
                    )
                show(
                    at,
                    f"{piece} is cut and worn flat; forming only sets it flat",
                    works=[Worked(piece=piece, edges=[])],
                )
            case Line(band=sweatband):
                band = bands[sweatband.wrap.piece]
                name = f"{band.name} sweatband"
                colour = _colour(sweatband.tannage, sweatband.weight_oz)
                supplies.append(Supply(name=name, thickness=_r(sweatband.thickness), colour=colour))
                off = -sweatband.middle
                rulings: list[list[On]] = [
                    [(ruling[0][0], 0.0, off), (ruling[0][0], SWEATBAND_WIDTH.value, off)]
                    for ruling in band.grid
                ]
                # Offered up from below the Piece the band stands in, then pushed home.
                drop = band.bend.z + SWEATBAND_WIDTH.value + BENCH_CLEARANCE_MM
                offered = replace(band.bend, z=band.bend.z - drop).at
                show(
                    at,
                    bends=[band.bent(rulings, name, [offered, band.bend.at])],
                    seen_from="below",
                )
                show(
                    at,
                    "saddle stitched through its own row",
                    threads=[Sewn(run=SWEATBAND_RUN, moments=[sewn[SWEATBAND_RUN]])],
                    seen_from="below",
                )
            case Fill(pockets=pockets):
                # The stack's front face is its top: a Pocket opening on the back shows from below.
                for name in pockets:
                    pocket = next(p for p in design.pockets if p.name == name)
                    show(
                        at,
                        f"Pocket '{name}': {pocket.contents.describe()}",
                        fills=name,
                        seen_from="below" if faces.get(name) == "back" else "above",
                    )
            case _ as unknown:
                assert_never(unknown)
    return supplies, steps


def _pocket_gaps(design: Design, order: list[str]) -> list[tuple[int, int]]:
    """Per Pocket: the index in `order` of the layer its contents lie on, and how many cards
    already lie in that gap from earlier Pockets."""
    stitched = {seam.name: {ref.piece for ref in seam.edges} for seam in design.seams}
    filled: dict[int, int] = {}
    gaps: list[tuple[int, int]] = []
    for pocket in design.pockets:
        rank = order.index(pocket.opening.piece)
        partners = [
            r
            for r in (rank - 1, rank + 1)
            if 0 <= r < len(order) and all(order[r] in stitched[s] for s in pocket.seams)
        ]
        if len(partners) != 1:
            raise SceneError(
                f"Pocket '{pocket.name}' lies on no single side of Piece '{pocket.opening.piece}': "
                "exactly one neighbouring layer in layer_order must be stitched by every one of "
                "its Seams"
            )
        below = min(rank, partners[0])
        gaps.append((below, filled.get(below, 0)))
        filled[below] = filled.get(below, 0) + pocket.contents.count
    return gaps


def _thread(
    layouts: tuple[SeamLayout, ...],
    rank: dict[str, int],
    z: dict[str, float],
    top: dict[str, float],
) -> tuple[list[Point3], list[Point3]]:
    """Front and back threads through the run's holes, each Seam oriented to carry on from the
    one before; a hole two Seams share is visited once."""
    sides: list[tuple[StitchLine, StitchLine]] = [
        (max(lay.lines, key=lambda s: rank[s.piece]), min(lay.lines, key=lambda s: rank[s.piece]))
        for lay in layouts
    ]
    front: list[Point3] = []
    back: list[Point3] = []
    last: Point | None = None
    for i, (upper, lower) in enumerate(sides):
        order = list(range(len(upper.holes)))
        if last is not None:
            if math.dist(upper.holes[-1], last) < math.dist(upper.holes[0], last):
                order.reverse()
        elif i + 1 < len(sides):
            following = sides[i + 1][0].holes
            ends = (following[0], following[-1])
            if min(math.dist(upper.holes[0], e) for e in ends) < min(
                math.dist(upper.holes[-1], e) for e in ends
            ):
                order.reverse()
        if last is not None and math.dist(upper.holes[order[0]], last) <= LENGTH_MM:
            order = order[1:]
        front += [_world(upper.holes[k], top[upper.piece]) for k in order]
        back += [_world(lower.holes[k], z[lower.piece]) for k in order]
        last = upper.holes[order[-1]] if order else last
    return front, back


@dataclass(frozen=True)
class _Stacked:
    """Every Piece flat in its Layer Order."""

    glued: dict[str, float]
    """Each Piece's bottom face as the stack is glued: layer on layer."""
    swell: dict[str, float]
    """How far the full Pockets under each Piece lift its middle above that."""
    runs: list[SceneRun]
    sewn: dict[str, list[Point3]]
    """Each run's thread on the glued stack, as it is sewn."""
    contents: list[SceneContent]
    loads: list[Load]


def _stacked_assembly(
    design: Design, layouts: list[SeamLayout], thickness: dict[str, float]
) -> _Stacked:
    """The stack as glued, saddle-stitch runs, and the cards that then lift it."""
    order = _layer_order(design)
    rank = {name: i for i, name in enumerate(order)}
    _laid_as_drawn(layouts, rank)
    gaps = _pocket_gaps(design, order)
    card = ID1_CARD_THICKNESS.value
    under: dict[int, float] = {}
    for first, _ in _turned(layouts):
        # The turned Allowance lies under its own Piece, on the layer below.
        below = rank[first.piece] - 1
        under[below] = under.get(below, 0.0) + thickness[first.piece]
    glued: dict[str, float] = {}
    height = 0.0
    for i, name in enumerate(order):
        glued[name] = height
        height += thickness[name] + under.get(i, 0.0)
    stitched = stitch_runs(layouts)

    def threads(risen: dict[str, float]) -> dict[str, tuple[list[Point3], list[Point3]]]:
        """Each run's front and back thread, the Pieces' middles risen so far."""
        z = {name: glued[name] + risen[name] for name in order}
        top = {name: z[name] + thickness[name] for name in order}
        return {run.name: _thread(run.layouts, rank, z, top) for run in stitched}

    risen = dict.fromkeys(order, 0.0)
    sewn = {run: front for run, (front, _) in threads(risen).items()}
    # Filled lowest first, so each Pocket's contents go in on a layer that has done rising.
    loads: list[Load] = []
    filling = sorted(zip(design.pockets, gaps, strict=True), key=lambda found: found[1][0])
    for pocket, (below, _) in filling:
        before = threads(risen)
        for name in order[below + 1 :]:
            risen[name] += pocket.contents.count * card
        loads.append(
            Load(
                pocket=pocket.name,
                lifts=[Lift(piece=name, swell=_r(risen[name])) for name in order[below + 1 :]],
                threads=[
                    Sewn(run=run, moments=[front])
                    for run, (front, _) in threads(risen).items()
                    if front != before[run][0]
                ],
            )
        )
    top = {name: glued[name] + risen[name] + thickness[name] for name in order}
    runs = [
        SceneRun(
            name=run.name,
            seams=[lay.seam.name for lay in run.layouts],
            stitch=run.stitch,
            front=front,
            back=back,
        )
        for run, (front, back) in zip(stitched, threads(risen).values(), strict=True)
    ]
    contents: list[SceneContent] = []
    for pocket, (below, before) in zip(design.pockets, gaps, strict=True):
        frame, (across, deep) = card_rest(design, pocket)
        centre = frame.at(across, deep)
        base = top[order[below]] + before * card
        contents += [
            SceneContent(
                pocket=pocket.name,
                type=pocket.contents.type,
                size=_p3(ID1_CARD_WIDTH.value, ID1_CARD_HEIGHT.value, card),
                centre=_world(centre, base + card * (k + 0.5)),
                across=_world(frame.across, 0),
                inward=_world(frame.inward, 0),
                colour=CONTENT_COLOURS[design.pockets.index(pocket) % len(CONTENT_COLOURS)],
            )
            for k in range(pocket.contents.count)
        ]
    return _Stacked(glued, risen, runs, sewn, contents, loads)


def _lifted(
    loop: list[Point], lines: list[tuple[StitchLine, float]], pitch: float
) -> tuple[list[Point], list[Point]]:
    """A flat Piece's outline in points at most ARC_STEP_MM apart and, per point, where the
    middle that Pockets lift begins: the point itself where the edge is free to rise, or the
    point `offset` in from it, on the Stitch Line, where the edge is stitched down. `lines`:
    the Piece's Stitch Lines, each with its offset. Stitched down reaches half a Pitch past a
    line's holes, so the round of a corner between two Seams stays down with them."""
    ring: list[Point] = []
    for a, b in zip(loop, loop[1:] + loop[:1], strict=True):
        steps = max(1, math.ceil(math.dist(a, b) / ARC_STEP_MM))
        ring += [
            _p((a[0] + (b[0] - a[0]) * k / steps, a[1] + (b[1] - a[1]) * k / steps))
            for k in range(steps)
        ]
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1], strict=True))
    side = 1 if area > 0 else -1
    inside: list[Point] = []
    for i, point in enumerate(ring):
        held = [
            offset
            for line, offset in lines
            if any(math.dist(point, hole) <= offset + pitch / 2 for hole in line.holes)
        ]
        if not held:
            inside.append(point)
            continue
        before, after = ring[i - 1], ring[(i + 1) % len(ring)]
        span = math.dist(before, after)
        nx, ny = inward_normal(side, ((after[0] - before[0]) / span, (after[1] - before[1]) / span))
        inside.append(_p((point[0] + nx * min(held), point[1] + ny * min(held))))
    return ring, inside


def _laid_as_drawn(layouts: list[SeamLayout], rank: dict[str, int]) -> None:
    """A flat Item is laid as drawn, so a lap, fold-over or sandwich Seam's Stitch Lines must
    lie on each other in the Design, and its Layer Order must put each side where the kind
    puts it (ADR 0007)."""
    for layout in layouts:
        if not layout.has_allowance:
            continue
        name, (first, *rest) = layout.seam.name, layout.lines
        for line in rest:
            off = max(min(math.dist(h, o) for o in line.holes) for h in first.holes)
            if off > MEET_MM:
                raise SceneError(
                    f"Seam '{name}': {first.piece}:{first.edge}'s Stitch Line lies {off:.2f} mm "
                    f"off {line.piece}:{line.edge}'s in the Design; a flat Item is laid as drawn, "
                    f"so draw {first.piece} where it lies once joined, its Stitch Line on "
                    f"{line.piece}:{line.edge}'s"
                )
        under = [rank[line.piece] for line in rest]
        match layout.seam.kind:
            case "lap" if rank[first.piece] < under[0]:
                reason = f"{first.piece} laps over {rest[0].piece}; list {first.piece} after"
            case "fold-over" if rank[first.piece] != under[0] + 1:
                reason = (
                    f"{first.piece}'s Allowance turns onto {rest[0].piece}; list {first.piece} "
                    "straight after"
                )
            case "sandwich" if not min(under) < rank[first.piece] < max(under):
                reason = f"{first.piece}'s flange lies between the layers; list it between"
            case _:
                continue
        layers = " and ".join(line.piece for line in rest)
        raise SceneError(f"Seam '{name}': {reason} {layers} in layer_order")


def _turned(layouts: list[SeamLayout]) -> list[tuple[StitchLine, SeamLayout]]:
    """The Allowances a flat Item turns: each fold-over Seam's first side, folded under its own
    Piece at its Stitch Line onto the second. A sandwich flange lies flat between its layers,
    where it is drawn."""
    return [(layout.lines[0], layout) for layout in layouts if layout.seam.kind == "fold-over"]


@dataclass(frozen=True)
class _Strip:
    """A turned Allowance: per ruling square across it, its point on the fold and the point
    on the edge it runs out to."""

    name: str
    piece: str
    edge: Path
    rulings: list[tuple[Point, Point]]


def _strip(design: Design, line: StitchLine, depth: float) -> _Strip:
    piece = design.piece(line.piece)
    edge = edge_path(piece.loop_of(line.edge), line.edge)
    side, length = interior_side(piece, line.edge), path_length(edge)
    n = max(2, math.ceil(length / MOMENT_STEP_MM))
    rulings: list[tuple[Point, Point]] = []
    for k in range(n + 1):
        (px, py), (nx, ny) = (
            point_along(edge, length * k / n),
            inward_normal(side, direction_along(edge, length * k / n)),
        )
        rulings.append(((px + nx * depth, py + ny * depth), (px, py)))
    return _Strip(f"{line.piece}:{line.edge} Allowance", line.piece, edge, rulings)


def _turning(strip: _Strip, half: float, angle: float) -> list[list[Point3]]:
    """The Allowance's mid-surface turned `angle` about its fold, down and back under its Piece
    (pi: flat under it), in the Piece's own frame; `half` is half its thickness. Each ruling
    turns as one rigid piece about the fold's line on the Piece's bottom face."""
    s, c = math.sin(angle), math.cos(angle)
    shape: list[list[Point3]] = []
    for (fx, fy), (px, py) in strip.rulings:
        depth = math.dist((fx, fy), (px, py))
        nx, ny = (px - fx) / depth, (fy - py) / depth
        x, y, h = fx + half * s * nx, -fy + half * s * ny, half * c
        shape.append([_p3(x, y, h), _p3(x + depth * c * nx, y + depth * c * ny, h - depth * s)])
    return shape


def _body(piece: Piece, strips: list[_Strip]) -> list[list[Point]]:
    """The Piece's loops as polygons, each turned Allowance cut off along its fold."""
    loops: list[list[Point]] = []
    for loop in piece.loops:
        polygon = sampled(loop)
        for strip in strips:
            on = [distance_to_path(strip.edge, p) <= MEET_MM for p in polygon]
            folds = [fold for fold, _ in strip.rulings]
            if all(on):
                polygon = folds[:-1]
            elif any(on):
                start = next(i for i in range(len(on)) if on[i] and not on[i - 1])
                turn = range(start, start + len(on))
                polygon = folds + [polygon[i % len(on)] for i in turn if not on[i % len(on)]]
        loops.append([_p(q) for q in polygon])
    return loops


def _stitchable_layouts(design: Design) -> list[SeamLayout]:
    layouts = seam_layouts(design)
    for layout in layouts:
        if not layout.stitchable:
            raise SceneError(
                f"Seam '{layout.seam.name}' is too short to stitch; `leatherwork check` says why"
            )
    return layouts


def build_scene(design: Design) -> Scene:
    materials = _materials(design)
    thickness = {name: m.weight_oz * OZ_TO_MM.value for name, m in materials.items()}
    layouts = _stitchable_layouts(design)
    holes = holes_by_piece(design)
    outlines = {piece.name: sampled(piece.outline) for piece in design.pieces}

    wraps = {p.name: seam for p in design.pieces if (seam := design.wrap_seam(p.name))}
    bends: dict[str, Bend] = {}
    rulings: dict[str, list[tuple[float, float]]] = {}
    bands: dict[str, _Band] = {}
    hops: dict[str, list[Hop]] = {}
    brims: list[Brim] = []
    if wraps:
        z, stands = _wrapped_assembly(design, wraps, thickness, layouts)
        bends = {name: stand.bend for name, stand in stands.items()}
        brims = [_brim(design, stand) for stand in stands.values()]
        for name, stand in stands.items():
            rulings[name] = _rulings(design, name, wraps[name], stand.bend, outlines[name])
            bands[name] = _band(name, stand, rulings[name], holes.get(name, []), z, thickness)
        faces = _face_finders(design, z, bends, thickness)
        runs: list[SceneRun] = []
        for run in stitch_runs(layouts):
            [layout] = run.layouts
            on_a, on_b, partners = _partners(layout, faces)
            if layout.seam.kind == "fold-over":
                # Saddle stitched down through the flat Piece and the Allowance under it.
                runs.append(_folded_run(run, on_a, on_b, partners))
                top = layout.lines[1]
                hops[layout.seam.name] = [(top.piece, top.holes[i]) for i in partners]
                continue
            runs.append(_baseball(run, on_a, on_b, partners))
            hops[layout.seam.name] = _hops(layout, partners, bands)
        runs += [_sweatband_run(sweatband, bends, thickness) for sweatband in sweatbands(design)]
        contents: list[SceneContent] = []
        glued, swell, loads = z, dict.fromkeys(z, 0.0), list[Load]()
        # The sweatband is sewn from inside the crown, where its thread shows.
        sewn = {run.name: run.back if run.name == SWEATBAND_RUN else run.front for run in runs}
    else:
        stacked = _stacked_assembly(design, layouts, thickness)
        glued, swell, loads = stacked.glued, stacked.swell, stacked.loads
        z = {name: glued[name] + swell[name] for name in glued}
        runs, sewn, contents = stacked.runs, stacked.sewn, stacked.contents
    # A wrapped Piece turns its Allowance with its own shape (`_Band.folding`), not as a strip.
    turned = [] if wraps else _turned(layouts)
    strips = [_strip(design, line, allowance_depth(layout)) for line, layout in turned]
    folded = [
        Folded(
            name=strip.name,
            moments=[
                _turning(strip, thickness[strip.piece] / 2, math.pi * k / FOLD_MOMENTS)
                for k in range(1, FOLD_MOMENTS + 1)
            ],
        )
        for strip in strips
    ]
    supplies, steps = _steps(design, glued, thickness, bands, hops, sewn, folded)
    bodies = {
        piece.name: _body(piece, [strip for strip in strips if strip.piece == piece.name])
        for piece in design.pieces
    }

    def assembled(name: str) -> Flat | Wrapped:
        if name not in bends:
            lines = [
                (line, layout.offset)
                for layout in layouts
                for line in layout.lines
                if line.piece == name
            ]
            pitch = design.stitching.pitch if design.stitching else 0.0
            rim, inside = _lifted(bodies[name][0], lines, pitch) if swell[name] else ([], [])
            return Flat(z=_r(z[name]), swell=_r(swell[name]), rim=rim, inside=inside)
        bend = bends[name]
        flat: list[tuple[Point, Point]] = []
        bent: list[tuple[Point3, Point3]] = []
        for u, length in rulings[name]:
            (fx, fy), (rx, ry) = bend.frame(u)
            flat.append((_p((fx, fy)), _p((fx + rx * length, fy + ry * length))))
            bent.append((_p3(*bend.at(u, 0)[0]), _p3(*bend.at(u, length)[0])))
        first, second = (ref.edge for ref in wraps[name].edges)
        return Wrapped(
            ends=(first, second),
            flat=flat,
            bent=bent,
            holes=[_p3(*point) for point, _ in bend.place(holes.get(name, []))],
        )

    hide = hide_layout(design)
    pieces = [
        ScenePiece(
            name=piece.name,
            outline=[_p(q) for q in outlines[piece.name]],
            cutouts=[[_p(q) for q in sampled(cutout)] for cutout in piece.cutouts],
            body=bodies[piece.name],
            allowances=[
                Allowance(name=strip.name, rulings=_turning(strip, thickness[piece.name] / 2, 0))
                for strip in strips
                if strip.piece == piece.name
            ],
            holes=[_p(h) for h in holes.get(piece.name, [])],
            thickness=_r(thickness[piece.name]),
            colour=_colour(materials[piece.name].tannage, materials[piece.name].weight_oz),
            hide_offset=_p(hide.offsets[piece.name]),
            assembled=assembled(piece.name),
        )
        for piece in design.pieces
    ]
    return Scene(
        name=design.name,
        pitch=design.stitching.pitch if design.stitching else None,
        hide=Hide(width=_r(hide.width), height=_r(hide.height)),
        pieces=pieces,
        stitch_runs=runs,
        contents=contents,
        loads=loads,
        supplies=supplies,
        brims=brims,
        steps=steps,
    )


def _orientation(design: Design, wraps: dict[str, Seam]) -> dict[str, Marks]:
    thickness = {name: m.weight_oz * OZ_TO_MM.value for name, m in _materials(design).items()}
    layouts = _stitchable_layouts(design)
    z, stands = _wrapped_assembly(design, wraps, thickness, layouts)
    ticks: dict[str, list[Tick]] = {}
    for name, stand in stands.items():
        outline = sampled(design.piece(name).outline)
        for piece, found in _ticks(design, name, wraps[name], stand, outline).items():
            ticks.setdefault(piece, []).extend(found)
    # Each Seam's stitching starts at the first pair of holes the scene's thread joins.
    faces = _face_finders(design, z, {n: stand.bend for n, stand in stands.items()}, thickness)
    starts: dict[str, list[Point]] = {}
    for layout in layouts:
        a, b = layout.lines
        partner = _partners(layout, faces)[2][0]
        for piece, hole in ((a.piece, a.holes[0]), (b.piece, b.holes[partner])):
            ringed = starts.setdefault(piece, [])
            if all(math.dist(hole, other) > LENGTH_MM for other in ringed):
                ringed.append(hole)
    return {
        piece.name: Marks(tuple(ticks.get(piece.name, [])), tuple(starts.get(piece.name, [])))
        for piece in design.pieces
    }


def orientation(design: Design) -> dict[str, Marks]:
    """What the Pattern marks on each Piece of an Item built round a wrapped Piece, from the
    same assembly `build_scene` lays out, so Pattern and scene can't disagree. Empty for an
    Item with no wrapped Piece, and for one that has no assembly (Check `assembly` says
    why, and blocks the Pattern)."""
    wraps = {p.name: seam for p in design.pieces if (seam := design.wrap_seam(p.name))}
    if not wraps:
        return {}
    try:
        return _orientation(design, wraps)
    except SceneError:
        return {}


def scene_json_schema() -> dict[str, Any]:
    return Scene.model_json_schema()
