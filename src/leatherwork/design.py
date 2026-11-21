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
                if segment.radius < chord / 2 - FIT_TOLERANCE_MM:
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
            if following == 0 and math.dist(self.start, segment.to) > FIT_TOLERANCE_MM:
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
                if needed > length + FIT_TOLERANCE_MM:
                    raise ValueError(
                        f"segments.{i}: its corner radii need {needed:.3f} mm of straight edge "
                        f"but it is {length:.3f} mm long; use smaller corner_radius values"
                    )
        return self


FIT_TOLERANCE_MM = 1e-6


def corner_setback(previous: Point, corner: Point, following: Point, radius: float) -> float:
    """How far from `corner` along each line a fillet of `radius` starts."""
    a, b = math.dist(previous, corner), math.dist(corner, following)
    if a == 0 or b == 0:
        raise ValueError("corner_radius: a rounded corner needs two lines of non-zero length")
    ux, uy = (corner[0] - previous[0]) / a, (corner[1] - previous[1]) / a
    vx, vy = (following[0] - corner[0]) / b, (following[1] - corner[1]) / b
    turn = math.atan2(abs(ux * vy - uy * vx), ux * vx + uy * vy)
    if turn < 1e-9 or math.pi - turn < 1e-9:
        raise ValueError("corner_radius: the lines meet straight on or double back; no corner")
    return radius * math.tan(turn / 2)


class Material(_Model):
    """Leather spec. Weight is in oz (1 oz = 1/64 in); the engine derives thickness in mm."""

    tannage: Literal["vegetable", "chrome", "combination"]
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


class Design(_Model):
    """The agent-authored description of one Item."""

    name: str = Field(min_length=1)
    material: Material | None = None
    pieces: list[Piece] = Field(min_length=1)

    def material_for(self, piece: Piece) -> Material | None:
        return piece.material or self.material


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
