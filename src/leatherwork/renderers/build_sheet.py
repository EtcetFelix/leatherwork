"""Build Sheet and Mock-up Checklist renderers: deterministic Markdown for the maker."""

from dataclasses import dataclass
from fractions import Fraction

from leatherwork.construction import (
    Step,
    construction_steps,
    finish_line,
    shared_holes_note,
    supplies,
    sweatbands,
    tee_seams,
    thread_line,
    unsourced_methods,
)
from leatherwork.design import Design, Material
from leatherwork.estimate import estimate
from leatherwork.geometry import piece_area_mm2
from leatherwork.pockets import RULES as POCKET_RULES
from leatherwork.pockets import pocket_closures, pocket_fits
from leatherwork.renderers.numbers import number
from leatherwork.rules import (
    BACKING_STRIP_THICKNESS,
    BRIM_WIDTH_MAX,
    BRIM_WIDTH_MIN,
    CROWN_HEIGHT_MAX,
    CROWN_HEIGHT_MIN,
    CUTTING_WASTE,
    FIT_EASE,
    HAT_SIZE,
    HEAD_OPENING_PER_INSET,
    HEAD_OPENING_TOLERANCE,
    HOLE_SPACING_TOLERANCE,
    OZ_TO_MM,
    REGULAR_OVAL,
    SEAM_STRAIN_MAX,
    STITCH_OFFSET_MAX,
    STITCH_OFFSET_MIN,
    STITCH_OFFSET_PER_THICKNESS,
    THREAD_LENGTH_MAX,
    THREAD_TAIL_PER_RUN,
    Rule,
)
from leatherwork.sizing import head_fits
from leatherwork.stitching import ThreadLength, seam_layouts, stitch_runs

CM2_PER_FT2 = 929.0304
"""Exact by definition (1 ft = 30.48 cm); US leather is sold by the square foot."""


def _area(cm2: float) -> str:
    return f"{number(cm2, 1)} cm² ({number(cm2 / CM2_PER_FT2, 2)} ft²)"


@dataclass(frozen=True)
class _Section:
    lines: list[str]
    rules: tuple[Rule, ...] = ()
    """Rules the section applies, for "Rules used" to cite or flag."""


def _estimate_section(design: Design) -> _Section:
    found = estimate(design)
    hours, minutes = divmod(found.minutes, 60)
    time = f"{hours} h {minutes} min" if hours else f"{minutes} min"
    *first, last = found.tasks
    tasks = f"{', '.join(first)}{',' if len(first) > 1 else ''} and {last}"
    lines = [
        "## Difficulty and time",
        "",
        f"Difficulty: {found.level.value} ({found.reason}).",
        "",
        f"Estimated build time: about {time}, from {tasks}. Drying time is not included.",
    ]
    return _Section(lines, found.rules)


def _hat_size(head_cm: float) -> str:
    """The nearest US size, which come in eighths: "7", "7 1/8", "7 1/4"."""
    whole, part = divmod(Fraction(round(head_cm / HAT_SIZE.value * 8), 8), 1)
    return f"{whole} {part}" if part else f"{whole}"


