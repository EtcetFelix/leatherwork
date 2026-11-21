"""Design model: the YAML format an agent writes to describe one Item. Units are mm."""

import math
from pathlib import Path
from typing import Annotated, Any, Literal, Self

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Discriminator,
    Field,
    Tag,
    ValidationError,
    model_validator,
)

from leatherwork.rules import ID1_CARD_HEIGHT
from leatherwork.tolerances import ANGLE_RAD, LENGTH_MM

Point = tuple[float, float]

EDGE_DESCRIPTION = "Name of this edge, unique within the Piece, so Seams can refer to it."


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Line(_Model):
    """Straight segment from the previous point to `to`.

    `corner_radius` rounds the corner at `to`, where this line meets the next segment
    (on the last segment, the corner at the outline's start). Both sides must be lines.
    """

    type: Literal["line"]
    to: Point
    corner_radius: float | None = Field(default=None, gt=0)
    edge: str | None = Field(default=None, min_length=1, description=EDGE_DESCRIPTION)


class Arc(_Model):
    """Circular arc of at most 180 degrees from the previous point to `to`.

    `clockwise` is as drawn on the Pattern, where y grows downwards (as in SVG).
    """

    type: Literal["arc"]
    to: Point
    radius: float = Field(gt=0)
    clockwise: bool
    edge: str | None = Field(default=None, min_length=1, description=EDGE_DESCRIPTION)


def _segment_type(value: Any) -> str | None:
    match value:
        case {"type": "line" | "arc" as kind}:
            return kind
        case Line() | Arc():
            return value.type
        case _:
            return None


Segment = Annotated[
    Annotated[Line, Tag("line")] | Annotated[Arc, Tag("arc")],
    Discriminator(
        _segment_type,
        custom_error_type="segment_type",
        custom_error_message=(
            "segment type must be 'line' or 'arc'; free Bézier curves are not supported, "
            "shape curves with arcs and corner_radius"
        ),
    ),
]


class Outline(_Model):
    """A Piece's cut path: a start point followed by segments, in mm."""

    start: Point
    segments: list[Segment] = Field(min_length=1)

    def segment_start(self, index: int) -> Point:
        return self.start if index == 0 else self.segments[index - 1].to

    def rounded_corner(self, index: int) -> tuple[Point, Point, Point, float] | None:
        """(previous point, corner, next point, radius) when segment `index` rounds its end."""
        segment = self.segments[index]
        if not isinstance(segment, Line) or segment.corner_radius is None:
            return None
        following = self.segments[(index + 1) % len(self.segments)]
        return self.segment_start(index), segment.to, following.to, segment.corner_radius

    @model_validator(mode="after")
    def _check_curves_fit(self) -> Self:
        setbacks = [0.0] * len(self.segments)
        named: dict[str, int] = {}
        for i, segment in enumerate(self.segments):
            where = f"segments.{i}"
            if segment.edge is not None:
                if segment.edge in named:
                    raise ValueError(
                        f"{where}.edge: '{segment.edge}' is already the name of "
                        f"segments.{named[segment.edge]}; edge names must be unique per Piece"
                    )
                named[segment.edge] = i
            if isinstance(segment, Arc):
                chord = math.dist(self.segment_start(i), segment.to)
                if segment.radius < chord / 2 - LENGTH_MM:
                    raise ValueError(
                        f"{where}.radius: {segment.radius} mm is too small to span "
                        f"{chord:.3f} mm; use at least {chord / 2:.3f} mm"
                    )
            corner = self.rounded_corner(i)
            if corner is None:
                continue
            following = (i + 1) % len(self.segments)
            if not isinstance(self.segments[following], Line):
                raise ValueError(f"{where}.corner_radius: only a corner between two lines rounds")
            if following == 0 and math.dist(self.start, segment.to) > LENGTH_MM:
                raise ValueError(
                    f"{where}.corner_radius: the last segment's corner is the outline's start, "
                    "so the segment must end at the start"
                )
            try:
                setbacks[i] = corner_setback(*corner)
            except ValueError as exc:
                raise ValueError(f"{where}.{exc}") from exc
        for i, segment in enumerate(self.segments):
            if isinstance(segment, Line):
                needed = setbacks[i - 1] + setbacks[i]
                length = math.dist(self.segment_start(i), segment.to)
                if needed > length + LENGTH_MM:
                    raise ValueError(
                        f"segments.{i}: its corner radii need {needed:.3f} mm of straight edge "
                        f"but it is {length:.3f} mm long; use smaller corner_radius values"
                    )
        return self


