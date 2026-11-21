from pathlib import Path

from tests.helpers import rectangle_design, run_cli, write_design
from tests.test_pockets import card_slot

QUICK_SLOT = (
    "  - name: quick slot\n"
    "    opening: {piece: front, edge: top}\n"
    "    seams: [left, bottom, right]\n"
    "    contents: {type: id-1-card, count: 2}\n"
)


def render_build_sheet(tmp_path: Path, design_text: str) -> str:
    out_dir = tmp_path / "out"
    result = run_cli("render", write_design(tmp_path, design_text), "-o", out_dir)
    assert result.code == 0, result.err
    return (out_dir / "build-sheet.md").read_text()


def section(sheet: str, heading: str) -> str:
    return sheet.split(f"## {heading}\n", 1)[1].split("\n## ", 1)[0]


def step_blocks(sheet: str) -> list[tuple[str, str]]:
    """(title, heading line plus its actions) for each numbered step, in order."""
    blocks: list[tuple[str, str]] = []
    for line in section(sheet, "Steps").splitlines():
        if line[:1].isdigit():
            blocks.append((line.split("**")[1], line + "\n"))
        elif line.startswith("   - "):
            title, text = blocks[-1]
            blocks[-1] = (title, text + line + "\n")
    return blocks


def test_tools_name_the_stitching_iron_by_the_items_pitch(tmp_path: Path) -> None:
    tools = section(render_build_sheet(tmp_path, card_slot()), "Tools")

    assert (
        "- Stitching irons, 3.38 mm Pitch (7.5 SPI), cutting 1.2 mm holes: a 2-prong and a "
        "4- or 6-prong" in tools
    )
    assert "- Contact cement" in tools


def test_an_item_without_seams_needs_no_stitching_or_gluing_tools(tmp_path: Path) -> None:
    tools = section(render_build_sheet(tmp_path, rectangle_design(100, 60)), "Tools")

    assert "- Utility or round knife" in tools
    for absent in ("Stitching irons", "Contact cement", "needles", "Stitch groover"):
        assert absent not in tools


def test_steps_follow_the_canonical_order_and_glue_before_punching(tmp_path: Path) -> None:
    titles = [title for title, _ in step_blocks(render_build_sheet(tmp_path, card_slot()))]

    assert titles == [
        "Print the Pattern",
        "Cut",
        "Finish the Pocket openings",
        "Glue the Seams",
        "Mark the Stitch Lines",
        "Punch the stitch holes",
        "Saddle stitch",
        "Finish the edges",
    ]


def test_every_seam_is_glued_marked_punched_and_stitched(tmp_path: Path) -> None:
    blocks = dict(step_blocks(render_build_sheet(tmp_path, card_slot())))

    # Two 3 oz veg layers stack 2.4 mm, so the Stitch Line is 3.20 mm in (the minimum).
    assert (
        "Seam 'left' (front:left, back:left): glue 3.20 mm in from the edge; it closes "
        "Pocket 'quick slot', so keep glue out of it." in blocks["Glue the Seams"]
    )
    assert "Seam 'left': groove 3.20 mm in from the edge." in blocks["Mark the Stitch Lines"]
    assert "Seams left, bottom, right: 61 holes in one run" in blocks["Punch the stitch holes"]
    assert "Seams left, bottom, right: 1003 mm of thread" in blocks["Saddle stitch"]
    for seam in ("left", "bottom", "right"):
        for title in ("Glue the Seams", "Mark the Stitch Lines"):
            assert f"Seam '{seam}'" in blocks[title]


def test_a_pocket_opening_is_finished_before_gluing_and_skipped_at_the_end(
    tmp_path: Path,
) -> None:
    blocks = dict(step_blocks(render_build_sheet(tmp_path, card_slot())))

    assert (
        "front:top (opening of Pocket 'quick slot'): bevel, sand and burnish it now"
        in (blocks["Finish the Pocket openings"])
    )
    assert "Already finished: front:top." in blocks["Finish the edges"]


def test_unstitched_edges_running_on_from_a_stepped_opening_are_finished_with_it(
    tmp_path: Path,
) -> None:
    # The top steps down: shoulder, step, then the opening edge, all left unstitched. The back
    # is cut alike so the side Seams' edges stay the same length.
    stepped = (
        card_slot().replace(
            "        - {type: line, to: [100, 0], edge: top}\n",
            "        - {type: line, to: [40, 0], edge: shoulder}\n"
            "        - {type: line, to: [50, 2], edge: step}\n"
            "        - {type: line, to: [100, 2], edge: top}\n",
            2,
        )
        + "    reveal: 10\n"
    )
    blocks = dict(step_blocks(render_build_sheet(tmp_path, stepped)))

    assert (
        "front:shoulder, front:step, front:top (opening of Pocket 'quick slot'): "
        "bevel, sand and burnish them now"
    ) in blocks["Finish the Pocket openings"]
    assert "Already finished: front:shoulder, front:step, front:top." in blocks["Finish the edges"]