def _fit_section(design: Design) -> _Section | None:
    """The head the Design states, its hat size (docs/research/05 R1), and what the head
    opening, the crown and the brim measure against it: the figures the sizing Checks hold."""
    fits = head_fits(design)
    if not fits:
        return None
    lines = ["## Fit"]
    stated = False
    for fit in fits:
        head, band = fit.head, fit.band
        wrap, name = band.wrap.piece, f"{band.opening.piece}:{band.opening.edge}"
        (length, width), (need_length, need_width), (r1, r2) = fit.size, fit.needed_size, fit.radii
        (height, inset), (narrowest, widest) = fit.crown, fit.brim
        stated = head.length is not None
        lines += [
            "",
            f"Head circumference: {number(head.circumference, 0)} mm "
            f"({number(head.circumference / 10, 1)} cm), US hat size "
            f"{_hat_size(head.circumference / 10)} (cm / {number(HAT_SIZE.value)}, to the "
            "nearest 1/8)."
            + (
                f" Head length and width: {number(head.length or 0)} x "
                f"{number(head.width or 0)} mm."
                if stated
                else ""
            ),
            "",
            f"{name} is {number(band.opening_mm, 1)} mm round, where the middle of {wrap}'s "
            f"thickness stands. The head meets the sweatband's inner face: 2 pi x "
            f"({number(band.band_mm / 2, 2)} mm half {wrap} + {number(band.strip, 2)} mm "
            f"backing strip + {number(band.thickness, 2)} mm sweatband; the strip behind "
            f"Seam '{band.base.seam.name}' lies under the sweatband's lower edge) = "
            f"{number(HEAD_OPENING_PER_INSET.value * band.inset, 1)} mm less round, "
            f"with {number(FIT_EASE.value)} mm of ease, so a "
            f"{number(head.circumference, 0)} mm head needs {number(fit.needed_round, 1)} mm "
            f"(within {number(HEAD_OPENING_TOLERANCE.value)} mm). Each 1 mm more sweatband fits "
            f"a head {number(HEAD_OPENING_PER_INSET.value, 1)} mm smaller.",
            "",
            f"{name} is an oval {number(length, 1)} x {number(width, 1)} mm, with end arcs of "
            f"{number(r1, 1)} mm radius and side arcs of {number(r2, 1)} mm. "
            + (
                "The stated head"
                if stated
                else "No head length or width is stated, so the head is taken as a regular "
                f"oval, {number(REGULAR_OVAL.value)} mm longer than wide, which"
            )
            + f" needs {number(need_length, 1)} x {number(need_width, 1)} mm (within "
            f"{number(HEAD_OPENING_TOLERANCE.value)} mm).",
            "",
            f"{wrap} stands {number(height, 0)} mm high (usually "
            f"{number(CROWN_HEIGHT_MIN.value)} to {number(CROWN_HEIGHT_MAX.value)} mm), its top "
            f"{number(inset, 0)} mm in from {name} all round. {band.opening.piece} is "
            f"{number(narrowest, 0)} to {number(widest, 0)} mm wide (usually "
            f"{number(BRIM_WIDTH_MIN.value)} to {number(BRIM_WIDTH_MAX.value)} mm).",
        ]
    rules = (
        HAT_SIZE,
        HEAD_OPENING_PER_INSET,
        FIT_EASE,
        BACKING_STRIP_THICKNESS,
        *(rule for fit in fits for rule in fit.band.rules),
        OZ_TO_MM,
        HEAD_OPENING_TOLERANCE,
        *(() if stated else (REGULAR_OVAL,)),
        CROWN_HEIGHT_MIN,
        CROWN_HEIGHT_MAX,
        BRIM_WIDTH_MIN,
        BRIM_WIDTH_MAX,
    )
    return _Section(lines, rules)


def _materials_section(design: Design) -> _Section:
    groups: dict[Material | None, list[tuple[str, float]]] = {}
    for piece in design.pieces:
        name = piece.name if piece.quantity == 1 else f"{piece.name} x{piece.quantity}"
        groups.setdefault(design.material_for(piece), []).append(
            (name, piece_area_mm2(piece) * piece.quantity)
        )
    waste = 1 + CUTTING_WASTE.value / 100
    lines = [
        "## Materials",
        "",
        "| Tannage | Weight | Temper | Pieces | Net area | With waste |",
        "|---|---|---|---|---|---|",
    ]
    for material, pieces in groups.items():
        if material is None:
            tannage, weight, temper = "unspecified", "unspecified", "unspecified"
        else:
            thickness = material.weight_oz * OZ_TO_MM.value
            tannage, temper = material.tannage, material.temper
            weight = f"{number(material.weight_oz)} oz ({number(thickness, 2)} mm)"
        names = ", ".join(name for name, _ in pieces)
        net_cm2 = sum(area for _, area in pieces) / 100
        lines.append(
            f"| {tannage} | {weight} | {temper} | {names} "
            f"| {_area(net_cm2)} | {_area(net_cm2 * waste)} |"
        )
    extras, rules = supplies(design)
    thread = thread_line(design)
    lines += ["", *extras, *([thread] if thread else []), finish_line(design)]
    return _Section(lines, (OZ_TO_MM, CUTTING_WASTE, *rules))


def _lengths(lengths: list[ThreadLength]) -> str:
    return "; ".join(f"{n.holes} holes, {number(n.thread, 0)} mm" for n in lengths)


