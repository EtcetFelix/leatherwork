"""Checks: rules a Pattern is tested against. Blocking Checks stop rendering; warnings only report.

To add a Check, write a function `Design -> list[CheckResult]` and append it to CHECKS.
"""

from collections.abc import Callable
from dataclasses import dataclass

from leatherwork.design import Design
from leatherwork.geometry import distance_to_path, is_closed, outline_path, path_bounds
from leatherwork.pockets import pocket_fits
from leatherwork.renderers.pdf import PAPERS, TEST_SQUARE_MM, Sheet, read_sheets, render_pdf
from leatherwork.renderers.svg import render_svg
from leatherwork.rules import HOLE_SPACING_TOLERANCE, STITCH_OFFSET_MAX, STITCH_OFFSET_MIN
from leatherwork.stitching import seam_layouts
from leatherwork.tolerances import LENGTH_MM


@dataclass(frozen=True)
class CheckResult:
    check: str
    blocking: bool
    passed: bool
    message: str


def closed_outline(design: Design) -> list[CheckResult]:
    results: list[CheckResult] = []
    for piece in design.pieces:
        outline = piece.outline
        if is_closed(outline):
            message = f"Piece '{piece.name}' outline is closed"
        else:
            message = (
                f"Piece '{piece.name}' outline ends at {outline.segments[-1].to}, "
                f"not at its start {outline.start}; add a final segment back to the start"
            )
        results.append(CheckResult("closed-outline", True, is_closed(outline), message))
    return results


def seam_hole_count(design: Design) -> list[CheckResult]:
    """Check 2: every side of a Seam carries the same number of holes at about the Pitch."""
    results: list[CheckResult] = []
    for layout in seam_layouts(design):
        seam = f"Seam '{layout.seam.name}'"
        sides = [f"{line.piece}:{line.edge}" for line in layout.lines]
        if not layout.stitchable:
            short = [s for s, line in zip(sides, layout.lines, strict=True) if line.path is None]
            message = (
                f"{seam}: {', '.join(short)} too short for a Stitch Line "
                f"{layout.offset:.2f} mm in from the edge and both ends"
            )
            results.append(CheckResult("seam-hole-count", True, False, message))
            continue
        spacings = [line.spacing or 0.0 for line in layout.lines]
        lengths = [line.length for line in layout.lines]
        count = len(layout.lines[0].holes)
        spread = f"{min(spacings):.2f} to {max(spacings):.2f} mm"
        if layout.spacing_ok:
            message = (
                f"{seam}: {count} holes on each of {', '.join(sides)}, spaced {spread} "
                f"for a {layout.pitch:g} mm Pitch"
            )
        else:
            message = (
                f"{seam}: Stitch Lines of {min(lengths):.1f} to {max(lengths):.1f} mm would "
                f"space their {count} holes {spread} apart, "
                f"{layout.spacing_difference_pct:.0f}% wider on one side than another "
                f"(more than {HOLE_SPACING_TOLERANCE.value:g}%); "
                "make the edges about the same length"
            )
        results.append(CheckResult("seam-hole-count", True, layout.spacing_ok, message))
    return results


def stitch_line_offset(design: Design) -> list[CheckResult]:
    """Check 3: each hole is 3.2-4.8 mm from its Piece's edge, or as far as the stack is thick."""
    results: list[CheckResult] = []
    for layout in seam_layouts(design):
        distances = [
            distance_to_path(outline_path(design.piece(line.piece).outline), hole)
            for line in layout.lines
            for hole in line.holes
        ]
        if not distances:
            continue
        low = STITCH_OFFSET_MIN.value
        high = max(STITCH_OFFSET_MAX.value, layout.stack_mm or 0.0)
        passed = all(low - LENGTH_MM <= d <= high + LENGTH_MM for d in distances)
        stack = "an unknown" if layout.stack_mm is None else f"a {layout.stack_mm:.2f} mm"
        message = (
            f"Seam '{layout.seam.name}': {'every hole is' if passed else 'holes are'} "
            f"{min(distances):.2f} to {max(distances):.2f} mm from its Piece's edge "
            f"(allowed {low:g} to {high:.1f} mm for {stack} stack)"
        )
        results.append(CheckResult("stitch-line-offset", True, passed, message))
    return results