def corner_setback(previous: Point, corner: Point, following: Point, radius: float) -> float:
    """How far from `corner` along each line a fillet of `radius` starts."""
    a, b = math.dist(previous, corner), math.dist(corner, following)
    if a == 0 or b == 0:
        raise ValueError("corner_radius: a rounded corner needs two lines of non-zero length")
    ux, uy = (corner[0] - previous[0]) / a, (corner[1] - previous[1]) / a
    vx, vy = (following[0] - corner[0]) / b, (following[1] - corner[1]) / b
    turn = math.atan2(abs(ux * vy - uy * vx), ux * vx + uy * vy)
    if turn < ANGLE_RAD or math.pi - turn < ANGLE_RAD:
        raise ValueError("corner_radius: the lines meet straight on or double back; no corner")
    return radius * math.tan(turn / 2)


Tannage = Literal["vegetable", "chrome", "combination"]


class Material(_Model):
    """Leather spec. Weight is in oz (1 oz = 1/64 in); the engine derives thickness in mm."""

    tannage: Tannage
    weight_oz: float = Field(gt=0)
    temper: Literal["soft", "semi-soft", "medium", "firm"]


class Piece(_Model):
    name: str = Field(min_length=1)
    quantity: int = Field(default=1, ge=1, description="How many of this Piece to cut.")
    grain: Literal["vertical", "horizontal"] = Field(
        default="vertical",
        description="Direction the Piece's grain arrow points on the Pattern (y grows downwards).",
    )
    outline: Outline
    material: Material | None = Field(
        default=None, description="Overrides the Item's material for this Piece."
    )


class EdgeRef(_Model):
    """One side of a Seam: the named edge of a Piece."""

    piece: str
    edge: str


class Seam(_Model):
    """Piece edges joined by stitching. The engine derives the Stitch Line and holes."""

    name: str = Field(min_length=1)
    edges: list[EdgeRef] = Field(min_length=2)
    offset: float | None = Field(
        default=None,
        gt=0,
        description="Stitch Line distance from the edge in mm; leave unset to derive it from "
        "the material thickness.",
    )


class Stitching(_Model):
    """How the Item is sewn: its Seams, all punched with one stitching iron."""

    pitch: float = Field(
        gt=0, description="Distance between stitch holes in mm (the iron's pitch), for every Seam."
    )
    seams: list[Seam] = Field(min_length=1)


class Contents(_Model):
    """What a Pocket must hold: `count` of one standard thing."""

    type: Literal["id-1-card"] = Field(
        description="id-1-card: a bank card, 85.60 x 53.98 x 0.76 mm (ISO/IEC 7810 ID-1), "
        "entering the Pocket long edge first."
    )
    count: int = Field(ge=1)

    @property
    def short_side(self) -> float:
        return ID1_CARD_HEIGHT.value

    def describe(self) -> str:
        return f"{self.count} ID-1 card{'s' if self.count > 1 else ''}"


class Pocket(_Model):
    """Space between Pieces, closed by Seams and entered through one open edge.

    Fit is measured on the opening's Piece, inside the Stitch Lines of the bounding Seams:
    width along the opening edge, depth away from it.
    """

    name: str = Field(min_length=1)
    opening: EdgeRef = Field(description="The unstitched edge the contents go in through.")
    seams: list[str] = Field(
        min_length=1, description="Names of the Seams that close the Pocket's other sides."
    )
    contents: Contents
    reveal: float = Field(
        default=0,
        ge=0,
        description="How far the contents may stand out of the opening in mm, for a slot "
        "that leaves cards proud to grip; 0 encloses them.",
    )


