"""Scene: a Design's assembly as data, for rendering it in 3D (ADR 0003).

Two frames, both in mm. 2D points (outlines, holes) are in the Design frame: x right, y down,
as the Design and Pattern draw them. 3D points are in the world frame, right-handed with z up:
Design point (x, y) at height h is world (x, -y, h). Every Piece shares the Design frame when
assembled, so a Seam's holes line up through the stack.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from leatherwork.design import Design, EdgeRef, Material, Outline, Point, Seam
from leatherwork.geometry import (
    ArcTo,
    arc_angles,
    arc_center,
    direction_along,
    edge_path,
    interior_side,
    inward_normal,
    outline_path,
    path_length,
    point_along,
    reversed_path,
)
from leatherwork.pockets import card_rest
from leatherwork.renderers.svg import hide_layout
from leatherwork.rules import ID1_CARD_HEIGHT, ID1_CARD_THICKNESS, ID1_CARD_WIDTH, OZ_TO_MM
from leatherwork.stitching import (
    SeamLayout,
    StitchLine,
    StitchRun,
    holes_by_piece,
    seam_layouts,
    stitch_runs,
)
from leatherwork.tolerances import LENGTH_MM, MEET_MM
from leatherwork.wrapping import BACK, FRONT, STEP_MM, Bend, Marks, Tick, WrapError, end_ruling

Point3 = tuple[float, float, float]

ARC_STEP_MM = 1.0
"""Longest arc length between outline samples."""
DIGITS = 4
"""Decimal places written, 0.1 micron: far below any tolerance, and keeps output stable."""

TANNAGE_COLOURS: dict[str, Point3] = {
    "vegetable": (0.42, 0.21, 0.08),
    "chrome": (0.10, 0.07, 0.05),
    "combination": (0.26, 0.13, 0.06),
}
COLOUR_WEIGHT_OZ = 2.0
"""The weight shown at the tannage's own colour; heavier leather is drawn darker."""


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Hide(_Model):
    """The Pattern's sheet laid on the hide: the Pattern SVG's page, in mm."""

    width: float
    height: float


class Flat(_Model):
    """Lies flat: Design point (x, y) spans world (x, -y, z) up to (x, -y, z + thickness)."""

    form: Literal["flat"] = "flat"
    z: float = Field(description="Height of the Piece's bottom face in mm.")


class Wrapped(_Model):
    """Bent round until its end edges meet, standing in the Cutout its bottom edge is joined
    to (`leatherwork.wrapping`). The bent band is a strip of straight rulings, each running up
    from its bottom edge; `flat` and `bent` list the same rulings, from one end edge to the
    other, so a renderer can bend the flat strip into place."""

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


class ScenePiece(_Model):
    name: str
    outline: list[Point] = Field(
        description="Closed cut outline as a polygon in the Design frame; arcs sampled, "
        "the start point not repeated."
    )
    cutouts: list[list[Point]] = Field(description="Each Cutout as a polygon, like `outline`.")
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


def _sampled(outline: Outline) -> list[Point]:
    path = outline_path(outline)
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
    if math.dist(points[0], points[-1]) <= LENGTH_MM:
        points.pop()
    return points


def _colour(material: Material) -> Point3:
    shade = math.sqrt(COLOUR_WEIGHT_OZ / material.weight_oz)
    r, g, b = (min(1.0, c * shade) for c in TANNAGE_COLOURS[material.tannage])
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
class _Stand:
    """How a wrapped Piece is built into the Item."""

    bend: Bend
    base: EdgeRef
    """The Cutout's Closed Edge it stands in."""
    carried: tuple[tuple[EdgeRef, EdgeRef], ...]
    """Each of its other joined edges, with the flat Piece's edge that lies on it."""


