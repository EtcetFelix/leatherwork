"""Build Sheet renderer: deterministic Markdown for the maker."""

from dataclasses import dataclass
from fractions import Fraction

from leatherwork.construction import Step, construction_steps, shared_holes_note, supplies
from leatherwork.design import Design, Material
from leatherwork.estimate import estimate
from leatherwork.geometry import piece_area_mm2
from leatherwork.pockets import RULES as POCKET_RULES
from leatherwork.pockets import pocket_fits
from leatherwork.renderers.numbers import number
from leatherwork.rules import (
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
    SWEATBAND_WEIGHT,
    THREAD_TAIL_PER_RUN,
    Rule,
)
from leatherwork.sizing import head_fits
from leatherwork.stitching import seam_layouts, stitch_runs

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
            f"({number(band.band_mm / 2, 2)} mm half {wrap} + {number(band.thickness, 2)} mm "
            f"sweatband) = {number(HEAD_OPENING_PER_INSET.value * band.inset, 1)} mm less "
            f"round, with {number(FIT_EASE.value)} mm of ease, so a "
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
        SWEATBAND_WEIGHT,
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
    if extras:
        lines += ["", *extras]
    return _Section(lines, (OZ_TO_MM, CUTTING_WASTE, *rules))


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
        "| Stitching run | Holes | Stitch Line | Thread |",
        "|---|---|---|---|",
        *(
            f"| {run.name} | {run.holes} | {number(run.length, 1)} mm "
            f"| {number(run.thread, 0)} mm |"
            for run in stitch_runs(layouts)
        ),
    ]
    if butts:
        lines += [
            "",
            f"Butt Seams ({', '.join(butts)}) meet edge to edge and each side is punched on its "
            "own. Round a curve their Stitch Lines differ in length, so each side spreads the "
            f"same holes over its own line, within {number(SEAM_STRAIN_MAX.value)}% of the "
            "Pitch; the Stitch Line column gives the longer side.",
        ]
    shared = shared_holes_note(layouts)
    if shared:
        lines += ["", shared]
    rules = (
        STITCH_OFFSET_MIN,
        STITCH_OFFSET_MAX,
        STITCH_OFFSET_PER_THICKNESS,
        HOLE_SPACING_TOLERANCE,
        *((SEAM_STRAIN_MAX,) if butts else ()),
        *dict.fromkeys(layout.thread_rule for layout in layouts),
        THREAD_TAIL_PER_RUN,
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


def _rules_section(sections: list[_Section]) -> _Section:
    lines = ["## Rules used", ""]
    for rule in dict.fromkeys(rule for section in sections for rule in section.rules):
        where = "**Provisional Value**: verify on a Mock-up" if rule.provisional else rule.source
        lines.append(f"- {rule.name}: {number(rule.value)} {rule.unit} ({where})")
    return _Section(lines)


def render_build_sheet(design: Design) -> str:
    steps = construction_steps(design)
    sections = [
        _Section([f"# Build Sheet: {design.name}"]),
        _estimate_section(design),
        *(s for s in (_fit_section(design),) if s),
        _materials_section(design),
        *(s for s in (_stitching_section(design), _pockets_section(design)) if s),
        _tools_section(steps),
        _steps_section(steps),
    ]
    sections.append(_rules_section(sections))
    return "\n\n".join("\n".join(section.lines) for section in sections) + "\n"