def _stitching_section(design: Design) -> _Section | None:
    if design.stitching is None:
        return None
    layouts = seam_layouts(design)
    lines = [
        "## Stitching",
        "",
        f"Pitch: {number(design.stitching.pitch)} mm (one stitching iron for the Item).",
        "",
        "| Seam | Edges | Stitch Line offset | Stitch Line | Holes per edge | Thread |",
        "|---|---|---|---|---|---|",
    ]
    for layout in layouts:
        edges = ", ".join(f"{line.piece}:{line.edge}" for line in layout.lines)
        longest = max(line.length for line in layout.lines)
        lines.append(
            f"| {layout.seam.name} | {edges} | {number(layout.offset, 2)} mm "
            f"| {number(longest, 1)} mm | {len(layout.lines[0].holes)} "
            f"| {number(layout.thread, 0)} mm |"
        )
    butts = [layout.seam.name for layout in layouts if layout.seam.kind == "butt"]
    lines += [
        "",
        "Seams whose end holes meet, shared or a stitch apart round a corner, are stitched "
        "end to end as one run with one thread; a shared hole is punched once. Run thread "
        "includes the tails.",
        *(
            [
                "",
                "Each butt Seam is a run of its own, baseball stitched across its join; its "
                "holes are on both sides.",
            ]
            if butts
            else []
        ),
        "",
        f"A run needing more than {number(THREAD_LENGTH_MAX.value)} mm of thread is sewn in "
        "lengths, each with its own tails, joined where one runs out (the Steps say how).",
        "",
        "| Stitching run | Holes | Stitch Line | Thread | Lengths |",
        "|---|---|---|---|---|",
        *(
            f"| {name} | {holes} | {number(length, 1)} mm | {number(thread, 0)} mm "
            f"| {_lengths(lengths)} |"
            for name, holes, length, thread, lengths in [
                *((r.name, r.holes, r.length, r.thread, r.lengths) for r in stitch_runs(layouts)),
                *(
                    ("sweatband", len(b.row.holes), b.row.length, b.thread, b.stitches.lengths)
                    for b in sweatbands(design)
                ),
            ]
        ),
    ]
    if butts:
        lines += [
            "",
            f"Butt Seams ({', '.join(butts)}) meet edge to edge and each side is punched on its "
            "own"
            + "".join(
                f"; Seam '{seam}' is a Tee Seam: {edge}'s edge meets {wrapped}'s grain face"
                for seam, edge, wrapped in tee_seams(design)
            )
            + ". Round a curve their Stitch Lines differ in length, so each side spreads the "
            f"same holes over its own line, within {number(SEAM_STRAIN_MAX.value)}% of the "
            "Pitch; the Stitch Line column gives the longer side.",
        ]
    turned = [layout for layout in layouts if layout.has_allowance]
    lines += [
        line
        for layout in turned
        for line in (
            "",
            f"Seam '{layout.seam.name}' ({layout.seam.kind}): its {number(layout.offset, 2)} mm "
            f"Allowance beyond the Stitch Line is strained {number(layout.strain_pct, 2)}% "
            f"(allowed {number(SEAM_STRAIN_MAX.value)}%), saddle stitched through every layer.",
        )
    ]
    shared = shared_holes_note(layouts)
    if shared:
        lines += ["", shared]
    rules = (
        STITCH_OFFSET_MIN,
        STITCH_OFFSET_MAX,
        STITCH_OFFSET_PER_THICKNESS,
        HOLE_SPACING_TOLERANCE,
        *((SEAM_STRAIN_MAX,) if butts or turned else ()),
        *dict.fromkeys(layout.thread_rule for layout in layouts),
        THREAD_TAIL_PER_RUN,
        THREAD_LENGTH_MAX,
    )
    return _Section(lines, rules)


