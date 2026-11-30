"""A stacked Item's Build Sheet says how its Pieces lie: the Layer Order, which Piece is the
front face, how they register, and which face is punched and stitched from."""

import tempfile
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from tests.helpers import panel, render_build_sheet, step_blocks

NAMES = ("back", "lining", "middle", "pocket", "quick", "front", "outer")


def stack(order: list[str]) -> str:
    edges = ", ".join(f"{{piece: {name}, edge: left}}" for name in order)
    return (
        "name: stack\n"
        "material: {tannage: vegetable, weight_oz: 2, temper: firm}\n"
        f"layer_order: [{', '.join(order)}]\n"
        f"pieces:\n{''.join(panel(name, 100, 60) for name in sorted(order))}"
        f"stitching:\n  pitch: 3\n  seams:\n    - name: side\n      edges: [{edges}]\n"
    )


@settings(max_examples=15, deadline=None)
@given(order=st.lists(st.sampled_from(NAMES), min_size=2, max_size=3, unique=True))
def test_the_glue_step_states_the_layer_order_and_the_front_face(order: list[str]) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        glue = dict(step_blocks(render_build_sheet(Path(tmp), stack(order))))["Glue the Seams"]

    stated = glue.split("Layer Order, back to front: ", 1)[1].split(".", 1)[0]
    assert stated.split(", ") == order
    assert f"so {order[-1]} is the front face" in glue
    assert f"{order[0]}'s grain side faces out at the back" in glue


def test_each_stacked_seam_registers_its_edges_flush(tmp_path: Path) -> None:
    glue = dict(step_blocks(render_build_sheet(tmp_path, stack(["back", "front"]))))[
        "Glue the Seams"
    ]

    assert (
        "Seam 'side' (back:left, front:left): lay the edges flush, one on another, and glue "
        "3.20 mm in from the edge." in glue
    )


def test_holes_are_punched_and_stitched_from_the_front_face(tmp_path: Path) -> None:
    blocks = dict(step_blocks(render_build_sheet(tmp_path, stack(["back", "front"]))))

    assert "from front's grain side, the front face" in blocks["Punch the stitch holes"]
    assert "from the front face (front)" in blocks["Saddle stitch"]


def test_a_handed_design_tells_the_other_hand_how_to_mirror_it(tmp_path: Path) -> None:
    cut = dict(
        step_blocks(render_build_sheet(tmp_path, "handed: right\n" + stack(["back", "front"])))
    )["Cut"]

    assert "The Pattern as drawn suits the right hand." in cut
    assert "For the left hand, lay back's Pattern face up and every other Piece's face down" in cut


def test_an_unhanded_design_says_nothing_of_hands(tmp_path: Path) -> None:
    cut = dict(step_blocks(render_build_sheet(tmp_path, stack(["back", "front"]))))["Cut"]

    assert "hand" not in cut


def test_the_back_layer_is_traced_with_its_pattern_face_down(tmp_path: Path) -> None:
    cut = dict(step_blocks(render_build_sheet(tmp_path, stack(["lining", "outer"]))))["Cut"]

    # Its grain faces the back, so traced face down it still lies as the Pattern draws it.
    assert "Lay the Pattern face down for lining, whose grain side faces the back" in cut
    assert "face up for the rest" in cut


def test_the_stack_says_which_edges_lie_flush_and_where_the_run_starts_and_ends(
    tmp_path: Path,
) -> None:
    sheet = render_build_sheet(
        tmp_path, (Path(__file__).parent.parent / "items/card-holder-fresh/design.yaml").read_text()
    )
    steps = dict(step_blocks(sheet))

    glue = steps["Glue the Seams"]
    assert (
        "Edges stitched together lie flush: rear, spine and front along Seams 'left lower', "
        "'bottom left', 'bottom right' and 'right lower'; rear and spine along Seams "
        "'left upper' and 'right upper'; spine and front along Seam 'bottom mid'."
    ) in glue
    stitch = steps["Saddle stitch"]
    # The one run goes up both sides from the bottom: its free ends are at the rear's mouth.
    assert (
        "starting at the end of Seam 'left upper' by rear:mouth and ending at the end of Seam "
        "'right upper' by rear:mouth"
    ) in stitch
