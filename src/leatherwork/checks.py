"""Checks: rules a Pattern is tested against. Blocking Checks stop rendering; warnings only report.

To add a Check, write a function `Pattern -> list[CheckResult]` and append it to CHECKS. The
Pattern is rendered once; Checks on the printed sheets read its PDFs back.
"""

from collections.abc import Callable
from dataclasses import dataclass

from leatherwork.construction import sweatbands
from leatherwork.geometry import (
    distance_to_path,
    edge_path,
    interior_side,
    is_closed,
    outline_path,
    path_bounds,
    path_length,
)
from leatherwork.pockets import Break, pocket_closures, pocket_fits, pocket_reaches
from leatherwork.renderers.pattern import Pattern
from leatherwork.renderers.pdf import SCALE_SQUARES, Paper, Sheet, read_sheets
from leatherwork.rules import (
    BRIM_WIDTH_MAX,
    BRIM_WIDTH_MIN,
    CROWN_HEIGHT_MAX,
    CROWN_HEIGHT_MIN,
    HEAD_OPENING_TOLERANCE,
    HOLE_PER_THREAD,
    REGULAR_OVAL,
    SEAM_STRAIN_MAX,
    STITCH_OFFSET_MAX,
    STITCH_OFFSET_MIN,
    THREAD_PASSES_PER_HOLE,
)
from leatherwork.scene import SceneError, build_scene
from leatherwork.sizing import head_fits
from leatherwork.stitching import hole_passes, seam_layouts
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
                problems.append(f"{layout.off_pitch_pct:.2f}% off the Pitch")
                fixes.append("each Stitch Line a whole number of Pitches long")
            if layout.sides_punched_together and layout.apart_pct > tolerance:
                problems.append(f"{layout.apart_pct:.2f}% apart between sides")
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


def seam_allowance(pattern: Pattern) -> list[CheckResult]:
    """A lap, fold-over or sandwich Seam's Allowances take up their strain: each side's edge
    against its inset at the Stitch Line, within SEAM_STRAIN_MAX (ADR 0004, 0007)."""
    results: list[CheckResult] = []
    for layout in seam_layouts(pattern.design):
        if not layout.has_allowance:
            continue
        worst = max(layout.lines, key=lambda line: line.strain)
        allowed = SEAM_STRAIN_MAX.value
        strain = round(layout.strain_pct, 2)
        passed = strain <= allowed
        message = (
            f"Seam '{layout.seam.name}' ({layout.seam.kind}): {layout.offset:.2f} mm Allowance "
            f"strained {strain:.2f}% on {worst.piece}:{worst.edge}; "
        )
        message += (
            f"within {allowed:g}%"
            if passed
            else f"over the {allowed:g}% allowed; set a smaller offset or a gentler curve"
        )
        results.append(CheckResult("seam-allowance", True, passed, message))
    return results


def thread_passes(pattern: Pattern) -> list[CheckResult]:
    """No stitch hole carries more thread than it is cut for: one stitch, its two needles
    (THREAD_PASSES_PER_HOLE, sized by HOLE_PER_THREAD). A hole two runs share carries twice."""
    holes, most, over = hole_passes(pattern.design)
    if not holes:
        return []
    takes = (
        f"a hole cut {HOLE_PER_THREAD.value:g}x the thread takes {THREAD_PASSES_PER_HOLE.value:g}"
    )
    if not over:
        message = f"{holes} holes: no hole carries more than {most} thread passes; {takes}"
        return [CheckResult("thread-passes", True, True, message)]
    problems = [
        f"{o.holes} hole{' on' if o.holes == 1 else 's on'} {o.piece} "
        f"carr{'ies' if o.holes == 1 else 'y'} {o.passes} thread passes (Seams "
        f"{' and '.join(repr(r) for r in o.runs)}, each a run of its own, through "
        f"{'it' if o.holes == 1 else 'each'})"
        for o in over
    ]
    message = (
        f"{'; '.join(problems)}, where {takes}: stop one Seam's Stitch Line a stitch short of "
        "the other's (end its edge at a corner the other does not reach), or give it its own "
        "row of holes"
    )
    return [CheckResult("thread-passes", True, False, message)]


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


