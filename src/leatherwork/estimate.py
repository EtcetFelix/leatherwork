"""Difficulty and build time, derived from what the Design asks the maker to do."""

import math
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum

from leatherwork.construction import Form, Turn, construction_steps, sweatbands
from leatherwork.design import Design
from leatherwork.geometry import edge_path, outline_path, path_length
from leatherwork.rules import (
    BEGINNER_MAX_HOLES,
    BEGINNER_MAX_LAYERS,
    BEGINNER_MAX_MINUTES,
    CUT_TIME_PER_PIECE,
    EDGE_FINISH_TIME,
    GLUE_TIME_PER_SEAM,
    INTERMEDIATE_MAX_HOLES,
    INTERMEDIATE_MAX_LAYERS,
    INTERMEDIATE_MAX_MINUTES,
    POCKET_TIME,
    PUNCH_TIME_PER_HOLE,
    SHAPING_LEVEL,
    STITCH_TIME_PER_HOLE,
    TIME_RULES,
    Rule,
)
from leatherwork.stitching import holes_to_punch, seam_layouts, stitch_runs

_ROUND_UP_TO_MIN = 5


class Level(Enum):
    BEGINNER = "Beginner"
    INTERMEDIATE = "Intermediate"
    ADVANCED = "Advanced"


_LEVELS = list(Level)


@dataclass(frozen=True)
class Estimate:
    minutes: int
    tasks: tuple[str, ...]
    """What the minutes cover, in build order, as the Build Sheet says it."""
    level: Level
    reason: str
    rules: tuple[Rule, ...]


def _edge_to_finish_mm(design: Design) -> float:
    """Every Piece's outline and cutouts, except that the edges stacked in a Seam are finished
    together, once: only the longest of them counts."""
    total = sum(
        path_length(outline_path(loop)) * p.quantity for p in design.pieces for loop in p.loops
    )
    for seam in design.seams:
        lengths = [
            path_length(edge_path(design.piece(e.piece).loop_of(e.edge), e.edge))
            for e in seam.edges
        ]
        total -= sum(lengths) - max(lengths)
    return total


def _graded(
    value: float,
    limits: tuple[float, float],
    what: str,
    shown: Callable[[float], str] = "{:g}".format,
) -> tuple[Level, str]:
    """A criterion's level against its Beginner and Intermediate limits, and what it says."""
    beginner, intermediate = limits
    if value <= beginner:
        return Level.BEGINNER, f"{what}, Beginner up to {shown(beginner)}"
    if value <= intermediate:
        return Level.INTERMEDIATE, f"{what}, Beginner up to {shown(beginner)}"
    return Level.ADVANCED, f"{what}, Intermediate up to {shown(intermediate)}"


def _time(minutes: int) -> str:
    hours, rest = divmod(minutes, 60)
    return f"{hours} h {rest} min" if hours else f"{rest} min"


def _level(design: Design, holes: int, minutes: int) -> tuple[Level, str, bool]:
    """The highest level any part of the build asks for: the most layers one Seam stitches, the
    holes to stitch, the hours of work, and shaping (turning inside out, wet-forming). Every
    criterion is named, the deciding ones first; and whether shaping was one."""
    if not design.seams:
        return Level.BEGINNER, "no Seams to stitch", False
    layers = max(len(seam.edges) for seam in design.seams)
    criteria = [
        _graded(
            layers,
            (BEGINNER_MAX_LAYERS.value, INTERMEDIATE_MAX_LAYERS.value),
            f"one Seam stitches {layers} layers",
        ),
        _graded(
            holes,
            (BEGINNER_MAX_HOLES.value, INTERMEDIATE_MAX_HOLES.value),
            f"{holes} holes to stitch",
        ),
        _graded(
            minutes,
            (BEGINNER_MAX_MINUTES.value, INTERMEDIATE_MAX_MINUTES.value),
            f"about {_time(minutes)} of work",
            lambda limit: f"{limit / 60:g} h",
        ),
    ]
    acts = {type(step.shows) for step in construction_steps(design)}
    shaped = [
        name for act, name in ((Turn, "turned inside out"), (Form, "wet-formed")) if act in acts
    ]
    if shaped:
        least = _LEVELS[int(SHAPING_LEVEL.value) - 1]
        criteria.append((least, f"{' and '.join(shaped)}, {least.value} at least"))
    level = max((found for found, _ in criteria), key=_LEVELS.index)
    ordered = sorted(criteria, key=lambda c: -_LEVELS.index(c[0]))
    return level, "; ".join(text for _, text in ordered), bool(shaped)


def estimate(design: Design) -> Estimate:
    layouts = seam_layouts(design)
    sweatband_holes = sum(len(band.row.holes) for band in sweatbands(design))
    counts = {
        CUT_TIME_PER_PIECE: sum(piece.quantity for piece in design.pieces),
        EDGE_FINISH_TIME: _edge_to_finish_mm(design),
        GLUE_TIME_PER_SEAM: len(design.seams),
        PUNCH_TIME_PER_HOLE: holes_to_punch(layouts) + sweatband_holes,
        STITCH_TIME_PER_HOLE: sum(run.holes for run in stitch_runs(layouts)) + sweatband_holes,
        POCKET_TIME: len(design.pockets),
    }
    raw = sum(rule.value * counts[rule] for rule in TIME_RULES)
    minutes = math.ceil(raw / _ROUND_UP_TO_MIN) * _ROUND_UP_TO_MIN
    level, reason, shaped = _level(design, int(counts[STITCH_TIME_PER_HOLE]), minutes)
    tasks = (
        "the Pieces cut",
        "the edges finished",
        *(("the Seams glued", "the holes punched and stitched") if design.seams else ()),
        *(("the Pockets fitted",) if design.pockets else ()),
        *(("the sweatband sewn in",) if sweatband_holes else ()),
    )
    used = tuple(rule for rule in TIME_RULES if counts[rule])
    grading = (
        BEGINNER_MAX_LAYERS,
        INTERMEDIATE_MAX_LAYERS,
        BEGINNER_MAX_HOLES,
        INTERMEDIATE_MAX_HOLES,
        BEGINNER_MAX_MINUTES,
        INTERMEDIATE_MAX_MINUTES,
        *((SHAPING_LEVEL,) if shaped else ()),
    )
    return Estimate(minutes, tasks, level, reason, (*used, *(grading if design.seams else ())))