class Design(_Model):
    """The agent-authored description of one Item."""

    name: str = Field(min_length=1)
    material: Material | None = None
    pieces: list[Piece] = Field(min_length=1)
    stitching: Stitching | None = None
    pockets: list[Pocket] = Field(default_factory=list[Pocket])
    layer_order: list[str] | None = Field(
        default=None,
        description="The Layer Order: every Piece's name once, from the back layer to the "
        "front one. The assembly diagram draws how the layers stack from it; unset, the "
        "diagram says the order is not specified.",
    )

    def material_for(self, piece: Piece) -> Material | None:
        return piece.material or self.material

    def piece(self, name: str) -> Piece:
        return next(p for p in self.pieces if p.name == name)

    @property
    def seams(self) -> list[Seam]:
        return self.stitching.seams if self.stitching else []

    @model_validator(mode="after")
    def _check_seams_resolve(self) -> Self:
        pieces: dict[str, Piece] = {}
        for i, piece in enumerate(self.pieces):
            if piece.name in pieces:
                raise ValueError(
                    f"pieces.{i}.name: '{piece.name}' is already used; names are unique"
                )
            pieces[piece.name] = piece
        if self.layer_order is not None:
            listed: set[str] = set()
            for i, name in enumerate(self.layer_order):
                if name not in pieces:
                    raise ValueError(f"layer_order.{i}: no Piece named '{name}'")
                if name in listed:
                    raise ValueError(f"layer_order.{i}: lists Piece '{name}' twice")
                listed.add(name)
            missing = [name for name in pieces if name not in listed]
            if missing:
                raise ValueError(
                    f"layer_order: leaves out Piece {', '.join(repr(n) for n in missing)}; "
                    "list every Piece, back to front"
                )
        seam_names: set[str] = set()
        for i, seam in enumerate(self.seams):
            if seam.name in seam_names:
                raise ValueError(
                    f"stitching.seams.{i}.name: '{seam.name}' is already used; names are unique"
                )
            seam_names.add(seam.name)
            for j, ref in enumerate(seam.edges):
                where = f"stitching.seams.{i}.edges.{j}"
                if ref.piece not in pieces:
                    raise ValueError(f"{where}.piece: no Piece named '{ref.piece}'")
                edges = sorted(s.edge for s in pieces[ref.piece].outline.segments if s.edge)
                if ref.edge not in edges:
                    raise ValueError(
                        f"{where}.edge: Piece '{ref.piece}' has no edge named '{ref.edge}'; "
                        f"its edges are {', '.join(edges) or '(none named)'}"
                    )
        pocket_names: set[str] = set()
        for i, pocket in enumerate(self.pockets):
            where = f"pockets.{i}"
            if pocket.name in pocket_names:
                raise ValueError(f"{where}.name: '{pocket.name}' is already used; names are unique")
            pocket_names.add(pocket.name)
            opening = pocket.opening
            if opening.piece not in pieces:
                raise ValueError(f"{where}.opening.piece: no Piece named '{opening.piece}'")
            if not any(s.edge == opening.edge for s in pieces[opening.piece].outline.segments):
                raise ValueError(
                    f"{where}.opening.edge: Piece '{opening.piece}' has no edge named "
                    f"'{opening.edge}'"
                )
            for seam in self.seams:
                if opening in seam.edges:
                    raise ValueError(
                        f"{where}.opening.edge: Seam '{seam.name}' stitches "
                        f"{opening.piece}:{opening.edge}; a Pocket opens on an unstitched edge"
                    )
            if pocket.reveal >= pocket.contents.short_side:
                raise ValueError(
                    f"{where}.reveal: {pocket.reveal:g} mm leaves nothing of the cards "
                    f"in the Pocket; keep it under {pocket.contents.short_side:g} mm, "
                    "the cards' short side"
                )
            for j, name in enumerate(pocket.seams):
                seam = next((s for s in self.seams if s.name == name), None)
                if seam is None:
                    raise ValueError(f"{where}.seams.{j}: no Seam named '{name}'")
                if all(ref.piece != opening.piece for ref in seam.edges):
                    raise ValueError(
                        f"{where}.seams.{j}: Seam '{name}' does not stitch Piece "
                        f"'{opening.piece}', the Piece the Pocket opens on"
                    )
        return self


class DesignError(Exception):
    """A Design file that cannot be loaded; each error names the field and the reason."""

    def __init__(self, errors: list[str]) -> None:
        super().__init__("\n".join(errors))
        self.errors = errors


def load_design(path: Path) -> Design:
    try:
        data: Any = yaml.safe_load(path.read_text())
    except (OSError, yaml.YAMLError) as exc:
        raise DesignError([f"{path}: {exc}"]) from exc
    try:
        return Design.model_validate(data)
    except ValidationError as exc:
        raise DesignError(
            [
                f"{'.'.join(str(p) for p in err['loc']) or '<root>'}: {err['msg']}"
                for err in exc.errors()
            ]
        ) from exc


def design_json_schema() -> dict[str, Any]:
    return Design.model_json_schema()
