"""Geometry: turns Design outlines into points in mm."""

import itertools
import math

from leatherwork.design import Outline, Point

CLOSE_TOLERANCE_MM = 1e-6


def outline_points(outline: Outline) -> list[Point]:
    return [outline.start, *(segment.to for segment in outline.segments)]


def is_closed(outline: Outline) -> bool:
    return math.dist(outline.start, outline.segments[-1].to) <= CLOSE_TOLERANCE_MM


def bounds(points: list[Point]) -> tuple[float, float, float, float]:
    """(min_x, min_y, max_x, max_y)."""
    xs = [x for x, _ in points]
    ys = [y for _, y in points]
    return min(xs), min(ys), max(xs), max(ys)


def area_mm2(outline: Outline) -> float:
    """Enclosed area of a closed outline (shoelace formula)."""
    points = outline_points(outline)
    twice = sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in itertools.pairwise(points))
    return abs(twice) / 2
