"""A hat's Build Sheet leaves nothing to guess: which mark meets which, the sweatband, which
edges are finished when, the brim's shape, the hat size, and one hole count."""

import json
import math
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


def test_the_rings_round_the_band_leave_its_corners_to_the_back_seam(tmp_path: Path) -> None:
    sheet = render_build_sheet(tmp_path, hat())
    total, _ = punched(sheet)
    runs = [int(n) for n in re.findall(r"^\| \w+ \| (\d+) \|", section(sheet, "Stitching"), re.M)]

    # The crown and brim Seams' holes stop short of where the band's ends meet, and the
    # sweatband has a row of its own: no hole ends two runs, so the runs' holes add up to
    # those punched.
    assert sum(runs) == total
    assert "shared by two Seams" not in sheet


def test_the_sweatband_step_gives_its_size_ends_holes_stitch_and_how_it_goes_in(
    tmp_path: Path,
) -> None:
    sheet = render_build_sheet(tmp_path, hat())
    step = dict(step_blocks(sheet))["Fit the sweatband"]

    # The test hat's opening is the research's 570.0 mm oval, at the middle of its 1.40 mm
    # band; a 3 oz (1.20 mm) sweatband's middle runs 0.70 + 0.80 (backing strip) + 0.60 mm
    # inside it: 2 pi x 2.1 = 13.2 mm shorter, 557 mm, cut 20 mm long to trim.
    assert "until the lower one is 577 mm long" in step
    assert "557 mm round the inside of band" in step
    assert "plus 20 mm to trim" in step
    assert "the two ends butt on Seam 'back'" in step
    assert "grain side towards the head" in step
    # Sewn through a row of its own on the band, punched flat with the rest.
    own_row = re.search(r"^\| sweatband \| (\d+) \|", section(sheet, "Stitching"), re.M)
    assert own_row
    assert f"its own row of {own_row[1]} holes" in step
    assert "scratch awl" in step
    assert re.search(r"\d+ mm of thread", step)
    assert step.count("**Provisional**") >= 2
    assert "hatalk.com/project/preparing-a-leather-sweatband" in step
    rules = section(sheet, "Rules used")
    assert "sweatband extra length, trimmed off at fitting: 20 mm (**Provisional Value**" in rules
    materials = section(sheet, "Materials")
    assert "- Sweatband, vegetable 3 oz, 44 mm wide, 577 mm long" in materials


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
    # meets the inner face of the 1.20 mm sweatband over the 0.80 mm backing strip:
    # 2 pi x (0.70 + 0.80 + 1.20) = 17.0 mm less, 553.0 mm. Research 05 R1: US size = cm / 8
    # = 6.91, size 6 7/8.
    assert "Head circumference: 553 mm (55.3 cm), US hat size 6 7/8 (" in fit
    assert "brim:opening is 570.0 mm round" in fit
    assert "17.0 mm" in fit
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


def test_every_stitch_hole_is_pricked_through_the_taped_pattern_then_punched(
    tmp_path: Path,
) -> None:
    steps = steps_of(tmp_path)

    marking = steps["Transfer the Pattern's marks"]
    assert "Tape its Pattern to each Piece" in marking
    assert "prick through the paper at every stitch hole" in marking
    assert "**Provisional**" in marking
    assert "at the holes pricked from the Pattern" in steps["Punch the stitch holes"]


def test_the_brim_is_soaked_alone_runs_are_tied_off_and_the_crown_seam_held_by_clips(
    tmp_path: Path,
) -> None:
    sheet = render_build_sheet(tmp_path, hat())
    steps = dict(step_blocks(sheet))

    # Research 05 [H18]: dampen only the area being reshaped, because soaking can stain.
    forming = steps["Wet-form brim"]
    assert "soak only brim" in forming
    assert "keep band and crown out of the water" in forming
    for title in ("Close band into a ring", "Sew crown into band inside out", "Join band to brim"):
        assert "tie off" in steps[title], title
    crown = steps["Sew crown into band inside out"]
    assert "binder clips" in crown
    assert crown.count("**Provisional**") >= 2
    assert "- Binder clips" in section(sheet, "Tools")


