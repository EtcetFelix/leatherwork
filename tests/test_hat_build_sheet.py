"""A hat's Build Sheet leaves nothing to guess: which mark meets which, the sweatband, which
edges are finished when, the brim's shape, the hat size, and one hole count."""

import json
import re
from pathlib import Path

import pytest

from tests.hat import hat
from tests.helpers import (
    card_slot,
    render_build_sheet,
    run_cli,
    section,
    step_blocks,
    two_piece_seam,
)

ITEMS = Path(__file__).parent.parent / "items"


def steps_of(tmp_path: Path) -> dict[str, str]:
    return dict(step_blocks(render_build_sheet(tmp_path, hat())))


def test_the_build_sheet_says_which_mark_meets_which(tmp_path: Path) -> None:
    steps = steps_of(tmp_path)

    marking = steps["Transfer the Pattern's marks"]
    assert "BACK" in marking and "FRONT" in marking and "ringed" in marking
    assert "**Provisional**" in marking
    closing = steps["Close band into a ring"]
    assert "The two ends marked BACK meet" in closing
    crown = steps["Sew crown into band inside out"]
    assert "crown's BACK tick on Seam 'back'" in crown
    assert "its FRONT tick on the FRONT tick of band:top" in crown
    brim = steps["Join band to brim"]
    assert "brim's BACK tick on Seam 'back'" in brim
    assert "its FRONT tick on the FRONT tick of band:bottom" in brim
    assert "grain side up" in brim
    for step in (closing, crown, brim):
        assert "Start at the two ringed holes" in step


def scene_holes(design: Path, tmp_path: Path) -> dict[str, int]:
    """Stitch holes on each Piece in the scene the animation is rendered from."""
    assert run_cli("scene", design, "-o", tmp_path / "scene.json").code == 0
    pieces = json.loads((tmp_path / "scene.json").read_text())["pieces"]
    return {p["name"]: len(p["holes"]) for p in pieces}


def punched(sheet: str) -> tuple[int, dict[str, int]]:
    """The punch step's total, and its count for each Piece."""
    step = dict(step_blocks(sheet))["Punch the stitch holes"]
    line = re.search(r"- (\d+) holes in all: (.+?)\.", step)
    assert line, sheet
    each = {name: int(n) for name, n in re.findall(r"(\w+) (\d+)", line[2])}
    return int(line[1]), each


@pytest.mark.parametrize("item", ["wide-brim-hat", "wide-brim-hat-fresh"])
def test_a_hats_build_sheet_and_scene_count_the_same_holes(item: str, tmp_path: Path) -> None:
    design = ITEMS / item / "design.yaml"
    out_dir = tmp_path / "out"
    assert run_cli("render", design, "-o", out_dir).code == 0
    in_scene = scene_holes(design, tmp_path)

    total, each = punched((out_dir / "build-sheet.md").read_text())

    assert each == in_scene
    assert total == sum(in_scene.values())


def test_holes_shared_by_two_seams_are_punched_once_and_said_so(tmp_path: Path) -> None:
    sheet = render_build_sheet(tmp_path, hat())
    total, _ = punched(sheet)
    runs = [int(n) for n in re.findall(r"^\| \w+ \| (\d+) \|", section(sheet, "Stitching"), re.M)]

    # The band's four corner holes each end two Seams: the back Seam and the crown or brim Seam.
    assert sum(runs) - total == 4
    step = dict(step_blocks(sheet))["Punch the stitch holes"]
    assert "4 holes on band are shared by two Seams" in step
    assert "4 holes on band are shared by two Seams" in section(sheet, "Stitching")


def test_the_sweatband_step_gives_its_size_ends_holes_stitch_and_how_it_goes_in(
    tmp_path: Path,
) -> None:
    sheet = render_build_sheet(tmp_path, hat())
    step = dict(step_blocks(sheet))["Fit the sweatband"]

    # The test hat's opening is the research's 570.0 mm oval, at the middle of its 1.40 mm
    # band; a 3 oz (1.20 mm) sweatband's middle runs 0.70 + 0.60 mm inside it: 2 pi x 1.3 =
    # 8.2 mm shorter, 562 mm, cut 20 mm long to trim.
    assert "44 mm wide and 582 mm long" in step
    assert "562 mm round the inside of band" in step
    assert "plus 20 mm to trim" in step
    assert "the two ends butt on Seam 'back'" in step
    assert "grain side towards the head" in step
    # Sewn through the band's own row of brim-Seam holes, pricked through as it is sewn.
    brim_row = re.search(r"\| brim \| band:bottom, brim:opening \| .* \| (\d+) \|", sheet)
    assert brim_row
    assert f"Saddle stitch it to band through the {brim_row[1]} holes" in step
    assert "not punched flat" in step
    assert "scratch awl" in step
    assert re.search(r"\d+ mm of thread", step)
    assert step.count("**Provisional**") >= 2
    assert "hatalk.com/project/preparing-a-leather-sweatband" in step
    rules = section(sheet, "Rules used")
    assert "sweatband extra length, trimmed off at fitting: 20 mm (**Provisional Value**" in rules
    materials = section(sheet, "Materials")
    assert "- Sweatband, vegetable 3 oz, 44 mm wide, 582 mm long" in materials


