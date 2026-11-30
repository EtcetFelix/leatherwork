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
from leatherwork.tolerances import ANGLE_RAD, LENGTH_MM, SMOOTH_RAD

Point = tuple[float, float]

EDGE_DESCRIPTION = (
    "Name of the edge this segment belongs to, so Seams can refer to it. Consecutive segments "
    "that meet smoothly may share a name to form one edge (an oval of arcs); a name on every "
    "segment of an outline or cutout is a closed edge. Names are unique within the Piece."
)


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
    clockwise: bool = Field(
        description=(
            "Turning direction as drawn on the Pattern, where y grows DOWNWARDS (as in SVG). "
            "This is the opposite of maths axes: an arc whose angle about its centre increases "
            "(math counter-clockwise, e.g. from [1, 0] to [0, 1] about [0, 0]) is "
            "`clockwise: true`, and a math clockwise arc is `clockwise: false`."
        )
    )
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

    def tangent(self, index: int, at_end: bool) -> Point:
        """Unit direction of travel along segment `index` at its start or end."""
        segment = self.segments[index]
        (ax, ay), (bx, by) = self.segment_start(index), segment.to
        chord = math.hypot(bx - ax, by - ay)
        ux, uy = (bx - ax) / chord, (by - ay) / chord
        if isinstance(segment, Line):
            return ux, uy
        # A minor arc leaves its start turned half its sweep off the chord, towards its bulge
        # (left of travel when clockwise, y down), and arrives turned as far the other way.
        half = math.asin(min(1.0, chord / (2 * segment.radius)))
        turn = half if at_end == segment.clockwise else -half
        return ux * math.cos(turn) - uy * math.sin(turn), ux * math.sin(turn) + uy * math.cos(turn)

    def edge_span(self, name: str) -> tuple[int, int] | None:
        """(first, last) index of the consecutive segments named `name`, if any."""
        named = [i for i, s in enumerate(self.segments) if s.edge == name]
        return (named[0], named[-1]) if named else None

    def edge_closed(self, name: str) -> bool:
        """The edge runs all the way round, so it has no ends."""
        return all(s.edge == name for s in self.segments)

    def _check_joins_smoothly(self, i: int) -> None:
        """Segment `i` continues the edge of segment `i - 1`, so they must meet tangent."""
        previous, name = self.segments[i - 1], self.segments[i].edge
        if isinstance(previous, Line) and previous.corner_radius is not None:
            raise ValueError(
                f"segments.{i - 1}.corner_radius: the corner is inside edge '{name}'; "
                "an edge's segments meet smoothly"
            )
        ux, uy = self.tangent(i - 1, at_end=True)
        vx, vy = self.tangent(i, at_end=False)
        if abs(ux * vy - uy * vx) > SMOOTH_RAD or ux * vx + uy * vy < 0:
            raise ValueError(
                f"segments.{i}.edge: '{name}' turns a corner where segments.{i - 1} meets this "
                "segment; an edge's segments meet smoothly (tangent), so name the segments "
                "either side of a corner as separate edges"
            )

    @model_validator(mode="after")
    def _check_curves_fit(self) -> Self:
        setbacks = [0.0] * len(self.segments)
        named: dict[str, int] = {}
        for i, segment in enumerate(self.segments):
            where = f"segments.{i}"
            if segment.edge is not None:
                if named.get(segment.edge) == i - 1:
                    self._check_joins_smoothly(i)
                elif segment.edge in named:
                    raise ValueError(
                        f"{where}.edge: '{segment.edge}' is already the name of "
                        f"segments.{named[segment.edge]}; an edge's segments are consecutive, "
                        "so give this one its own name"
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
    cutouts: list[Outline] = Field(
        default_factory=list[Outline],
        description="Closed holes cut out of the Piece (a brim's head opening), each with its "
        "own named edges.",
    )
    material: Material | None = Field(
        default=None, description="Overrides the Item's material for this Piece."
    )

    @property
    def loops(self) -> list[Outline]:
        """The outline, then each cutout."""
        return [self.outline, *self.cutouts]

    def loop_of(self, edge: str) -> Outline:
        """The outline or cutout the named edge lies on."""
        return next(loop for loop in self.loops if loop.edge_span(edge))

    def edge_names(self) -> list[str]:
        return sorted({s.edge for loop in self.loops for s in loop.segments if s.edge})

    @model_validator(mode="after")
    def _check_edge_names_unique(self) -> Self:
        for i, cutout in enumerate(self.cutouts):
            for name in sorted({s.edge for s in cutout.segments if s.edge}):
                if any(loop.edge_span(name) for loop in self.loops[: i + 1]):
                    raise ValueError(
                        f"cutouts.{i}: edge '{name}' is already named on the Piece; "
                        "edge names are unique per Piece"
                    )
        return self


SeamKind = Literal["stacked", "butt", "lap", "fold-over", "sandwich"]


class EdgeRef(_Model):
    """One side of a Seam: the named edge of a Piece."""

    piece: str
    edge: str


class Seam(_Model):
    """Piece edges joined by stitching. The engine derives the Stitch Line and holes."""

    name: str = Field(min_length=1)
    edges: list[EdgeRef] = Field(min_length=2)
    kind: SeamKind = Field(
        default="stacked",
        description="stacked: the edges lie on top of each other and are punched and stitched "
        "through together. butt: the edges meet edge to edge (glued over a backing strip) and "
        "each side is punched on its own, its holes set in from its own edge; the stitches "
        "cross the join. lap: the first edge laps over the second, their Stitch Lines on each "
        "other, punched through together. fold-over: the first edge's Allowance is turned at "
        "its Stitch Line onto the second Piece (sewn inside out); each side punched on its own. "
        "sandwich: the first edge is a flange turned out between the layers the other edges "
        "name (two Pieces cut alike, a brim and its under layer); each side punched on its own.",
    )
    offset: float | None = Field(
        default=None,
        gt=0,
        description="Stitch Line distance from the edge in mm; leave unset to derive it from "
        "the material thickness.",
    )

    @model_validator(mode="after")
    def _check_sides(self) -> Self:
        if self.kind in ("lap", "fold-over") and len(self.edges) != 2:
            raise ValueError(
                f"edges: a {self.kind} Seam joins exactly two edges, the one lapped or turned first"
            )
        if self.kind == "sandwich" and len(self.edges) < 3:
            raise ValueError(
                "edges: a sandwich Seam names its flange, then at least two layers it lies between"
            )
        return self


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
    gaps: list[str] = Field(
        default_factory=list[str],
        description="Gaps: names of unstitched edges of the opening's Piece, between the "
        "Pocket's Seams, left open on purpose besides the opening (a thumb window). Any other "
        "stretch the Seams leave unstitched fails the pocket-closed Check.",
    )
    reveal: float = Field(
        default=0,
        ge=0,
        description="How far the contents may stand out of the opening in mm, for a slot "
        "that leaves cards proud to grip; 0 encloses them.",
    )


class Head(_Model):
    """The head an Item with a head opening is sized for. Checks hold the opening to it, and
    the Build Sheet prints it."""

    circumference: float = Field(
        gt=100,
        description="Round the head where the Item sits, in mm (a 57 cm head is 570).",
    )
    length: float | None = Field(
        default=None,
        gt=0,
        description="Front to back in mm, when the Brief gives the head's length and width. "
        "Unset, the head is a regular oval, 35 mm longer than wide.",
    )
    width: float | None = Field(default=None, gt=0, description="Side to side in mm.")

    @model_validator(mode="after")
    def _check_shape(self) -> Self:
        if (self.length is None) != (self.width is None):
            raise ValueError("state both length and width, or neither (a regular oval)")
        if self.length is not None and self.width is not None and self.length <= self.width:
            raise ValueError(
                f"length: {self.length:g} mm is not more than the width {self.width:g} mm; "
                "a head is longer front to back than side to side"
            )
        return self


class Design(_Model):
    """The agent-authored description of one Item."""

    name: str = Field(min_length=1)
    head: Head | None = Field(
        default=None,
        description="The head the Item fits; required when a wrapped Piece stands in a Cutout "
        "(a hat's head opening).",
    )
    material: Material | None = None
    sweatband: Material | None = Field(
        default=None,
        description="The leather of the sweatband sewn inside a hat; its weight sets how far "
        "in the head sits. Unset: vegetable, 3 oz (a Provisional Value).",
    )
    pieces: list[Piece] = Field(min_length=1)
    stitching: Stitching | None = None
    pockets: list[Pocket] = Field(default_factory=list[Pocket])
    finish: list[Literal["oil", "topcoat"]] = Field(
        default_factory=list[Literal["oil", "topcoat"]],
        description="What goes on the leather once the Item is assembled, in this order: "
        "'oil' (neatsfoot oil), 'topcoat' (Resolene, flexible and water resistant: for an "
        "Item worn in rain). Empty: the leather is left natural, and the Build Sheet says so.",
    )
    handed: Literal["right", "left"] | None = Field(
        default=None,
        description="The hand the Pattern as drawn suits, when the Item has a handed feature. "
        "The Build Sheet tells a maker of the other hand to trace every Piece with its Pattern "
        "face down, which mirrors the Item. Unset: the Item works in either hand.",
    )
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

    def wrap_seam(self, piece: str) -> Seam | None:
        """The Seam joining two of the Piece's own edges, closing it round into a band: the
        Piece is a Wrapped Piece and those edges are its ends."""
        return next(
            (
                s
                for s in self.seams
                if len(s.edges) == 2 and all(ref.piece == piece for ref in s.edges)
            ),
            None,
        )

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
                edges = pieces[ref.piece].edge_names()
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
            if opening.edge not in pieces[opening.piece].edge_names():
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
            for j, gap in enumerate(pocket.gaps):
                if gap not in pieces[opening.piece].edge_names():
                    raise ValueError(
                        f"{where}.gaps.{j}: Piece '{opening.piece}' has no edge named '{gap}'"
                    )
                for seam in self.seams:
                    if EdgeRef(piece=opening.piece, edge=gap) in seam.edges:
                        raise ValueError(
                            f"{where}.gaps.{j}: Seam '{seam.name}' stitches "
                            f"{opening.piece}:{gap}; a Gap is an unstitched edge"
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
