"""Difficulty and build time, derived from what the Design asks the maker to do."""

import math
from dataclasses import dataclass
from enum import Enum

from leatherwork.construction import sweatbands
from leatherwork.design import Design
from leatherwork.geometry import edge_path, outline_path, path_length
from leatherwork.rules import (
    BEGINNER_MAX_LAYERS,
    CUT_TIME_PER_PIECE,
    EDGE_FINISH_TIME,
    GLUE_TIME_PER_SEAM,
    INTERMEDIATE_MAX_LAYERS,
    POCKET_TIME,
    PUNCH_TIME_PER_HOLE,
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


def _level(design: Design) -> tuple[Level, str]:
    layers = max((len(seam.edges) for seam in design.seams), default=0)
    beginner, intermediate = int(BEGINNER_MAX_LAYERS.value), int(INTERMEDIATE_MAX_LAYERS.value)
    if layers == 0:
        return Level.BEGINNER, "no Seams to stitch"
    if layers <= beginner:
        return Level.BEGINNER, f"one Seam stitches up to {beginner} layers"
    if layers <= intermediate:
        return Level.INTERMEDIATE, f"one Seam stitches {layers} layers; Beginner up to {beginner}"
    return Level.ADVANCED, f"one Seam stitches {layers} layers; Intermediate up to {intermediate}"


def estimate(design: Design) -> Estimate:
    layouts = seam_layouts(design)
    # A sweatband's holes are pricked through as it is sewn in, so they are stitched only.
    sweatband_holes = sum(len(band.row.holes) for band in sweatbands(design))
    counts = {
        CUT_TIME_PER_PIECE: sum(piece.quantity for piece in design.pieces),
        EDGE_FINISH_TIME: _edge_to_finish_mm(design),
        GLUE_TIME_PER_SEAM: len(design.seams),
        PUNCH_TIME_PER_HOLE: holes_to_punch(layouts),
        STITCH_TIME_PER_HOLE: sum(run.holes for run in stitch_runs(layouts)) + sweatband_holes,
        POCKET_TIME: len(design.pockets),
    }
    raw = sum(rule.value * counts[rule] for rule in TIME_RULES)
    minutes = math.ceil(raw / _ROUND_UP_TO_MIN) * _ROUND_UP_TO_MIN
    level, reason = _level(design)
    tasks = (
        "the Pieces cut",
        "the edges finished",
        *(("the Seams glued", "the holes punched and stitched") if design.seams else ()),
        *(("the Pockets fitted",) if design.pockets else ()),
        *(("the sweatband sewn in",) if sweatband_holes else ()),
    )
    used = tuple(rule for rule in TIME_RULES if counts[rule])
    return Estimate(
        minutes, tasks, level, reason, (*used, BEGINNER_MAX_LAYERS, INTERMEDIATE_MAX_LAYERS)
    )