def test_every_named_edge_is_finished_before_assembly_after_it_or_left_raw(
    tmp_path: Path,
) -> None:
    blocks = step_blocks(render_build_sheet(tmp_path, hat()))
    titles = [title for title, _ in blocks]
    steps = dict(blocks)

    # The crown Seam is sewn inside out and turned, so its two edges are finished flat first.
    before = steps["Finish band:top and crown:edge"]
    assert "bevel, sand and burnish" in before
    assert titles.index("Punch the stitch holes") < titles.index("Finish band:top and crown:edge")
    assert titles.index("Finish band:top and crown:edge") < titles.index("Close band into a ring")
    # The brim's rim is the only free edge; the glued butt edges stay raw.
    after = steps["Finish the edges"]
    assert "brim:rim: bevel, sand and burnish it." in after
    assert "Already finished: band:top, crown:edge." in after
    assert "Left raw: band:left, band:right, band:bottom, brim:opening" in after
    assert titles.index("Join band to brim") < titles.index("Finish the edges")
    named = {"brim:rim", "brim:opening", "band:top", "band:right", "band:bottom", "band:left"}
    for edge in named | {"crown:edge"}:
        assert edge in before + after, edge


def test_wet_forming_names_the_brims_shape_and_how_long_it_dries(tmp_path: Path) -> None:
    sheet = render_build_sheet(tmp_path, hat())
    blocks = step_blocks(sheet)
    titles = [title for title, _ in blocks]
    step = dict(blocks)["Wet-form brim"]

    assert "shape it flat" in step
    assert "weight brim flat all round" in step
    assert "for 3 days" in step
    # Research 05 [H18]: flatten a brim under weight; dry away from heat for a few days.
    assert "americanhatmakers.com/pages/hat-shaping" in step
    rules = section(sheet, "Rules used")
    assert "brim drying time after wet-forming: 3 days (**Provisional Value**" in rules
    assert "brim rim lift when wet-formed (0: formed flat): 0 mm (**Provisional Value**" in rules
    # Soaking would spoil a burnished rim, so the rim is finished once the brim has dried.
    assert titles.index("Wet-form brim") < titles.index("Finish the edges")
    assert titles[-1] == "Fit the sweatband"


def test_the_build_sheet_prints_the_head_it_fits_and_its_hat_size(tmp_path: Path) -> None:
    sheet = render_build_sheet(tmp_path, hat())
    fit = section(sheet, "Fit")

    # The test hat's opening is 570.0 mm round at the middle of its 1.40 mm band. The head
    # meets the inner face of the 1.20 mm sweatband: 2 pi x (0.70 + 1.20) = 11.9 mm less,
    # 558.1 mm. Research 05 R1: US size = cm / 8 = 6.98, size 7.
    assert "Head circumference: 558 mm (55.8 cm), US hat size 7 (" in fit
    assert "brim:opening is 570.0 mm round" in fit
    assert "11.9 mm" in fit
    rules = section(sheet, "Rules used")
    assert (
        "head circumference per US hat size: 8 cm (https://en.wikipedia.org/wiki/Hat_size)" in rules
    )
    assert "ease between the head and the sweatband: 0 mm (**Provisional Value**" in rules


def test_the_57_cm_hat_is_a_us_7_and_an_eighth(tmp_path: Path) -> None:
    out_dir = tmp_path / "out"
    assert run_cli("render", ITEMS / "wide-brim-hat" / "design.yaml", "-o", out_dir).code == 0

    # The Brief's head, and research 05 §3.1: a 57 cm head is US size 7 1/8.
    fit = section((out_dir / "build-sheet.md").read_text(), "Fit")
    assert "Head circumference: 570 mm (57.0 cm), US hat size 7 1/8 (" in fit


def test_an_item_with_no_head_opening_has_no_fit_section(tmp_path: Path) -> None:
    assert "## Fit" not in render_build_sheet(tmp_path, two_piece_seam())


def test_the_time_line_names_only_the_work_the_item_has(tmp_path: Path) -> None:
    (tmp_path / "hat").mkdir()
    (tmp_path / "slot").mkdir()
    hat_sheet = render_build_sheet(tmp_path / "hat", hat())
    slot_sheet = render_build_sheet(tmp_path / "slot", card_slot())

    hat_time = section(hat_sheet, "Difficulty and time")
    assert "Pocket" not in hat_time
    assert "the holes punched and stitched, and the sweatband sewn in." in hat_time
    assert "Pocket" not in section(hat_sheet, "Rules used")
    slot_time = section(slot_sheet, "Difficulty and time")
    assert "the holes punched and stitched, and the Pockets fitted." in slot_time
    assert "fitting time per Pocket" in section(slot_sheet, "Rules used")
