"""The leather's finish is the Design's: an oil and a water-resistant topcoat when it lists them,
and when it lists none the Build Sheet says the leather is left natural."""

from pathlib import Path

from tests.hat import hat
from tests.helpers import card_slot, render_build_sheet, section, step_blocks


def test_a_design_stating_no_finish_is_left_natural_and_says_so(tmp_path: Path) -> None:
    sheet = render_build_sheet(tmp_path, card_slot())

    assert "- Finish: none stated in the Design; the leather is left natural" in section(
        sheet, "Materials"
    )
    assert not [title for title, _ in step_blocks(sheet) if "topcoat" in title.lower()]


def test_a_stated_oil_and_topcoat_go_on_once_the_hat_is_assembled(tmp_path: Path) -> None:
    sheet = render_build_sheet(tmp_path, hat() + "finish: [oil, topcoat]\n")
    blocks = step_blocks(sheet)
    titles = [title for title, _ in blocks]
    step = dict(blocks)["Oil and topcoat"]

    assert "neatsfoot oil" in step
    assert "Resolene" in step and "water resistant" in step
    # Research 05 [H6]: don't oil until the hat is assembled; 01 §3: the topcoat goes on last.
    assert "sites.google.com/site/leatherlearn/Home/tophat" in step
    assert "buckleguy.com/buckleguy-blog/guide-to-fiebings-leather-care-products" in step
    assert titles.index("Finish the edges") < titles.index("Oil and topcoat")
    assert titles.index("Oil and topcoat") < titles.index("Fit the sweatband")
    materials = section(sheet, "Materials")
    assert "- Finish: neatsfoot oil, then Resolene topcoat" in materials


def test_a_topcoat_alone_goes_on_last_on_a_flat_item(tmp_path: Path) -> None:
    sheet = render_build_sheet(tmp_path, card_slot() + "finish: [topcoat]\n")
    titles = [title for title, _ in step_blocks(sheet)]

    # Only trying the cards in their Pockets comes after it.
    assert titles[-2:] == ["Topcoat", "Load the Pockets"]
