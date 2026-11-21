"""Build Sheet renderer: deterministic Markdown for the maker."""

from leatherwork.design import Design, Material
from leatherwork.geometry import area_mm2
from leatherwork.rules import CUTTING_WASTE, OZ_TO_MM, Rule


def _num(value: float) -> str:
    return f"{value:g}"


def _materials_section(design: Design, used: list[Rule]) -> list[str]:
    groups: dict[Material | None, list[tuple[str, float]]] = {}
    for piece in design.pieces:
        groups.setdefault(design.material_for(piece), []).append(
            (piece.name, area_mm2(piece.outline))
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


def _rules_section(used: list[Rule]) -> list[str]:
    lines = ["## Rules used", ""]
    for rule in dict.fromkeys(used):
        where = "**Provisional Value**: verify on a Mock-up" if rule.provisional else rule.source
        lines.append(f"- {rule.name}: {_num(rule.value)} {rule.unit} ({where})")
    return lines


def render_build_sheet(design: Design) -> str:
    used: list[Rule] = []
    sections = [[f"# Build Sheet: {design.name}"], _materials_section(design, used)]
    sections.append(_rules_section(used))
    return "\n\n".join("\n".join(section) for section in sections) + "\n"