def _wrapped_assembly(
    design: Design, wraps: dict[str, Seam], thickness: dict[str, float]
) -> tuple[dict[str, float], dict[str, _Stand]]:
    """Each flat Piece's bottom-face height and how each wrapped Piece stands. A wrapped Piece
    stands in the one Cutout it is butt-joined to (that Piece lies at z = 0, the band's bottom
    edge at its mid-thickness); a flat Piece joined to another of its edges lies on that edge
    once it is bent."""
    if design.pockets:
        raise SceneError("the scene places Pockets only between stacked layers, not on a wrap")
    for seam in design.seams:
        if seam.kind != "butt":
            raise SceneError(
                f"Seam '{seam.name}' is stacked; on an Item with a wrapped Piece the scene lays "
                "only butt Seams (set kind: butt)"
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
        stands[name] = _Stand(bend, ref, tuple(carried))
        for own, ref in carried:
            path = edge_path(band.loop_of(own.edge), own.edge)
            n = max(2, math.ceil(path_length(path) / STEP_MM))
            along = [point_along(path, path_length(path) * k / n) for k in range(n + 1)]
            heights = [point[2] for point, _ in bend.place(along)]
            if max(heights) - min(heights) > MEET_MM:
                raise SceneError(
                    f"edge '{own.edge}' of wrapped Piece '{name}' is not level once bent, so "
                    f"Piece '{ref.piece}' can't lie flat on it"
                )
            z[ref.piece] = sum(heights) / len(heights) - thickness[ref.piece] / 2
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
        (x, y, _), _ = bend.at(u, reach[label])
        for _, ref in stand.carried:
            ticks.setdefault(ref.piece, []).append(Tick(label, (x, -y), (nx, ny)))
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


def _baseball(run: StitchRun, faces: dict[str, FaceFinder]) -> SceneRun:
    """A butt Seam's thread: across the join from each hole on one side to its partner on the
    other, then on to the next hole."""
    [layout] = run.layouts
    on_a, on_b, partners = _partners(layout, faces)
    hops = [hole for p, i in zip(on_a, partners, strict=True) for hole in (p, on_b[i])]
    return SceneRun(
        name=run.name,
        seams=[layout.seam.name],
        stitch=run.stitch,
        front=[_p3(*f) for f, _ in hops],
        back=[_p3(*k) for _, k in hops],
    )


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


def _stacked_assembly(
    design: Design, layouts: list[SeamLayout], thickness: dict[str, float]
) -> tuple[dict[str, float], list[SceneRun], list[SceneContent]]:
    """Every Piece flat in its Layer Order: bottom-face heights, saddle-stitch runs, cards."""
    order = _layer_order(design)
    gaps = _pocket_gaps(design, order)
    card = ID1_CARD_THICKNESS.value
    gap_after: dict[int, float] = {}
    for pocket, (below, _) in zip(design.pockets, gaps, strict=True):
        gap_after[below] = gap_after.get(below, 0.0) + pocket.contents.count * card
    z: dict[str, float] = {}
    height = 0.0
    for i, name in enumerate(order):
        z[name] = height
        height += thickness[name] + gap_after.get(i, 0.0)
    top = {name: z[name] + thickness[name] for name in order}
    rank = {name: i for i, name in enumerate(order)}
    runs: list[SceneRun] = []
    for run in stitch_runs(layouts):
        front, back = _thread(run.layouts, rank, z, top)
        runs.append(
            SceneRun(
                name=run.name,
                seams=[lay.seam.name for lay in run.layouts],
                stitch=run.stitch,
                front=front,
                back=back,
            )
        )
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
            )
            for k in range(pocket.contents.count)
        ]
    return z, runs, contents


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
    outlines = {piece.name: _sampled(piece.outline) for piece in design.pieces}

    wraps = {p.name: seam for p in design.pieces if (seam := design.wrap_seam(p.name))}
    bends: dict[str, Bend] = {}
    if wraps:
        z, stands = _wrapped_assembly(design, wraps, thickness)
        bends = {name: stand.bend for name, stand in stands.items()}
        faces = _face_finders(design, z, bends, thickness)
        runs = [_baseball(run, faces) for run in stitch_runs(layouts)]
        contents: list[SceneContent] = []
    else:
        z, runs, contents = _stacked_assembly(design, layouts, thickness)

    def assembled(name: str) -> Flat | Wrapped:
        if name not in bends:
            return Flat(z=_r(z[name]))
        bend = bends[name]
        band = design.piece(name)
        ends = [edge_path(band.loop_of(ref.edge), ref.edge) for ref in wraps[name].edges]
        try:
            rulings = bend.rulings(outlines[name], ends)
        except WrapError as exc:
            raise SceneError(f"wrapped Piece '{name}' can't stand up: {exc}") from exc
        flat: list[tuple[Point, Point]] = []
        bent: list[tuple[Point3, Point3]] = []
        for u, length in rulings:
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
            cutouts=[[_p(q) for q in _sampled(cutout)] for cutout in piece.cutouts],
            holes=[_p(h) for h in holes.get(piece.name, [])],
            thickness=_r(thickness[piece.name]),
            colour=_colour(materials[piece.name]),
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
    )


def _orientation(design: Design, wraps: dict[str, Seam]) -> dict[str, Marks]:
    thickness = {name: m.weight_oz * OZ_TO_MM.value for name, m in _materials(design).items()}
    layouts = _stitchable_layouts(design)
    z, stands = _wrapped_assembly(design, wraps, thickness)
    ticks: dict[str, list[Tick]] = {}
    for name, stand in stands.items():
        outline = _sampled(design.piece(name).outline)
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
