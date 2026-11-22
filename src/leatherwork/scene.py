"""Scene: a Design's assembly as data, for rendering it in 3D (ADR 0003).

Two frames, both in mm. 2D points (outlines, holes) are in the Design frame: x right, y down,
as the Design and Pattern draw them. 3D points are in the world frame, right-handed with z up:
Design point (x, y) at height h is world (x, -y, h). Every Piece shares the Design frame when
assembled, so a Seam's holes line up through the stack.
"""

import math
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from leatherwork.design import Design, Material, Piece, Point
from leatherwork.geometry import ArcTo, arc_angles, arc_center, outline_path
from leatherwork.pockets import card_rest
from leatherwork.renderers.svg import hide_layout
from leatherwork.rules import ID1_CARD_HEIGHT, ID1_CARD_THICKNESS, ID1_CARD_WIDTH, OZ_TO_MM
from leatherwork.stitching import (
    SeamLayout,
    StitchLine,
    holes_by_piece,
    seam_layouts,
    stitch_runs,
)
from leatherwork.tolerances import LENGTH_MM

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


class ScenePiece(_Model):
    name: str
    outline: list[Point] = Field(
        description="Closed cut outline as a polygon in the Design frame; arcs sampled, "
        "the start point not repeated."
    )
    holes: list[Point] = Field(description="Stitch hole centres in the Design frame.")
    thickness: float
    colour: Point3 = Field(description="Linear RGB, 0-1, from the tannage and weight.")
    hide_offset: Point = Field(
        description="Where the Pattern draws the Piece on the hide: Design point (x, y) is at "
        "(x + dx, y + dy) on the Pattern SVG page."
    )
    assembled: Flat = Field(description="The Piece's pose in the finished Item, by `form`.")


class SceneRun(_Model):
    """One continuous thread: Seams stitched end to end, holes in run order, a shared hole once."""

    name: str
    seams: list[str]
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


def _sampled_outline(piece: Piece) -> list[Point]:
    path = outline_path(piece.outline)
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
    return [_p(p) for p in points]


def _colour(material: Material) -> Point3:
    shade = math.sqrt(COLOUR_WEIGHT_OZ / material.weight_oz)
    r, g, b = (min(1.0, c * shade) for c in TANNAGE_COLOURS[material.tannage])
    return _p3(r, g, b)


def _materials(design: Design) -> dict[str, Material]:
    materials: dict[str, Material] = {}
    for piece in design.pieces:
        material = design.material_for(piece)
        if material is None:
            raise SceneError(f"Piece '{piece.name}' has no material; set its weight to stack it")
        materials[piece.name] = material
    return materials


def _layer_order(design: Design) -> list[str]:
    if design.layer_order is None:
        raise SceneError("the Design has no layer_order; list every Piece, back to front")
    for piece in design.pieces:
        if piece.cutouts:
            raise SceneError(
                f"Piece '{piece.name}' has cutouts; the scene stacks only whole Pieces"
            )
    for seam in design.seams:
        if seam.kind == "butt":
            raise SceneError(
                f"Seam '{seam.name}' is a butt Seam; the scene only stacks Pieces, so it can't "
                "lay edges side by side"
            )
    return design.layer_order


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


def build_scene(design: Design) -> Scene:
    materials = _materials(design)
    order = _layer_order(design)
    gaps = _pocket_gaps(design, order)
    card = ID1_CARD_THICKNESS.value
    gap_after: dict[int, float] = {}
    for pocket, (below, _) in zip(design.pockets, gaps, strict=True):
        gap_after[below] = gap_after.get(below, 0.0) + pocket.contents.count * card
    thickness = {name: m.weight_oz * OZ_TO_MM.value for name, m in materials.items()}
    z: dict[str, float] = {}
    height = 0.0
    for i, name in enumerate(order):
        z[name] = height
        height += thickness[name] + gap_after.get(i, 0.0)
    top = {name: z[name] + thickness[name] for name in order}
    rank = {name: i for i, name in enumerate(order)}

    layouts = seam_layouts(design)
    for layout in layouts:
        if not layout.stitchable:
            raise SceneError(
                f"Seam '{layout.seam.name}' is too short to stitch; `leatherwork check` says why"
            )
    holes = holes_by_piece(design)

    hide = hide_layout(design)
    pieces = [
        ScenePiece(
            name=piece.name,
            outline=_sampled_outline(piece),
            holes=[_p(h) for h in holes.get(piece.name, [])],
            thickness=_r(thickness[piece.name]),
            colour=_colour(materials[piece.name]),
            hide_offset=_p(hide.offsets[piece.name]),
            assembled=Flat(z=_r(z[piece.name])),
        )
        for piece in design.pieces
    ]
    runs: list[SceneRun] = []
    for run in stitch_runs(layouts):
        front, back = _thread(run.layouts, rank, z, top)
        runs.append(
            SceneRun(
                name=run.name,
                seams=[lay.seam.name for lay in run.layouts],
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
    return Scene(
        name=design.name,
        pitch=design.stitching.pitch if design.stitching else None,
        hide=Hide(width=_r(hide.width), height=_r(hide.height)),
        pieces=pieces,
        stitch_runs=runs,
        contents=contents,
    )


def scene_json_schema() -> dict[str, Any]:
    return Scene.model_json_schema()
