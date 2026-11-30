"""What the Build Sheet's steps tell the maker where a first build would otherwise guess."""

import re
from pathlib import Path

from tests.helpers import card_slot, render_build_sheet, section, step_blocks

ITEMS = Path(__file__).parent.parent / "items"


def item_steps(tmp_path: Path, item: str) -> dict[str, str]:
    (tmp_path / item).mkdir()
    design = (ITEMS / item / "design.yaml").read_text()
    return dict(step_blocks(render_build_sheet(tmp_path / item, design)))


def test_sheets_are_taped_together_only_when_the_pattern_is_tiled(tmp_path: Path) -> None:
    small = dict(step_blocks(render_build_sheet(tmp_path, card_slot())))["Print the Pattern"]
    # The hat's brim and band are wider than a sheet of either paper.
    hat = item_steps(tmp_path, "wide-brim-hat")["Print the Pattern"]

    assert "Tape" not in small
    assert "Tape the sheets of each tiled Piece together at the blue alignment crosses." in hat


def test_a_card_holder_ends_by_loading_each_pocket_and_saying_what_to_look_for(
    tmp_path: Path,
) -> None:
    steps = item_steps(tmp_path, "card-holder")
    fresh = item_steps(tmp_path, "card-holder-fresh")

    title, load = list(steps.items())[-1]
    assert title == "Load the Pockets"
    # Lowest first, as the stack is filled; the figures are the pocket-reach Check's.
    assert load.index("Pocket 'quick slot'") < load.index("Pocket 'main'")
    assert "Pocket 'quick slot' (quick:mouth, on the back face): slide in its 2 ID-1 cards" in load
    assert "stand 22.0 mm out of quick:mouth" in load
    assert "stand 10.0 mm out of front:mouth" in load
    assert "without forcing" in load
    assert "push the cards up through rear:window" in fresh["Load the Pockets"]


def test_a_card_holder_says_which_face_to_groove_and_glues_one_layer_at_a_time(
    tmp_path: Path,
) -> None:
    steps = item_steps(tmp_path, "card-holder")
    fresh = item_steps(tmp_path, "card-holder-fresh")

    assert (
        "Seam 'bottom': groove 3.20 mm in from the edge, on front's grain side."
        in steps["Mark the Stitch Lines"]
    )
    # front stops short of the rear's mouth, so those Seams' top layer is spine.
    assert (
        "Seam 'left upper': groove 3.20 mm in from the edge, on spine's grain side."
        in fresh["Mark the Stitch Lines"]
    )
    assert (
        "Glue one layer at a time, back to front: spine onto quick, then front onto spine"
        in steps["Glue the Seams"]
    )


def test_the_left_hand_note_says_which_way_up_each_pattern_piece_goes(tmp_path: Path) -> None:
    cut = item_steps(tmp_path, "card-holder")["Cut"]

    assert "lay quick's Pattern face up and every other Piece's face down" in cut
    assert "turn every Pattern Piece over" not in cut


def test_a_gap_says_where_the_stitching_stops_either_side_of_it(tmp_path: Path) -> None:
    mark = item_steps(tmp_path, "card-holder-fresh")["Mark the Stitch Lines"]

    # The Pocket table: 30.0 mm unstitched between the Seams; each Stitch Line is the
    # 3.20 mm offset clear of the window's cut edge.
    assert (
        "On rear, Seams 'bottom right' and 'bottom left' stop either side of rear:window, the "
        "Gap of Pocket 'quick slot': end their Stitch Lines 3.20 mm clear of its edge, "
        "30.0 mm apart, and leave rear:window unstitched." in mark
    )


def item_section(tmp_path: Path, item: str, heading: str) -> str:
    (tmp_path / f"{item} sheet").mkdir()
    design = (ITEMS / item / "design.yaml").read_text()
    return section(render_build_sheet(tmp_path / f"{item} sheet", design), heading)


def test_holes_spaced_off_the_pitch_are_punched_one_at_a_time(tmp_path: Path) -> None:
    punch = item_steps(tmp_path, "wide-brim-hat-fresh")["Punch the stitch holes"]
    tools = item_section(tmp_path, "wide-brim-hat-fresh", "Tools")

    # Round a closed curve each side's Stitch Line is longer or shorter than the other's, so
    # its holes are spaced off the 3.85 mm Pitch (the Design's header: crown Seam 3.93 / 3.78).
    spaced = re.search(r"band:top (\d\.\d\d) mm", punch)
    assert spaced and spaced[1] != "3.85"
    assert "Punch each hole at its prick on its own with the 1-prong iron" in punch
    assert "- Stitching iron, 1-prong, cutting 0.6-0.9 mm holes" in tools
    # No row keeps the Pitch, so no multi-prong iron is needed.
    assert "2-prong" not in tools and "2-prong" not in punch


def test_the_sweatband_row_shows_outside_and_the_sweatband_is_cut_on_the_bands_curve(
    tmp_path: Path,
) -> None:
    fit = item_steps(tmp_path, "wide-brim-hat")["Fit the sweatband"]
    materials = item_section(tmp_path, "wide-brim-hat", "Materials")

    assert "its stitches show on band's grain side, a ring round the outside of the crown" in fit
    # band leans in 12 mm over its 105.68 mm slant (the Design's header): over the 44 mm
    # sweatband its circumference falls by 2 pi x 44 x 12 / 105.68 = 31.4 mm.
    assert "its upper edge is 31.4 mm shorter than its lower" in fit
    assert "trace band:bottom" in fit
    assert "cut on band's curve" in materials


def test_the_crown_seams_clips_go_at_the_ticks_and_a_quarter_of_the_way_round(
    tmp_path: Path,
) -> None:
    steps = item_steps(tmp_path, "wide-brim-hat")
    sew = steps["Sew crown into band inside out"]

    # 129 holes on each side (Punch step): a quarter of the way round is 32 holes on.
    assert "129 on band:top" in sew
    assert (
        "Clip the BACK ticks together first, then the FRONT ticks, then each side 32 holes on "
        "from BACK" in sew
    )


def test_no_build_sheet_carries_an_unfilled_placeholder(tmp_path: Path) -> None:
    for item in sorted(path.name for path in ITEMS.iterdir()):
        for text in item_steps(tmp_path, item).values():
            assert "{" not in text and "}" not in text, text