def _pockets_section(design: Design) -> _Section | None:
    fits = pocket_fits(design)
    if not fits:
        return None
    lines = [
        "## Pockets",
        "",
        "Room is measured inside the Stitch Lines. Needs = contents + stack thickness across "
        "+ Clearance.",
        "",
        "| Pocket | Holds | Stack | Opening | Seams | Inside Stitch Lines | Needs |",
        "|---|---|---|---|---|---|---|",
    ]
    for fit in fits:
        pocket = fit.pocket
        lines.append(
            f"| {pocket.name} | {pocket.contents.describe()} "
            f"| {number(fit.stack_mm, 2)} mm | {pocket.opening.piece}:{pocket.opening.edge} "
            f"| {', '.join(pocket.seams)} | {number(fit.width, 1)} x {number(fit.depth, 1)} mm "
            f"| {number(fit.needed_width, 1)} x {number(fit.needed_depth, 1)} mm |"
        )
    for closure in pocket_closures(design):
        piece = closure.pocket.opening.piece
        for found in closure.breaks:
            if found.gaps:
                gaps = ", ".join(f"{piece}:{gap}" for gap in found.gaps)
                lines += [
                    "",
                    f"Pocket '{closure.pocket.name}' is left open at its Gap {gaps} as well as "
                    f"its opening: {number(found.length, 1)} mm unstitched between Seams "
                    f"'{found.before}' and '{found.after}'.",
                ]
    return _Section(lines, POCKET_RULES)


def _tools_section(steps: list[Step]) -> _Section:
    tools = dict.fromkeys(tool for step in steps for tool in step.tools)
    return _Section(["## Tools", "", *(f"- {tool}" for tool in tools)])


def _steps_section(steps: list[Step]) -> _Section:
    lines = ["## Steps", ""]
    for n, step in enumerate(steps, 1):
        where = ", ".join(step.sources) or "**Provisional**: order not sourced; verify on a Mock-up"
        lines.append(f"{n}. **{step.title}** ({where})")
        lines += [f"   - {action}" for action in step.actions]
    return _Section(lines, tuple(rule for step in steps for rule in step.rules))


def _rules_used(sections: list[_Section]) -> list[Rule]:
    return list(dict.fromkeys(rule for section in sections for rule in section.rules))


def _rules_section(sections: list[_Section]) -> _Section:
    lines = ["## Rules used", ""]
    for rule in _rules_used(sections):
        where = "**Provisional Value**: verify on a Mock-up" if rule.provisional else rule.source
        lines.append(f"- {rule.name}: {number(rule.value)} {rule.unit} ({where})")
    return _Section(lines)


def _sections(design: Design) -> tuple[list[Step], list[_Section]]:
    """The steps, and every section that applies rules."""
    steps = construction_steps(design)
    return steps, [
        _Section([f"# Build Sheet: {design.name}"]),
        _estimate_section(design),
        *(s for s in (_fit_section(design),) if s),
        _materials_section(design),
        *(s for s in (_stitching_section(design), _pockets_section(design)) if s),
        _tools_section(steps),
        _steps_section(steps),
    ]


def render_build_sheet(design: Design) -> str:
    _, sections = _sections(design)
    sections.append(_rules_section(sections))
    return "\n\n".join("\n".join(section.lines) for section in sections) + "\n"


def render_mockup_checklist(design: Design) -> str:
    """Everything the Build Sheet flags as Provisional, each with how to confirm it."""
    steps, sections = _sections(design)
    lines = [
        f"# Mock-up Checklist: {design.name}",
        "",
        "Generated from the Design by `leatherwork render`, which overwrites it: everything "
        "build-sheet.md flags as Provisional. Build the Pattern in cardstock, then the first "
        "Item in leather, and record what you find in the Item's own Mock-up notes.",
        "",
        "## Provisional Values",
        "",
        "| Provisional Value | Value used | How to measure | Measured |",
        "|---|---|---|---|",
        *(
            f"| {rule.name} | {number(rule.value)} {rule.unit} | {how} | |"
            for rule in _rules_used(sections)
            if (how := rule.measure) is not None
        ),
        "",
        "## Provisional steps",
        "",
        "| Step | Not sourced | What to check | Result |",
        "|---|---|---|---|",
    ]
    for n, step in enumerate(steps, 1):
        if not step.sources:
            lines.append(
                f"| {n}. {step.title} | Its place in the order | Could it be done at this "
                "point, and did anything need doing first? | |"
            )
        lines += [
            f"| {n}. {step.title} | {method} | Did the method work as written? Note what you "
            "changed. | |"
            for method in unsourced_methods(step)
        ]
    return "\n".join(lines) + "\n"
