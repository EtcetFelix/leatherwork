"""Design model: the YAML format an agent writes to describe one Item. Units are mm."""

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

Point = tuple[float, float]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Line(_Model):
    """Straight segment from the previous point to `to`."""

    type: Literal["line"]
    to: Point


Segment = Line


class Outline(_Model):
    """A Piece's cut path: a start point followed by segments, in mm."""

    start: Point
    segments: list[Segment] = Field(min_length=1)


class Material(_Model):
    """Leather spec. Weight is in oz (1 oz = 1/64 in); the engine derives thickness in mm."""

    tannage: Literal["vegetable", "chrome", "combination"]
    weight_oz: float = Field(gt=0)
    temper: Literal["soft", "semi-soft", "medium", "firm"]


class Piece(_Model):
    name: str = Field(min_length=1)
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
