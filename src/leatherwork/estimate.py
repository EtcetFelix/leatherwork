"""Difficulty and build time, derived from what the Design asks the maker to do."""

import math
from dataclasses import dataclass

from leatherwork.design import Design
from leatherwork.geometry import outline_path, path_length
from leatherwork.rules import (
    BEGINNER_MAX_LAYERS,
    CUT_TIME_PER_PIECE,
    EDGE_FINISH_TIME,
    GLUE_TIME_PER_SEAM,
    INTERMEDIATE_MAX_LAYERS,
    POCKET_TIME,
    PUNCH_TIME_PER_HOLE,
    STITCH_TIME_PER_HOLE,
    Rule,
)
from leatherwork.stitching import seam_layouts, stitch_runs

_ROUND_UP_TO_MIN = 5


@dataclass(frozen=True)
class Estimate:
    minutes: int
    level: str
    reason: str
    rules: tuple[Rule, ...]


def estimate(design: Design) -> Estimate:
    pieces = sum(piece.quantity for piece in design.pieces)
    edge_mm = sum(path_length(outline_path(p.outline)) * p.quantity for p in design.pieces)
    holes = sum(run.holes for run in stitch_runs(seam_layouts(design)))
    raw = (
        pieces * CUT_TIME_PER_PIECE.value
        + edge_mm * EDGE_FINISH_TIME.value
        + len(design.seams) * GLUE_TIME_PER_SEAM.value
        + holes * (PUNCH_TIME_PER_HOLE.value + STITCH_TIME_PER_HOLE.value)
        + len(design.pockets) * POCKET_TIME.value
    )
    minutes = math.ceil(raw / _ROUND_UP_TO_MIN) * _ROUND_UP_TO_MIN

    layers = max((len(seam.edges) for seam in design.seams), default=0)
    beginner, intermediate = int(BEGINNER_MAX_LAYERS.value), int(INTERMEDIATE_MAX_LAYERS.value)
    if layers == 0:
        level, reason = "Beginner", "no Seams to stitch"
    elif layers <= beginner:
        level, reason = "Beginner", f"one Seam stitches up to {beginner} layers"
    elif layers <= intermediate:
        level, reason = (
            "Intermediate",
            f"one Seam stitches {layers} layers; Beginner up to {beginner}",
        )
    else:
        level = "Advanced"
        reason = f"one Seam stitches {layers} layers; Intermediate up to {intermediate}"
    rules = (
        CUT_TIME_PER_PIECE,
        EDGE_FINISH_TIME,
        GLUE_TIME_PER_SEAM,
        PUNCH_TIME_PER_HOLE,
        STITCH_TIME_PER_HOLE,
        POCKET_TIME,
        BEGINNER_MAX_LAYERS,
        INTERMEDIATE_MAX_LAYERS,
    )
    return Estimate(minutes, level, reason, rules)
