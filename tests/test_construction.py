import tempfile
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from tests.helpers import (
    card_slot,
    rectangle_design,
    render_build_sheet,
    section,
    step_blocks,
)

QUICK_SLOT = (
    "  - name: quick slot\n"
    "    opening: {piece: front, edge: top}\n"
    "    seams: [left, bottom, right]\n"
    "    contents: {type: id-1-card, count: 2}\n"
)


def test_tools_name_the_stitching_iron_by_the_items_pitch(tmp_path: Path) -> None:
    tools = section(render_build_sheet(tmp_path, card_slot()), "Tools")

    assert (
        "- Stitching irons, 3.38 mm Pitch (7.5 SPI), cutting 0.9-1.2 mm holes: a 2-prong and a "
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
        "Finish the hidden edges",
        "Glue the Seams",
        "Mark the Stitch Lines",
        "Punch the stitch holes",
        "Saddle stitch",
        "Finish the edges",
        "Load the Pockets",
    ]


def test_every_seam_is_glued_marked_punched_and_stitched(tmp_path: Path) -> None:
    blocks = dict(step_blocks(render_build_sheet(tmp_path, card_slot())))

    # Two 3 oz veg layers stack 2.4 mm, so the Stitch Line is 3.20 mm in (the minimum).
    assert (
        "Seam 'left' (front:left, back:left): lay the edges flush, one on another, and glue "
        "3.20 mm in from the edge; it closes "
        "Pocket 'quick slot', so keep glue out of it." in blocks["Glue the Seams"]
    )
    assert "Seam 'left': groove 3.20 mm in from the edge." in blocks["Mark the Stitch Lines"]
    assert "Seams left, bottom, right: 61 holes in one run" in blocks["Punch the stitch holes"]
    assert "Seams left, bottom, right: one run," in blocks["Saddle stitch"]
    assert ": 1003 mm of thread." in blocks["Saddle stitch"]
    for seam in ("left", "bottom", "right"):
        for title in ("Glue the Seams", "Mark the Stitch Lines"):
            assert f"Seam '{seam}'" in blocks[title]


def test_a_pocket_opening_is_finished_before_gluing_and_skipped_at_the_end(
    tmp_path: Path,
) -> None:
    blocks = dict(step_blocks(render_build_sheet(tmp_path, card_slot())))

    assert (
        "front:top (opening of Pocket 'quick slot'): bevel, sand and burnish it now"
        in (blocks["Finish the hidden edges"])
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
    ) in blocks["Finish the hidden edges"]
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
    assert "(**Provisional**" in dict(blocks)["Finish the hidden edges"]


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


def test_hole_size_is_sized_to_each_thread_in_the_band(tmp_path: Path) -> None:
    # 2 x 3 oz = 2.4 mm stack: 0.6-0.8 mm thread, each 2/3 of its hole: 0.9 and 1.2 mm holes.
    sheet = render_build_sheet(tmp_path, card_slot())
    punch = dict(step_blocks(sheet))["Punch the stitch holes"]

    assert (
        "Holes are 1.5x the thread's diameter: 0.9 mm for 0.6 mm thread, 1.2 mm for 0.8 mm "
        "thread; with a round punch or another iron, use the size for your thread." in punch
    )
    assert "- hole size per thread diameter: 1.5 x (https://leatherworker.net/forum/" in (
        section(sheet, "Rules used")
    )


def test_hole_size_follows_the_thread_band(tmp_path: Path) -> None:
    thin = card_slot().replace("weight_oz: 3", "weight_oz: 2")  # 1.6 mm stack: 0.4-0.6 mm
    tools = section(render_build_sheet(tmp_path, thin), "Tools")

    assert "Pitch (7.5 SPI), cutting 0.6-0.9 mm holes:" in tools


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