def assembles(pattern: Pattern) -> list[CheckResult]:
    """The Design has the one 3D assembly `leatherwork scene` and `animate` need, built here the
    way they build it, so a Design that passes also animates. The Pattern and Build Sheet of a
    stacked Item don't need the scene, so there this only warns; an Item with a Wrapped Piece
    takes its Pattern's BACK and FRONT ticks from the scene, so there it blocks."""
    design = pattern.design
    blocking = any(design.wrap_seam(piece.name) for piece in design.pieces)
    try:
        build_scene(design)
    except SceneError as exc:
        message = f"`leatherwork scene` and `animate` will refuse this Design: {exc}"
        return [CheckResult("assembly", blocking, False, message)]
    return [CheckResult("assembly", blocking, True, "The Item assembles in 3D")]


def _off(difference: float, more: str, less: str) -> str:
    return f"{abs(difference):.2f} mm too {more if difference > 0 else less}"


def head_opening(pattern: Pattern) -> list[CheckResult]:
    """A head opening is as long round as the stated head needs (docs/research/05 R2, R5)."""
    design = pattern.design
    openings = [band.opening for band in sweatbands(design)]
    if design.head is None:
        return [
            CheckResult(
                "head-opening",
                True,
                False,
                f"{opening.piece}:{opening.edge} is a head opening, but the Design states no "
                "head to size it for; add `head: {circumference: <mm>}`",
            )
            for opening in openings
        ]
    if not openings:
        message = (
            "The Design states a head, but no wrapped Piece stands in a Cutout to be its head "
            "opening; remove `head`, or butt-join a wrapped Piece that has a material to a "
            "Cutout's Closed Edge"
        )
        return [CheckResult("head-opening", True, False, message)]
    results: list[CheckResult] = []
    for fit in head_fits(design):
        band, opening = fit.band, fit.band.opening
        difference = band.opening_mm - fit.needed_round
        passed = abs(difference) <= HEAD_OPENING_TOLERANCE.value
        message = (
            f"{opening.piece}:{opening.edge} is {band.opening_mm:.2f} mm round; a "
            f"{fit.head.circumference:g} mm head needs {fit.needed_round:.2f} mm "
            f"({fit.head.circumference:g} + 2 pi x ({band.band_mm / 2:.2f} mm half "
            f"{band.wrap.piece} + {band.strip:.2f} mm backing strip + {band.thickness:.2f} mm "
            "sweatband))"
        )
        if not passed:
            message += (
                f"; {_off(difference, 'long', 'short')} (allowed "
                f"{HEAD_OPENING_TOLERANCE.value:g} mm): scale the opening, and the Pieces drawn "
                "from it, to that length round"
            )
        results.append(CheckResult("head-opening", True, passed, message))
    return results


def head_oval(pattern: Pattern) -> list[CheckResult]:
    """A head opening is a four-arc oval as long and wide as the stated head needs: the head's
    own length and width, or the regular oval's (docs/research/05 R3, R4)."""
    results: list[CheckResult] = []
    for fit in head_fits(pattern.design):
        head, name = fit.head, f"{fit.band.opening.piece}:{fit.band.opening.edge}"
        fault = fit.oval_fault()
        if fault:
            message = f"{name} is not a four-arc oval: {fault}"
            results.append(CheckResult("head-oval", True, False, message))
            continue
        (length, width), (need_length, need_width), (r1, r2) = fit.size, fit.needed_size, fit.radii
        whose = (
            f"the regular oval for a {head.circumference:g} mm head "
            f"({REGULAR_OVAL.value:g} mm longer than wide)"
            if head.length is None
            else f"a head {head.length:g} x {head.width:g} mm"
        )
        message = (
            f"{name} is a four-arc oval {length:.2f} x {width:.2f} mm (end arcs {r1:.2f} mm "
            f"radius, side arcs {r2:.2f} mm); {whose} needs {need_length:.2f} x "
            f"{need_width:.2f} mm"
        )
        off = [
            _off(have - need, more, less)
            for have, need, more, less in (
                (length, need_length, "long", "short"),
                (width, need_width, "wide", "narrow"),
            )
            if abs(have - need) > HEAD_OPENING_TOLERANCE.value
        ]
        if off:
            message += (
                f"; {' and '.join(off)} (allowed {HEAD_OPENING_TOLERANCE.value:g} mm): draw it "
                "that size, keeping its length round"
            )
            if head.length is None:
                message += ", or state the head's length and width if the Brief gives them"
        results.append(CheckResult("head-oval", True, not off, message))
    return results


