"""Checks: rules a Pattern is tested against. Blocking Checks stop rendering; warnings only report.

To add a Check, write a function `Pattern -> list[CheckResult]` and append it to CHECKS. The
Pattern is rendered once; Checks on the printed sheets read its PDFs back.
"""

from collections.abc import Callable
from dataclasses import dataclass

from leatherwork.geometry import (
    distance_to_path,
    edge_path,
    interior_side,
    is_closed,
    outline_path,
    path_bounds,
    path_length,
)
from leatherwork.pockets import Break, pocket_closures, pocket_fits
from leatherwork.renderers.pattern import Pattern
from leatherwork.renderers.pdf import SCALE_SQUARES, Paper, Sheet, read_sheets
from leatherwork.rules import STITCH_OFFSET_MAX, STITCH_OFFSET_MIN
from leatherwork.scene import SceneError, build_scene
from leatherwork.stitching import seam_layouts
from leatherwork.tolerances import LENGTH_MM, MEET_MM, PRINTED_SQUARE_MM
from leatherwork.wrapping import end_ruling


@dataclass(frozen=True)
class CheckResult:
    check: str
    blocking: bool
    passed: bool
    message: str


def closed_outline(pattern: Pattern) -> list[CheckResult]:
    design = pattern.design
    results: list[CheckResult] = []
    for piece in design.pieces:
        for n, outline in enumerate(piece.loops):
            what = f"Piece '{piece.name}' " + (f"cutout {n}" if n else "outline")
            if is_closed(outline):
                message = f"{what} is closed"
            else:
                message = (
                    f"{what} ends at {outline.segments[-1].to}, "
                    f"not at its start {outline.start}; add a final segment back to the start"
                )
            results.append(CheckResult("closed-outline", True, is_closed(outline), message))
    return results


def seam_hole_count(pattern: Pattern) -> list[CheckResult]:
    """Check 2: every side of a Seam carries the same number of holes at about the Pitch."""
    design = pattern.design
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
        tolerance = layout.spacing_rule.value
        spaced = ", ".join(
            f"{spacing:.2f} mm on {side}"
            for side, spacing in zip(sides, layout.spacings, strict=True)
        )
        message = (
            f"{seam}: {len(layout.lines[0].holes)} holes on each side, spaced {spaced} "
            f"against the {layout.pitch:g} mm Pitch; "
        )
        if layout.holes_at_pitch:
            message += f"within {tolerance:g}%"
        else:
            problems: list[str] = []
            fixes: list[str] = []
            if layout.off_pitch_pct > tolerance:
                problems.append(f"{layout.off_pitch_pct:.0f}% off the Pitch")
                fixes.append("each Stitch Line a whole number of Pitches long")
            if layout.sides_punched_together and layout.apart_pct > tolerance:
                problems.append(f"{layout.apart_pct:.0f}% apart between sides")
                fixes.append("the sides' edges the same length")
            message += (
                f"{' and '.join(problems)} (allowed {tolerance:g}%); make {' and '.join(fixes)}"
            )
        results.append(CheckResult("seam-hole-count", True, layout.holes_at_pitch, message))
    return results