def notched_slot(depth: float, back_depth: float = 0) -> str:
    """A front over a back, back to front in the Layer Order, with a notch `depth` deep cut up
    into the front's bottom edge between x = 36.82 and 59.8, declared as the Pocket's Gap. The
    back's bottom is straight, or notched in the same place `back_depth` deep. Each bottom Seam
    stops 3.2 mm short of the notch, a whole number of 3.38 mm Pitches from its corner hole."""

    def bottom(notch: float, named: bool) -> str:
        if not notch:
            return (
                "        - {type: line, to: [63, 60], edge: b0}\n"
                "        - {type: line, to: [33.62, 60]}\n"
            )
        names = [f", edge: n{i}" if named else "" for i in range(3)]
        return (
            "        - {type: line, to: [59.8, 60], edge: b0}\n"
            f"        - {{type: line, to: [59.8, {60 - notch}]{names[0]}}}\n"
            f"        - {{type: line, to: [36.82, {60 - notch}]{names[1]}}}\n"
            f"        - {{type: line, to: [36.82, 60]{names[2]}}}\n"
        )

    panels = "".join(
        f"  - name: {name}\n    outline:\n      start: [0, 0]\n      segments:\n"
        "        - {type: line, to: [100, 0], edge: top}\n"
        "        - {type: line, to: [100, 60], edge: right}\n"
        f"{bottom(notch, named)}"
        "        - {type: line, to: [0, 60], edge: b2}\n"
        "        - {type: line, to: [0, 0], edge: left}\n"
        for name, notch, named in (("front", depth, True), ("back", back_depth, False))
    )
    seams = "".join(
        f"    - name: {side}\n"
        f"      edges: [{{piece: front, edge: {side}}}, {{piece: back, edge: {side}}}]\n"
        for side in ("right", "b0", "b2", "left")
    )
    return (
        "name: notched slot\n"
        "material: {tannage: vegetable, weight_oz: 3, temper: firm}\n"
        "layer_order: [back, front]\n"
        f"pieces:\n{panels}stitching:\n  pitch: 3.38\n  seams:\n{seams}pockets:\n"
        "  - name: quick slot\n"
        "    opening: {piece: front, edge: top}\n"
        "    seams: [right, b0, b2, left]\n"
        "    contents: {type: id-1-card, count: 2}\n"
        "    gaps: [n1]\n"
    )


def test_an_unstitched_edge_a_neighbouring_layer_covers_is_finished_before_gluing(
    tmp_path: Path,
) -> None:
    blocks = dict(step_blocks(render_build_sheet(tmp_path, notched_slot(depth=12))))

    # The notch is cut into the front only, so its three edges lie on the back's face.
    assert (
        "front:n0, front:n1, front:n2 (covered by back once the layers are glued): bevel, sand "
        "and burnish them now; once glued they are hard to reach."
        in blocks["Finish the hidden edges"]
    )
    assert (
        "Already finished: front:top, front:n0, front:n1, front:n2." in blocks["Finish the edges"]
    )


@settings(max_examples=20, deadline=None)
@given(data=st.data())
def test_an_unstitched_edge_is_finished_early_only_where_a_layer_covers_it(
    data: st.DataObject,
) -> None:
    depth = data.draw(st.integers(500, 3000).map(lambda n: n / 100))
    # The back's notch is as deep as the front's (their edges flush, finished together at the
    # end) or at least 1 mm shallower (the back's face lies behind the front's notch).
    shallower = data.draw(
        st.one_of(st.just(0.0), st.integers(100, int(depth * 100) - 100).map(lambda n: n / 100))
    )
    with tempfile.TemporaryDirectory() as tmp:
        sheet = render_build_sheet(Path(tmp), notched_slot(depth, round(depth - shallower, 2)))
    blocks = dict(step_blocks(sheet))

    notch = "front:n0, front:n1, front:n2"
    early = f"{notch} (covered by back" in blocks["Finish the hidden edges"]
    assert early == (shallower > 0)
    assert (notch in blocks["Finish the edges"]) == early