def wrap_edges(pattern: Pattern) -> list[CheckResult]:
    """Each edge of a wrapped Piece is as long as the Closed Edge it joins, within one Pitch:
    leather has no ease (docs/research/05 R10)."""
    results: list[CheckResult] = []
    for fit in head_fits(pattern.design):
        for closure in fit.closures:
            own, far = closure.own, closure.far
            longer = closure.far_mm - closure.own_mm
            passed = abs(longer) <= closure.layout.pitch
            message = (
                f"Seam '{closure.layout.seam.name}': {own.piece}:{own.edge}{closure.measured} "
                f"is {closure.own_mm:.2f} mm long and {far.piece}:{far.edge}{closure.measured} "
                f"is {closure.far_mm:.2f} mm round"
            )
            if not passed:
                message += (
                    f"; {far.piece}:{far.edge} is {abs(longer):.2f} mm "
                    f"{'longer' if longer > 0 else 'shorter'} (allowed one "
                    f"{closure.layout.pitch:g} mm Pitch), and leather has no ease: draw both "
                    "edges the same length"
                )
            results.append(CheckResult("wrap-edges", True, passed, message))
    return results


def crown_and_brim(pattern: Pattern) -> list[CheckResult]:
    """The wrapped Piece's top stays inside the head opening's end arcs, so the Piece closing
    it has ends (docs/research/05 R11, blocking); how high it stands and how wide the brim is
    are only compared with the usual ranges (R14, warnings)."""
    results: list[CheckResult] = []
    for fit in head_fits(pattern.design):
        band, opening = fit.band.wrap.piece, fit.band.opening
        name = f"{opening.piece}:{opening.edge}"
        (height, inset), (narrowest, widest), end_arcs = fit.crown, fit.brim, fit.radii[0]
        results += [
            CheckResult(
                "crown-inset",
                True,
                inset < end_arcs,
                f"{band}'s top stands {inset:.2f} mm in from {name}, whose end arcs are "
                f"{end_arcs:.2f} mm in radius"
                + ("" if inset < end_arcs else "; make the inset less, or the top has no ends"),
            ),
            CheckResult(
                "crown-height",
                False,
                CROWN_HEIGHT_MIN.value - LENGTH_MM <= height <= CROWN_HEIGHT_MAX.value + LENGTH_MM,
                f"{band} stands {height:.1f} mm high; crowns are usually "
                f"{CROWN_HEIGHT_MIN.value:g} to {CROWN_HEIGHT_MAX.value:g} mm",
            ),
            CheckResult(
                "brim-width",
                False,
                BRIM_WIDTH_MIN.value - LENGTH_MM <= narrowest
                and widest <= BRIM_WIDTH_MAX.value + LENGTH_MM,
                f"{opening.piece} is {narrowest:.1f} to {widest:.1f} mm wide round {name}; "
                f"brims are usually {BRIM_WIDTH_MIN.value:g} to {BRIM_WIDTH_MAX.value:g} mm",
            ),
        ]
    return results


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


def pocket_reach(pattern: Pattern) -> list[CheckResult]:
    """Each Pocket's Reveal is left bare so its contents can be gripped: no other Pocket's cards
    lie over it on the face of the stack it is bare on."""
    results: list[CheckResult] = []
    for reach in pocket_reaches(pattern.design):
        pocket = reach.pocket
        opening = f"{pocket.opening.piece}:{pocket.opening.edge}"
        message = (
            f"Pocket '{pocket.name}': its {pocket.contents.describe()} "
            f"stand{'s' if pocket.contents.count == 1 else ''} {reach.stands:.1f} mm out of "
            f"{opening}, bare on the {reach.face}"
        )
        if reach.covered_by:
            message += "".join(
                f", but Pocket '{name}''s cards lie over that face, {rise:.1f} mm above {opening}"
                for name, rise in reach.covered_by
            ) + (
                ", so they must come out before these can be gripped: put the Pockets on "
                "opposite faces of a layer, or keep the other cards below this opening"
            )
        else:
            message += "; no other Pocket's cards lie over it"
        results.append(CheckResult("pocket-reach", True, not reach.covered_by, message))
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
    seam_allowance,
    thread_passes,
    wrap_ends,
    assembles,
    head_opening,
    head_oval,
    wrap_edges,
    crown_and_brim,
    pocket_fit_check,
    pocket_closed,
    pocket_reach,
    mockup_sheet,
    test_square,
)


def run_checks(pattern: Pattern) -> list[CheckResult]:
    return [result for check in CHECKS for result in check(pattern)]


def blocking_failures(results: list[CheckResult]) -> list[CheckResult]:
    return [r for r in results if r.blocking and not r.passed]