def stitch_line_offset(pattern: Pattern) -> list[CheckResult]:
    """Check 3: each hole is 3.2-4.8 mm from its Piece's nearest edge (outline or cutout), or as
    far as the stack is thick."""
    design = pattern.design
    results: list[CheckResult] = []
    for layout in seam_layouts(design):
        distances = [
            min(distance_to_path(outline_path(loop), hole) for loop in piece.loops)
            for line in layout.lines
            for piece in [design.piece(line.piece)]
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


def wrap_ends(pattern: Pattern) -> list[CheckResult]:
    """A Wrapped Piece's two end edges are the same length and square to the edge it stands on
    (each runs straight up the band), so they meet along their length when it is bent round."""
    design = pattern.design
    results: list[CheckResult] = []
    for piece in design.pieces:
        seam = design.wrap_seam(piece.name)
        if seam is None:
            continue
        ends = [edge_path(piece.loop_of(r.edge), r.edge) for r in seam.edges]
        lengths = [path_length(end) for end in ends]
        names = " and ".join(r.edge for r in seam.edges)
        measured = " and ".join(f"{length:.2f}" for length in lengths)
        message = f"Piece '{piece.name}' wraps round Seam '{seam.name}': its end edges {names} "
        bottoms = [
            own
            for other_seam in design.seams
            if other_seam is not seam
            for own in other_seam.edges
            if own.piece == piece.name
            and any(
                ref.piece != piece.name
                and design.piece(ref.piece).loop_of(ref.edge) is not design.piece(ref.piece).outline
                for ref in other_seam.edges
            )
        ]
        leans: list[tuple[str, float]] = []
        if len(bottoms) == 1:
            bottom = edge_path(piece.loop_of(bottoms[0].edge), bottoms[0].edge)
            side = interior_side(piece, bottoms[0].edge)
            leans = [
                (ref.edge, end_ruling(bottom, side, end)[1])
                for ref, end in zip(seam.edges, ends, strict=True)
            ]
        leaning = [(edge, lean) for edge, lean in leans if lean > MEET_MM]
        if abs(lengths[0] - lengths[1]) > MEET_MM:
            passed = False
            message += f"are {measured} mm long, so they can't meet; make them the same length"
        elif leaning:
            passed = False
            edge, lean = leaning[0]
            message += (
                f"can't meet along their length: '{edge}' strays {lean:.3f} mm off square to "
                f"'{bottoms[0].edge}'; draw each end edge square to the edge the band stands on"
            )
        else:
            passed = True
            message += f"meet ({measured} mm)"
        results.append(CheckResult("wrap-ends", True, passed, message))
    return results


def wrap_assembles(pattern: Pattern) -> list[CheckResult]:
    """An Item with a Wrapped Piece builds its 3D assembly: every condition the scene refuses a
    wrap for is reported here, so a Design that passes its Checks also animates."""
    design = pattern.design
    if not any(design.wrap_seam(piece.name) for piece in design.pieces):
        return []
    try:
        build_scene(design)
    except SceneError as exc:
        return [CheckResult("wrap-assembles", True, False, f"The wrap can't be assembled: {exc}")]
    return [CheckResult("wrap-assembles", True, True, "The wrap assembles in 3D")]


def pocket_fit_check(pattern: Pattern) -> list[CheckResult]:
    """Check 5: each Pocket fits its contents plus Clearance, measured inside its Stitch Lines."""
    design = pattern.design
    results: list[CheckResult] = []
    for fit in pocket_fits(design):
        message = (
            f"Pocket '{fit.pocket.name}' holds {fit.pocket.contents.describe()} "
            f"({fit.stack_mm:.2f} mm stack): "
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


def _between(found: Break) -> str:
    return f"between Seams '{found.before}' and '{found.after}'"


def pocket_closed(pattern: Pattern) -> list[CheckResult]:
    """Each Pocket's Seams close every side but its opening; a Gap left on purpose is declared."""
    results: list[CheckResult] = []
    for closure in pocket_closures(pattern.design):
        pocket = closure.pocket
        piece = pocket.opening.piece
        problems = [
            f"{found.length:.2f} mm gap {_between(found)}, from "
            f"({found.start[0]:.2f}, {found.start[1]:.2f}) to "
            f"({found.end[0]:.2f}, {found.end[1]:.2f}) on {piece}; stitch it shut and list the "
            "Seam (round a rounded corner, draw the corner as an arc in one Seam's edge), or "
            "name the unstitched edge there and list it under the Pocket's gaps"
            for found in closure.breaks
            if not found.gaps
        ] + [
            f"{piece}:{gap} is listed under gaps, but the Pocket's Seams do not stop short of "
            "each other either side of it; take it off the list"
            for gap in closure.stray_gaps
        ]
        if problems:
            message = f"Pocket '{pocket.name}' is not closed: {'; '.join(problems)}"
        else:
            message = (
                f"Pocket '{pocket.name}' is closed by its Seams apart from its opening "
                f"{piece}:{pocket.opening.edge}"
            ) + "".join(
                f" and its Gap {', '.join(f'{piece}:{gap}' for gap in found.gaps)} "
                f"({found.length:.2f} mm {_between(found)})"
                for found in closure.breaks
            )
        results.append(CheckResult("pocket-closed", True, closure.closed, message))
    return results


def _where(paper: Paper, sheets: list[Sheet], index: int, fits: bool) -> tuple[bool, str]:
    """Whether the Piece at `index` is printed usably on `paper`, and how."""
    shown = [(n, s.pieces[index]) for n, s in enumerate(sheets, start=1) if index in s.pieces]
    whole = [n for n, printed in shown if printed.whole]
    numbers = ", ".join(str(n) for n, _ in shown)
    if whole:
        return True, f"whole on {paper.name} sheet {whole[0]}"
    if not shown:
        return False, f"missing from the {paper.name} PDF"
    if fits:
        return False, (
            f"cut off by the edge of {paper.name} sheet{'s' if len(shown) > 1 else ''} "
            f"{numbers} although it fits on one sheet"
        )
    unmarked = [str(n) for n, _ in shown if not sheets[n - 1].has_alignment_marks]
    if unmarked:
        missing = ", ".join(unmarked)
        return False, f"tiled over {paper.name} sheets {numbers}; {missing} lack alignment marks"
    return True, f"tiled over {paper.name} sheets {numbers}, each with alignment marks"


def mockup_sheet(pattern: Pattern) -> list[CheckResult]:
    """Check 6: each Piece is printed whole on one Mock-up sheet where it fits one, else tiled
    over sheets that all carry alignment marks; judged from where it lands in the PDFs."""
    printed = {paper: read_sheets(pdf) for paper, pdf in pattern.pdfs.items()}
    results: list[CheckResult] = []
    for index, piece in enumerate(pattern.design.pieces):
        min_x, min_y, max_x, max_y = path_bounds(outline_path(piece.outline))
        width, height = max_x - min_x, max_y - min_y
        verdicts = [
            _where(paper, sheets, index, width <= paper.window[0] and height <= paper.window[1])
            for paper, sheets in printed.items()
        ]
        message = f"Piece '{piece.name}' ({width:.1f} x {height:.1f} mm) is " + "; ".join(
            where for _, where in verdicts
        )
        results.append(CheckResult("mockup-sheet", True, all(ok for ok, _ in verdicts), message))
    return results


def _squares_ok(sheet: Sheet) -> bool:
    expected = sorted(square.size_mm for square in SCALE_SQUARES)
    measured = sheet.test_squares_mm
    return len(measured) == len(expected) and all(
        abs(side - size) < PRINTED_SQUARE_MM
        for (w, h), size in zip(measured, expected, strict=True)
        for side in (w, h)
    )


def test_square(pattern: Pattern) -> list[CheckResult]:
    """Check 7: every printed sheet carries test squares measuring 25.00 mm and 1 in on the
    page."""
    names = " and ".join(square.stated for square in SCALE_SQUARES)
    results: list[CheckResult] = []
    for paper, pdf in pattern.pdfs.items():
        sheets = read_sheets(pdf)
        good = sum(1 for sheet in sheets if _squares_ok(sheet))
        message = f"{paper.name} PDF: {good} of {len(sheets)} sheets have {names} test squares"
        bad = next(((n, s) for n, s in enumerate(sheets, start=1) if not _squares_ok(s)), None)
        if bad:
            number, sheet = bad
            sizes = " and ".join(f"{w:.2f} x {h:.2f} mm" for w, h in sheet.test_squares_mm)
            message += (
                f"; sheet {number} measures {sizes}" if sizes else f"; sheet {number} has none"
            )
        results.append(CheckResult("test-square", True, good == len(sheets), message))
    return results


CHECKS: tuple[Callable[[Pattern], list[CheckResult]], ...] = (
    closed_outline,
    seam_hole_count,
    stitch_line_offset,
    wrap_ends,
    wrap_assembles,
    pocket_fit_check,
    pocket_closed,
    mockup_sheet,
    test_square,
)


def run_checks(pattern: Pattern) -> list[CheckResult]:
    return [result for check in CHECKS for result in check(pattern)]


def blocking_failures(results: list[CheckResult]) -> list[CheckResult]:
    return [r for r in results if r.blocking and not r.passed]
