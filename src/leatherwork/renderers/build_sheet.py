"""Build Sheet renderer: deterministic Markdown for the maker."""

from leatherwork.construction import Step, construction_steps
from leatherwork.design import Design, Material
from leatherwork.geometry import area_mm2
from leatherwork.pockets import RULES as POCKET_RULES
from leatherwork.pockets import pocket_fits
from leatherwork.rules import (
    CUTTING_WASTE,
    HOLE_SPACING_TOLERANCE,
    OZ_TO_MM,
    STITCH_OFFSET_MAX,
    STITCH_OFFSET_MIN,
    STITCH_OFFSET_PER_THICKNESS,
    THREAD_PER_SEAM_LENGTH,
    THREAD_TAIL_PER_RUN,
    Rule,
)
from leatherwork.stitching import seam_layouts, stitch_runs


def _num(value: float) -> str:
    return f"{value:g}"


def _materials_section(design: Design, used: list[Rule]) -> list[str]:
    groups: dict[Material | None, list[tuple[str, float]]] = {}
    for piece in design.pieces:
        name = piece.name if piece.quantity == 1 else f"{piece.name} x{piece.quantity}"
        groups.setdefault(design.material_for(piece), []).append(
            (name, area_mm2(piece.outline) * piece.quantity)
        )
    used += [OZ_TO_MM, CUTTING_WASTE]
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
            weight = f"{_num(material.weight_oz)} oz ({thickness:.2f} mm)"
        names = ", ".join(name for name, _ in pieces)
        net_cm2 = sum(area for _, area in pieces) / 100
        lines.append(
            f"| {tannage} | {weight} | {temper} | {names} "
            f"| {net_cm2:.1f} cm² | {net_cm2 * waste:.1f} cm² |"
        )
    return lines


def _stitching_section(design: Design, used: list[Rule]) -> list[str]:
    if design.stitching is None:
        return []
    layouts = seam_layouts(design)
    used += [
        STITCH_OFFSET_MIN,
        STITCH_OFFSET_MAX,
        STITCH_OFFSET_PER_THICKNESS,
        HOLE_SPACING_TOLERANCE,
        THREAD_PER_SEAM_LENGTH,
        THREAD_TAIL_PER_RUN,
    ]
    lines = [
        "## Stitching",
        "",
        f"Pitch: {design.stitching.pitch:g} mm (one stitching iron for the Item).",
        "",
        "| Seam | Edges | Stitch Line offset | Stitch Line | Holes per edge | Thread |",
        "|---|---|---|---|---|---|",
    ]
    for layout in layouts:
        edges = ", ".join(f"{line.piece}:{line.edge}" for line in layout.lines)
        # Thread follows the longest side, so a slightly longer edge never runs short.
        longest = max(line.length for line in layout.lines)
        thread = longest * THREAD_PER_SEAM_LENGTH.value
        lines.append(
            f"| {layout.seam.name} | {edges} | {layout.offset:.2f} mm | {longest:.1f} mm "
            f"| {len(layout.lines[0].holes)} | {thread:.0f} mm |"
        )
    lines += [
        "",
        "Seams whose end holes meet, shared or a stitch apart round a corner, are stitched "
        "end to end as one run with one thread; a shared hole is punched once. Run thread "
        "includes the tails.",
        "",
        "| Stitching run | Holes | Stitch Line | Thread |",
        "|---|---|---|---|",
        *(
            f"| {run.name} | {run.holes} | {run.length:.1f} mm | {run.thread:.0f} mm |"
            for run in stitch_runs(layouts)
        ),
    ]
    return lines


def _pockets_section(design: Design, used: list[Rule]) -> list[str]:
    fits = pocket_fits(design)
    if not fits:
        return []
    used += POCKET_RULES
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
            f"| {fit.stack_mm:.2f} mm | {pocket.opening.piece}:{pocket.opening.edge} "
            f"| {', '.join(pocket.seams)} | {fit.width:.1f} x {fit.depth:.1f} mm "
            f"| {fit.needed_width:.1f} x {fit.needed_depth:.1f} mm |"
        )
    return lines


def _tools_section(steps: list[Step]) -> list[str]:
    tools = dict.fromkeys(tool for step in steps for tool in step.tools)
    return ["## Tools", "", *(f"- {tool}" for tool in tools)]


def _steps_section(steps: list[Step]) -> list[str]:
    lines = ["## Steps", ""]
    for number, step in enumerate(steps, 1):
        where = ", ".join(step.sources) or "**Provisional**: order not sourced; verify on a Mock-up"
        lines.append(f"{number}. **{step.title}** ({where})")
        lines += [f"   - {action}" for action in step.actions]
    return lines


def _rules_section(used: list[Rule]) -> list[str]:
    lines = ["## Rules used", ""]
    for rule in dict.fromkeys(used):
        where = "**Provisional Value**: verify on a Mock-up" if rule.provisional else rule.source
        lines.append(f"- {rule.name}: {_num(rule.value)} {rule.unit} ({where})")
    return lines


def render_build_sheet(design: Design) -> str:
    used: list[Rule] = []
    sections = [[f"# Build Sheet: {design.name}"], _materials_section(design, used)]
    sections += [s for s in [_stitching_section(design, used), _pockets_section(design, used)] if s]
    steps = construction_steps(design, used)
    sections += [_tools_section(steps), _steps_section(steps)]
    sections.append(_rules_section(used))
    return "\n\n".join("\n".join(section) for section in sections) + "\n"