def one_pitch(design: Design) -> list[CheckResult]:
    """Check 4: the whole Item is punched with one stitching iron."""
    if not design.seams:
        return []
    users: dict[float, list[str]] = {}
    if design.pitch is not None:
        users[design.pitch] = ["Item"]
    for seam in design.seams:
        if seam.pitch is not None:
            users.setdefault(seam.pitch, []).append(seam.name)
    if len(users) == 1:
        [pitch] = users
        return [CheckResult("one-pitch", True, True, f"every Seam uses the {pitch:g} mm Pitch")]
    used = " and ".join(f"{p:g} mm ({', '.join(names)})" for p, names in sorted(users.items()))
    message = f"Seams use {used}; punch the whole Item with one iron"
    return [CheckResult("one-pitch", True, False, message)]


def pocket_fit(design: Design) -> list[CheckResult]:
    """Check 5: each pocket fits its contents plus Clearance, measured inside its Stitch Lines."""
    results: list[CheckResult] = []
    for fit in pocket_fits(design):
        contents = fit.pocket.contents
        message = (
            f"Pocket '{fit.pocket.name}' holds {contents.count} ID-1 "
            f"card{'s' if contents.count > 1 else ''} ({fit.stack_mm:.2f} mm stack): "
            f"{fit.width:.2f} x {fit.depth:.2f} mm inside its Stitch Lines, "
            f"needs {fit.needed_width:.2f} x {fit.needed_depth:.2f} mm"
        )
        short = [
            f"{need - have:.2f} mm too {word}"
            for have, need, word in (
                (fit.width, fit.needed_width, "narrow"),
                (fit.depth, fit.needed_depth, "shallow"),
            )
            if have < need - LENGTH_MM
        ]
        if short:
            message += f"; {' and '.join(short)}"
        results.append(CheckResult("pocket-fit", True, fit.fits, message))
    return results


def _printed_sheets(design: Design) -> dict[str, list[Sheet]]:
    svg = render_svg(design)
    return {paper.name: read_sheets(render_pdf(svg, paper)) for paper in PAPERS}


def mockup_sheet(design: Design) -> list[CheckResult]:
    """Check 6: each Piece fits on one Mock-up sheet, or the printed Pattern is tiled with marks."""
    printed = _printed_sheets(design)
    results: list[CheckResult] = []
    for piece in design.pieces:
        min_x, min_y, max_x, max_y = path_bounds(outline_path(piece.outline))
        width, height = max_x - min_x, max_y - min_y
        size = f"Piece '{piece.name}' ({width:.1f} x {height:.1f} mm)"
        too_big = [p.name for p in PAPERS if width > p.window[0] or height > p.window[1]]
        if not too_big:
            names = " and one ".join(p.name for p in PAPERS)
            results.append(
                CheckResult("mockup-sheet", True, True, f"{size} fits on one {names} sheet")
            )
            continue
        tiled = [f"{name} PDF tiled over {len(printed[name])} sheets" for name in too_big]
        marked = all(
            len(printed[name]) > 1 and all(s.has_alignment_marks for s in printed[name])
            for name in too_big
        )
        message = f"{size} spans sheets; {', '.join(tiled)}, " + (
            "each with alignment marks" if marked else "but some sheets lack alignment marks"
        )
        results.append(CheckResult("mockup-sheet", True, marked, message))
    return results


def test_square(design: Design) -> list[CheckResult]:
    """Check 7: every printed sheet carries a test square measuring 25.00 mm."""
    results: list[CheckResult] = []
    for name, sheets in _printed_sheets(design).items():
        good = sum(
            1
            for s in sheets
            if s.test_square_mm
            and all(abs(side - TEST_SQUARE_MM) < 0.005 for side in s.test_square_mm)
        )
        results.append(
            CheckResult(
                "test-square",
                True,
                good == len(sheets),
                f"{name} PDF: {good} of {len(sheets)} sheets have a 25.00 mm test square",
            )
        )
    return results


CHECKS: tuple[Callable[[Design], list[CheckResult]], ...] = (
    closed_outline,
    seam_hole_count,
    stitch_line_offset,
    one_pitch,
    pocket_fit,
    mockup_sheet,
    test_square,
)


def run_checks(design: Design) -> list[CheckResult]:
    return [result for check in CHECKS for result in check(design)]


def blocking_failures(results: list[CheckResult]) -> list[CheckResult]:
    return [r for r in results if r.blocking and not r.passed]
