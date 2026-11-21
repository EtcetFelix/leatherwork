"""Pockets: how much room each pocket has inside its Stitch Lines, and how much it needs."""

import math
from dataclasses import dataclass

from leatherwork.design import Design, Pocket
from leatherwork.geometry import edge_path, signed_area_mm2
from leatherwork.rules import (
    ID1_CARD_HEIGHT,
    ID1_CARD_THICKNESS,
    ID1_CARD_WIDTH,
    POCKET_CLEARANCE_DEPTH,
    POCKET_CLEARANCE_WIDTH,
    POCKET_STACK_WIDTH,
    Rule,
)
from leatherwork.stitching import point_along, seam_layouts
from leatherwork.tolerances import LENGTH_MM

RULES: tuple[Rule, ...] = (
    ID1_CARD_WIDTH,
    ID1_CARD_HEIGHT,
    ID1_CARD_THICKNESS,
    POCKET_CLEARANCE_WIDTH,
    POCKET_CLEARANCE_DEPTH,
    POCKET_STACK_WIDTH,
)

_SAMPLES = 64


@dataclass(frozen=True)
class PocketFit:
    pocket: Pocket
    stack_mm: float
    width: float
    """Inside the Stitch Lines, along the opening edge."""
    depth: float
    """From the opening edge to the deepest Stitch Line."""
    needed_width: float
    needed_depth: float

    @property
    def fits(self) -> bool:
        return (
            self.width >= self.needed_width - LENGTH_MM
            and self.depth >= self.needed_depth - LENGTH_MM
        )


def pocket_fit(design: Design, pocket: Pocket) -> PocketFit:
    piece = design.piece(pocket.opening.piece)
    opening = edge_path(piece.outline, pocket.opening.edge)
    (ax, ay), (bx, by) = opening.start, opening.ops[-1].to
    chord = math.dist((ax, ay), (bx, by))
    ux, uy = (bx - ax) / chord, (by - ay) / chord
    # Interior lies to the right of travel on a clockwise (y-down) outline.
    inward = 1 if signed_area_mm2(piece.outline) > 0 else -1
    nx, ny = -uy * inward, ux * inward
    points = [
        point_along(line.path, line.length * k / _SAMPLES)
        for layout in seam_layouts(design)
        if layout.seam.name in pocket.seams
        for line in layout.lines
        if line.piece == piece.name and line.path is not None
        for k in range(_SAMPLES + 1)
    ]
    # shortcut: the room is the Stitch Lines' extent in the opening's frame, so it assumes
    # roughly square sides; a tapered or curved pocket needs the clear rectangle instead.
    along = [(x - ax) * ux + (y - ay) * uy for x, y in points]
    across = [(x - ax) * nx + (y - ay) * ny for x, y in points]
    stack = pocket.contents.count * ID1_CARD_THICKNESS.value
    return PocketFit(
        pocket,
        stack,
        max(along) - min(along) if along else 0.0,
        max(across, default=0.0),
        ID1_CARD_WIDTH.value + stack * POCKET_STACK_WIDTH.value + POCKET_CLEARANCE_WIDTH.value,
        ID1_CARD_HEIGHT.value - pocket.reveal + POCKET_CLEARANCE_DEPTH.value,
    )


def pocket_fits(design: Design) -> list[PocketFit]:
    return [pocket_fit(design, pocket) for pocket in design.pockets]
