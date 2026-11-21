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


class Piece(_Model):
    name: str = Field(min_length=1)
    outline: Outline


class Design(_Model):
    """The agent-authored description of one Item."""

    name: str = Field(min_length=1)
    pieces: list[Piece] = Field(min_length=1)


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
