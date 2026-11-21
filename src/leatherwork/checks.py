"""Checks: rules a Pattern is tested against. Blocking Checks stop rendering; warnings only report.

To add a Check, write a function `Design -> list[CheckResult]` and append it to CHECKS.
"""

from collections.abc import Callable
from dataclasses import dataclass

from leatherwork.design import Design
from leatherwork.geometry import is_closed, outline_path, path_bounds
from leatherwork.renderers.pdf import PAPERS, TEST_SQUARE_MM, Sheet, read_sheets, render_pdf
from leatherwork.renderers.svg import render_svg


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
    mockup_sheet,
    test_square,
)


def run_checks(design: Design) -> list[CheckResult]:
    return [result for check in CHECKS for result in check(design)]


def blocking_failures(results: list[CheckResult]) -> list[CheckResult]:
    return [r for r in results if r.blocking and not r.passed]
