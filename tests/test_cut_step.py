"""The Cut step says how each Piece lies on the hide and how its inside curves are cut."""

from pathlib import Path

from tests.helpers import render_build_sheet, section, step_blocks

ITEMS = Path(__file__).parent.parent / "items"


def cut_step(tmp_path: Path, item: str) -> tuple[str, str]:
    sheet = render_build_sheet(tmp_path, (ITEMS / item / "design.yaml").read_text())
    return dict(step_blocks(sheet))["Cut"], section(sheet, "Tools")


def test_the_cut_step_says_which_way_the_grain_arrow_lies_and_why(tmp_path: Path) -> None:
    step, _ = cut_step(tmp_path, "card-holder")

    assert "grain arrow along the hide's backbone" in step
    assert "stretches least" in step
    # Research 01 §1.5 leaves the grain-direction rule UNVERIFIED.
    assert "backbone" in step.split("**Provisional**")[0]


def test_an_inside_curve_is_punched_or_cut_freehand(tmp_path: Path) -> None:
    step, tools = cut_step(tmp_path, "card-holder-fresh")

    # The thumb window is an 11.8 mm arc curving into the rear: no steel rule follows it.
    assert "rear:window (11.8 mm radius: a round punch 23.6 mm across)" in step
    assert "knife's point" in step
    assert "- Round punches" in tools


def test_a_cutout_is_an_inside_curve_too(tmp_path: Path) -> None:
    step, _ = cut_step(tmp_path, "wide-brim-hat")

    assert "brim:opening (73.7 to 117.1 mm radius)" in step
