import re
import tempfile
from pathlib import Path

from hypothesis import given
from hypothesis import strategies as st

from leatherwork.renderers.build_sheet import CM2_PER_FT2
from leatherwork.rules import CUTTING_WASTE
from tests.hat import hat
from tests.helpers import (
    GeneratedOutline,
    card_slot,
    outlines,
    rectangle_design,
    render_build_sheet,
    run_cli,
    section,
    write_design,
)

WASTE = 1 + CUTTING_WASTE.value / 100
VEG_3OZ_FIRM = "material: {tannage: vegetable, weight_oz: 3, temper: firm}\n"


def test_build_sheet_lists_item_leather_with_thickness_and_area(tmp_path: Path) -> None:
    sheet = render_build_sheet(tmp_path, VEG_3OZ_FIRM + rectangle_design(100, 60))

    assert (
        "| vegetable | 3 oz (1.20 mm) | firm | front | 60.0 cm² (0.06 ft²) | 69.0 cm² (0.07 ft²) |"
        in sheet
    )


def test_piece_override_replaces_item_material_and_others_inherit(tmp_path: Path) -> None:
    design = VEG_3OZ_FIRM + rectangle_design(100, 60, name="outer")
    for name in ("pocket a", "pocket b"):
        design += f"""\
  - name: {name}
    material: {{tannage: chrome, weight_oz: 1.5, temper: soft}}
    outline:
      start: [0, 0]
      segments:
        - {{type: line, to: [90, 0]}}
        - {{type: line, to: [90, 50]}}
        - {{type: line, to: [0, 50]}}
        - {{type: line, to: [0, 0]}}
"""

    sheet = render_build_sheet(tmp_path, design)

    assert (
        "| vegetable | 3 oz (1.20 mm) | firm | outer | 60.0 cm² (0.06 ft²) | 69.0 cm² (0.07 ft²) |"
        in sheet
    )
    assert (
        "| chrome | 1.5 oz (0.60 mm) | soft | pocket a, pocket b "
        "| 90.0 cm² (0.10 ft²) | 103.5 cm² (0.11 ft²) |" in sheet
    )


@given(weight=st.integers(min_value=1, max_value=16))
def test_weight_in_oz_converts_to_nominal_thickness(weight: int) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        design = f"material: {{tannage: vegetable, weight_oz: {weight}, temper: firm}}\n"
        sheet = render_build_sheet(Path(tmp), design + rectangle_design(10, 10))

        assert f"| {weight} oz ({weight * 4 / 10:.2f} mm) |" in sheet


def test_build_sheet_cites_sourced_rules_and_flags_provisional_values(tmp_path: Path) -> None:
    sheet = render_build_sheet(tmp_path, VEG_3OZ_FIRM + rectangle_design(100, 60))

    rules = sheet.split("## Rules used", 1)[1]
    assert "0.4 mm/oz (https://weaverleathersupply.com/pages/leather-thickness)" in rules
    assert "cutting waste allowance on net Piece area: 15 % (**Provisional Value**" in rules


def test_piece_without_any_material_is_listed_as_unspecified(tmp_path: Path) -> None:
    sheet = render_build_sheet(tmp_path, rectangle_design(100, 60))

    assert (
        "| unspecified | unspecified | unspecified | front "
        "| 60.0 cm² (0.06 ft²) | 69.0 cm² (0.07 ft²) |" in sheet
    )


def test_material_with_non_positive_weight_is_an_invalid_design(tmp_path: Path) -> None:
    design = "material: {tannage: vegetable, weight_oz: 0, temper: firm}\n"

    result = run_cli("check", write_design(tmp_path, design + rectangle_design(10, 10)))

    assert result.code == 2
    assert "material.weight_oz" in result.err


@given(
    width=st.integers(min_value=10, max_value=150),
    height=st.integers(min_value=10, max_value=150),
    quantity=st.integers(min_value=1, max_value=6),
)
def test_leather_area_counts_every_copy_of_a_piece(width: int, height: int, quantity: int) -> None:
    design = rectangle_design(width, height).replace(
        "    outline:\n", f"    quantity: {quantity}\n    outline:\n", 1
    )
    with tempfile.TemporaryDirectory() as tmp:
        sheet = render_build_sheet(Path(tmp), design)

    net_cm2 = width * height * quantity / 100
    pieces = "front" if quantity == 1 else f"front x{quantity}"
    assert f"| {pieces} | {net_cm2:.1f} cm² " in sheet
    assert f"| {net_cm2 * WASTE:.1f} cm² " in sheet


AREA = re.compile(r"\| ([\d.]+) cm² \(([\d.]+) ft²\) \| ([\d.]+) cm² \(([\d.]+) ft²\) \|")


@given(outline=outlines(), quantity=st.integers(min_value=1, max_value=6))
def test_leather_area_in_square_feet_agrees_with_square_centimetres(
    outline: GeneratedOutline, quantity: int
) -> None:
    design = outline.design.replace(
        "    outline:\n", f"    quantity: {quantity}\n    outline:\n", 1
    )
    with tempfile.TemporaryDirectory() as tmp:
        sheet = render_build_sheet(Path(tmp), design)

    match = AREA.search(sheet)
    assert match, sheet
    net_cm2, net_ft2, waste_cm2, waste_ft2 = (float(v) for v in match.groups())
    # Each figure is rounded on its own: cm² to 0.1, ft² to 0.01.
    cm2_rounding, ft2_rounding = 0.05 + 1e-9, 0.005 + 1e-9
    assert abs(waste_cm2 - net_cm2 * WASTE) <= cm2_rounding * (1 + WASTE)
    for cm2, ft2 in ((net_cm2, net_ft2), (waste_cm2, waste_ft2)):
        assert abs(ft2 - cm2 / CM2_PER_FT2) <= ft2_rounding + cm2_rounding / CM2_PER_FT2


def test_materials_name_the_thread_and_leave_its_colour_to_the_maker(tmp_path: Path) -> None:
    (tmp_path / "slot").mkdir()
    (tmp_path / "hat").mkdir()
    slot = section(render_build_sheet(tmp_path / "slot", card_slot()), "Materials")
    hat_sheet = section(render_build_sheet(tmp_path / "hat", hat()), "Materials")

    # Research 01 §2.4 [S7]: Ritza 25 "Tiger" braided polyester comes in 0.6 and 0.8 mm; Fil au
    # Chinois Lin Cable linen in 0.43-0.77 mm, which covers the hat's 0.4-0.6 mm.
    assert "- Thread: pre-waxed braided polyester (Ritza 25 'Tiger'), 0.6-0.8 mm" in slot
    assert "- Thread: waxed linen (Fil au Chinois Lin Cable), 0.4-0.6 mm" in hat_sheet
    for materials in (slot, hat_sheet):
        assert "colour is the maker's choice; the Design states none" in materials
        assert "ianatkinson.net/leather/learn/leatherguide.htm" in materials