def test_the_backing_strips_thickness_is_stated_fitted_for_and_drawn(tmp_path: Path) -> None:
    sheet = render_build_sheet(tmp_path, hat())

    stated = re.search(r"- Backing strip, suede, ([\d.]+) mm thick, 12.7 mm wide", sheet)
    assert stated, section(sheet, "Materials")
    assert "backing strip thickness: 0.8 mm (**Provisional Value**" in section(sheet, "Rules used")
    # The brim's strip lies inside the head opening under the sweatband's lower edge, so the
    # head meets it: 2 pi x (0.70 half band + 0.80 strip + 1.20 sweatband) = 17.0 mm.
    fit = section(sheet, "Fit")
    assert "0.80 mm backing strip" in fit
    assert "17.0 mm" in fit
    # A straight strip follows the oval join in short lengths laid end to end.
    join = dict(step_blocks(sheet))["Join band to brim"]
    lengths = re.search(r"cut its backing strip into (\d+) lengths of at most (\d+) mm", join)
    assert lengths, join
    brim_line = re.search(
        r"\| brim \| band:bottom, brim:opening \| [\d.]+ mm \| ([\d.]+) mm", sheet
    )
    assert brim_line
    assert int(lengths[1]) == math.ceil(float(brim_line[1]) / int(lengths[2]))
    assert "backing strip length, cut to follow a curved join" in section(sheet, "Rules used")

    assert run_cli("scene", tmp_path / "design.yaml", "-o", tmp_path / "scene.json").code == 0
    supplies = json.loads((tmp_path / "scene.json").read_text())["supplies"]
    strips = [s["thickness"] for s in supplies if s["name"].endswith("backing strip")]
    assert strips == [float(stated[1])] * 2


def test_the_crown_seam_says_when_the_band_turns_how_the_edges_meet_and_which_face_is_sewn(
    tmp_path: Path,
) -> None:
    crown = steps_of(tmp_path)["Sew crown into band inside out"]

    turn = crown.index("Turn band inside out, grain side in")
    assert turn < crown.index("Set crown into")
    assert "band:top and crown:edge meet edge to edge at a right angle" in crown
    assert "not glued and has no backing strip" in crown
    assert "Work from the flesh side" in crown


def test_the_brim_joins_backing_strip_is_folded_into_an_l_inside_the_crown(
    tmp_path: Path,
) -> None:
    join = steps_of(tmp_path)["Join band to brim"]

    # Half of 12.7 mm each way: up the band's flesh side and out under the brim's.
    assert "Fold each length of backing strip lengthwise into an L, 6.35 mm each way" in join
    assert "one half up band's flesh side inside the crown" in join
    assert "the other out under brim's flesh side" in join
    assert "Work from the grain side" in join


def test_the_sweatband_has_its_own_row_above_the_backing_strip(tmp_path: Path) -> None:
    sheet = render_build_sheet(tmp_path, hat())
    step = dict(step_blocks(sheet))["Fit the sweatband"]

    # Its row lies a Stitch Line offset (3.20 mm) above the strip's 6.35 mm upright half, so it
    # passes through the band and the sweatband only, never through the brim Seam's holes.
    assert "9.55 mm up from band:bottom" in step
    assert "through two layers: band and the sweatband" in step
    punch = dict(step_blocks(sheet))["Punch the stitch holes"]
    assert re.search(r"Sweatband row on band: \d+ holes\.", punch)


def test_a_hat_says_it_has_no_hat_band(tmp_path: Path) -> None:
    materials = section(render_build_sheet(tmp_path, hat()), "Materials")

    assert "- Hat band: none; it is optional trim round the crown's base" in materials


def test_the_band_is_dampened_to_a_stated_state_and_rested_a_stated_time(tmp_path: Path) -> None:
    sheet = render_build_sheet(tmp_path, hat())
    crown = dict(step_blocks(sheet))["Sew crown into band inside out"]

    assert "wipe its flesh side with a wet sponge until the grain side darkens evenly" in crown
    rest = re.search(r"leave it (\d+) min in a plastic bag", crown)
    assert rest, crown
    assert (
        f"rest after dampening a band before it is sewn and turned: {rest[1]} min "
        "(**Provisional Value**"
    ) in section(sheet, "Rules used")


def test_the_brim_join_is_a_tee_seam_saying_what_touches_what_where_cement_goes_and_the_stitch_path(
    tmp_path: Path,
) -> None:
    sheet = render_build_sheet(tmp_path, hat())
    join = dict(step_blocks(sheet))["Join band to brim"]

    assert "a Tee Seam, not edge to edge" in join
    assert "brim:opening's cut edge touches band's grain face all round" in join
    assert "contact cement on brim:opening's cut edge and on the band's grain face it meets" in join
    assert "Each stitch circles the join" in join
    assert "through band and the strip's upright half" in join
    assert "through brim and the strip's flat half" in join
    stitching = section(sheet, "Stitching")
    assert "Seam 'brim' is a Tee Seam: brim:opening's edge meets band's grain face" in stitching