def test_an_item_without_seams_or_pockets_is_cut_and_edge_finished_only(tmp_path: Path) -> None:
    sheet = render_build_sheet(tmp_path, rectangle_design(100, 60))

    assert [title for title, _ in step_blocks(sheet)] == [
        "Print the Pattern",
        "Cut",
        "Finish the edges",
    ]


def test_steps_cite_their_source_or_are_flagged_provisional(tmp_path: Path) -> None:
    blocks = step_blocks(render_build_sheet(tmp_path, card_slot()))

    for title, text in blocks:
        heading = text.splitlines()[0]
        assert "(https://" in heading or "(**Provisional**: order not sourced" in heading, title
    assert "(**Provisional**" in dict(blocks)["Finish the Pocket openings"]


def test_thread_and_needles_are_sized_by_the_stitched_thickness(tmp_path: Path) -> None:
    thin = card_slot().replace("weight_oz: 3", "weight_oz: 2")  # 2 x 0.8 mm = 1.6 mm
    tools = section(render_build_sheet(tmp_path, thin), "Tools")

    assert "- Thread, 0.4-0.6 mm" in tools
    assert "- Harness needles x2, size 2-4" in tools


def test_thread_for_a_thick_stack_is_one_millimetre_or_heavier(tmp_path: Path) -> None:
    # A 5 mm reveal keeps the pocket deep enough inside the wider Stitch Lines.
    slot = card_slot(pocket=QUICK_SLOT + "    reveal: 5\n")
    thick = slot.replace("weight_oz: 3", "weight_oz: 6")  # 2 x 2.4 mm = 4.8 mm
    sheet = render_build_sheet(tmp_path, thick)

    assert "- Thread, 1.0 mm or heavier" in section(sheet, "Tools")
    assert "above which 1.0 mm or heavier thread suits: 4 mm (https://tandyleather.com" in (
        section(sheet, "Rules used")
    )


def test_chrome_tan_edges_are_painted_not_burnished(tmp_path: Path) -> None:
    chrome = card_slot().replace("tannage: vegetable", "tannage: chrome")
    sheet = render_build_sheet(tmp_path, chrome)
    blocks = dict(step_blocks(sheet))

    assert (
        "front, back: trim the edges flush, then sand and paint them."
        in (blocks["Finish the edges"])
    )
    assert "Edge_Finishing_Chrome" in blocks["Finish the edges"].splitlines()[0]
    assert "- Edge paint" in section(sheet, "Tools")
    assert "Slicker" not in section(sheet, "Tools")


def test_every_provisional_value_used_is_still_flagged(tmp_path: Path) -> None:
    rules = section(render_build_sheet(tmp_path, card_slot()), "Rules used")

    for name in (
        "cutting waste allowance",
        "stitch hole spacing allowed off the Pitch",
        "Pocket Clearance across the opening",
        "Pocket Clearance below the contents",
        "Pocket width taken up per mm",
    ):
        line = next(line for line in rules.splitlines() if name in line)
        assert line.endswith("(**Provisional Value**: verify on a Mock-up)"), line


def test_without_a_material_the_thread_is_left_for_the_maker_to_size(tmp_path: Path) -> None:
    unknown = card_slot().replace(
        "material: {tannage: vegetable, weight_oz: 3, temper: firm}\n", ""
    )
    tools = section(render_build_sheet(tmp_path, unknown), "Tools")

    assert "- Thread (set the material to size it)" in tools
    assert "- Harness needles x2\n" in tools


def test_hole_size_is_one_and_a_half_times_the_thickest_thread(tmp_path: Path) -> None:
    # 2 x 3 oz = 2.4 mm stack: 0.6-0.8 mm thread, so the 0.8 mm thread is 2/3 of a 1.2 mm hole.
    sheet = render_build_sheet(tmp_path, card_slot())
    punch = dict(step_blocks(sheet))["Punch the stitch holes"]

    assert (
        "Holes are 1.2 mm across, 1.5x the 0.8 mm thread; with a round punch or another "
        "iron, use 1.2 mm." in punch
    )
    assert "- hole size per thread diameter: 1.5 x (https://leatherworker.net/forum/" in (
        section(sheet, "Rules used")
    )


def test_hole_size_follows_the_thread_band(tmp_path: Path) -> None:
    thin = card_slot().replace("weight_oz: 3", "weight_oz: 2")  # 1.6 mm stack: 0.4-0.6 mm
    tools = section(render_build_sheet(tmp_path, thin), "Tools")

    assert "Pitch (7.5 SPI), cutting 0.9 mm holes:" in tools


def test_without_a_material_the_hole_size_is_given_relative_to_the_thread(
    tmp_path: Path,
) -> None:
    unknown = card_slot().replace(
        "material: {tannage: vegetable, weight_oz: 3, temper: firm}\n", ""
    )
    sheet = render_build_sheet(tmp_path, unknown)

    assert "- Stitching irons, 3.38 mm Pitch (7.5 SPI): a 2-prong" in section(sheet, "Tools")
    assert (
        "Holes are 1.5x the thread's diameter."
        in (dict(step_blocks(sheet))["Punch the stitch holes"])
    )
