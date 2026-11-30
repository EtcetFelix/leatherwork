"""Hat sizing: the Design states the head, and Checks hold the head opening, the crown and the
brim to it (docs/research/05 R1-R5, R10, R11, R14)."""

import json
import math
import tempfile
from pathlib import Path
from typing import Any

import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from tests.hat import HEAD_TO_BAND, REGULAR_OVAL, Oval, band, hat, regular_opening, root
from tests.helpers import render_build_sheet, run_cli, section, two_piece_seam, write_design


def checked(text: str) -> tuple[int, dict[str, list[dict[str, Any]]]]:
    """`check`'s exit code and its results by Check name."""
    with tempfile.TemporaryDirectory() as tmp:
        result = run_cli("check", write_design(Path(tmp), text), "--json")
    by_name: dict[str, list[dict[str, Any]]] = {}
    for found in json.loads(result.out)["results"]:
        by_name.setdefault(found["check"], []).append(found)
    return result.code, by_name


def test_the_research_worked_example_fits_the_head_it_was_sized_for() -> None:
    # docs/research/05 §7.1: a 570.0 mm oval, 553.0 mm once a 1.2 mm sweatband, the 0.8 mm
    # backing strip under it and half the 1.4 mm band are taken off all round
    # (2 pi x 2.7 = 17.0 mm).
    code, results = checked(hat(REGULAR_OVAL, head="{circumference: 553}"))

    assert code == 0
    (opening,) = results["head-opening"]
    assert opening["passed"] and opening["blocking"]
    assert "brim:opening is 570.0" in opening["message"]
    assert "a 553 mm head needs 569.96 mm" in opening["message"]
    # Every term the sum adds: 553 + 2 pi x (0.70 + 0.80 + 1.20) = 569.96.
    assert (
        "(553 + 2 pi x (0.70 mm half band + 0.80 mm backing strip + 1.20 mm sweatband))"
        in opening["message"]
    )


heads = st.floats(min_value=500, max_value=650)
"""Head circumferences in mm, about US size 6 1/4 to 8 1/8."""


@settings(max_examples=10, deadline=None)
@given(heads)
def test_a_hat_sized_by_the_rule_for_any_head_passes(head: float) -> None:
    code, results = checked(hat(regular_opening(head), head=f"{{circumference: {head!r}}}"))

    assert code == 0, results
    assert all(found["passed"] for found in results["head-opening"])


@settings(max_examples=10, deadline=None)
@given(
    heads,
    st.floats(min_value=1.05, max_value=40),
    st.sampled_from([("long", 1), ("short", -1)]),
)
def test_an_opening_off_the_head_by_more_than_1_mm_fails_naming_the_difference(
    head: float, off: float, way: tuple[str, int]
) -> None:
    word, sign = way
    sized = regular_opening(head)
    opening = sized.scaled(1 + sign * off / sized.perimeter)

    code, results = checked(hat(opening, head=f"{{circumference: {head!r}}}"))

    assert code == 1
    (found,) = results["head-opening"]
    assert not found["passed"]
    assert f"{off:.2f} mm too {word}" in found["message"]


def oval_results(opening: Oval, head: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """The head-opening and head-oval results for a test hat with that opening and `head`."""
    _, results = checked(hat(opening, head=head))
    (round_,) = results["head-opening"]
    (oval,) = results["head-oval"]
    return round_, oval


def test_the_research_head_oval_moved_out_to_the_band_is_the_regular_oval() -> None:
    # docs/research/05 §7.1: a 570 mm regular-oval head is 198.5 x 163.6 mm, a quadrarc with
    # end arcs of 71.38 mm. Moved out 2.7 mm to the middle of the band it is 203.9 x 169.0 mm.
    round_, oval = oval_results(REGULAR_OVAL.offset(HEAD_TO_BAND), "{circumference: 570}")

    assert round_["passed"]
    assert oval["passed"] and oval["blocking"]
    assert "brim:opening is a four-arc oval 203.88 x 168.96 mm" in oval["message"]
    assert "end arcs 74.08 mm radius" in oval["message"]
    assert "the regular oval for a 570 mm head (35 mm longer than wide)" in oval["message"]


def test_an_oval_the_right_length_round_but_not_the_regular_oval_fails() -> None:
    # The ear-shade hat as first designed, moved out 0.8 mm for the backing strip: 586.97 mm
    # round, right for a 570 mm head, but 205.88 x 170.88 mm with 61.74 mm end arcs, where the
    # regular oval is 203.9 x 168.9 mm.
    round_, oval = oval_results(Oval(102.94, 85.44, 61.741), "{circumference: 570}")

    assert round_["passed"]
    assert not oval["passed"] and oval["blocking"]
    assert "end arcs 61.74 mm radius" in oval["message"]
    assert "1.97 mm too long and 1.97 mm too wide" in oval["message"]
    assert "state the head's length and width" in oval["message"]


def test_stating_the_heads_length_and_width_sizes_the_oval_to_them() -> None:
    head = "{circumference: 570, length: 200.48, width: 165.48}"
    round_, oval = oval_results(Oval(102.94, 85.44, 61.741), head)

    assert round_["passed"]
    assert oval["passed"]
    assert "a head 200.48 x 165.48 mm needs 205.88 x 170.88 mm" in oval["message"]


@settings(max_examples=10, deadline=None)
@given(
    heads,
    st.floats(min_value=-1.2, max_value=1.2),
    st.floats(min_value=-1.2, max_value=1.2),
)
def test_an_oval_longer_or_wider_than_the_regular_oval_by_over_1_mm_fails_naming_it(
    head: float, longer: float, wider: float
) -> None:
    """`longer` and `wider` are added to the half-length and half-width; the end radius is
    re-chosen so the opening stays the right length round."""
    assume(all(abs(abs(2 * d) - 1) > 0.02 for d in (longer, wider)))
    sized = regular_opening(head)
    a, b = sized.a + longer, sized.b + wider
    r1 = root(lambda r: Oval(a, b, r).perimeter - sized.perimeter, 0.2 * b, 0.999 * b)

    round_, oval = oval_results(Oval(a, b, r1), f"{{circumference: {head!r}}}")

    assert round_["passed"], round_
    off = [
        f"{abs(2 * d):.2f} mm too {more if d > 0 else less}"
        for d, more, less in ((longer, "long", "short"), (wider, "wide", "narrow"))
        if abs(2 * d) > 1
    ]
    assert oval["passed"] == (not off)
    assert all(each in oval["message"] for each in off), oval["message"]


def round_opening(radius: float) -> str:
    """`hat()` with its brim's head opening redrawn as a circle."""
    before, cutout, after = hat(head="{circumference: 553}").partition("    cutouts:\n")
    _, band, rest = after.partition("  - name: band\n")
    points = [(0.0, radius), (-radius, 0.0), (0.0, -radius), (radius, 0.0)]
    arcs = "".join(
        f"          - {{type: arc, to: [{x}, {y}], radius: {radius}, clockwise: true, "
        "edge: opening}\n"
        for x, y in points
    )
    return f"{before}{cutout}      - start: [{radius}, 0.0]\n        segments:\n{arcs}{band}{rest}"


def test_a_round_head_opening_is_not_a_four_arc_oval() -> None:
    # 2 pi x 90.7 = 569.9 mm round, right for the 553 mm head, but a head is not round.
    _, results = checked(round_opening(90.7))

    assert all(found["passed"] for found in results["head-opening"])
    (oval,) = results["head-oval"]
    assert not oval["passed"] and oval["blocking"]
    assert "brim:opening is not a four-arc oval" in oval["message"]
    assert "end arcs 90.70 mm" in oval["message"]


def test_the_bands_edges_are_as_long_as_the_closed_edges_they_join() -> None:
    _, results = checked(hat())

    bottom, top = sorted(results["wrap-edges"], key=lambda found: found["message"])
    assert top["passed"] and bottom["passed"] and top["blocking"]
    # docs/research/05 §7.2: the top edge is the opening's 570.0 mm less 2 pi x the 10 mm inset.
    assert "band:top is 507.18 mm long and crown:edge is 507.18 mm round" in top["message"]
    assert "band:bottom is 570.01 mm long and brim:opening is 570.01 mm round" in bottom["message"]


@settings(max_examples=10, deadline=None)
@given(st.floats(min_value=-1.5, max_value=1.5))
def test_a_crown_top_off_the_bands_top_edge_by_over_a_pitch_fails_naming_the_difference(
    further_in: float,
) -> None:
    """A crown top drawn `further_in` than the band's top stands is 2 pi x that shorter round
    (docs/research/05 R10, §7.5); leather has no ease, so more than one Pitch (3.85 mm) fails."""
    shorter = 2 * math.pi * further_in
    assume(abs(abs(shorter) - 3.85) > 0.02)

    _, results = checked(hat(crown_inset=10 + further_in))

    (top,) = [found for found in results["wrap-edges"] if "crown:edge" in found["message"]]
    assert top["passed"] == (abs(shorter) < 3.85)
    if not top["passed"]:
        word = "shorter" if shorter > 0 else "longer"
        assert f"crown:edge is {abs(shorter):.2f} mm {word}" in top["message"]


def test_a_crown_set_in_further_than_the_openings_end_arcs_fails() -> None:
    # The top of a band standing 30 mm in from an opening with 25 mm end arcs has no ends left
    # (docs/research/05 R11). The band is developed from an oval as long round with wider ends.
    opening = Oval(100, 82, 25)
    wide_ended = REGULAR_OVAL.scaled(opening.perimeter / REGULAR_OVAL.perimeter)
    before, _, rest = hat(opening).partition("  - name: band\n")
    _, crown, after = rest.partition("  - name: crown\n")

    _, results = checked(f"{before}{band(wide_ended, 110, 30)}{crown}{after}")

    (inset,) = results["crown-inset"]
    assert not inset["passed"] and inset["blocking"]
    assert "band's top stands 30.00 mm in from brim:opening" in inset["message"]
    assert "end arcs are 25.00 mm" in inset["message"]


def test_the_test_hats_crown_inset_is_inside_its_end_arcs() -> None:
    _, results = checked(hat())

    (inset,) = results["crown-inset"]
    assert inset["passed"]
    assert "band's top stands 10.00 mm in from brim:opening" in inset["message"]
    assert "end arcs are 71.38 mm" in inset["message"]


@settings(max_examples=10, deadline=None)
@given(st.floats(min_value=60, max_value=160), st.floats(min_value=40, max_value=130))
def test_crown_height_and_brim_width_outside_their_usual_ranges_only_warn(
    height: float, width: float
) -> None:
    """docs/research/05 R14: crowns 95-127 mm high, brims 64-100 mm wide."""
    assume(all(abs(height - edge) > 0.01 for edge in (95, 127)))
    assume(all(abs(width - edge) > 0.01 for edge in (64, 100)))

    code, results = checked(hat(height=height, brim_width=width))

    assert code == 0, results
    (crown,) = results["crown-height"]
    (brim_,) = results["brim-width"]
    assert not crown["blocking"] and not brim_["blocking"]
    assert crown["passed"] == (95 < height < 127)
    assert f"band stands {height:.1f} mm high" in crown["message"]
    assert brim_["passed"] == (64 < width < 100)
    assert f"brim is {width:.1f} to {width:.1f} mm wide" in brim_["message"]


def test_the_build_sheets_fit_prints_the_stated_head_and_what_the_hat_measures(
    tmp_path: Path,
) -> None:
    text = hat(REGULAR_OVAL.offset(HEAD_TO_BAND), head="{circumference: 570}")
    sheet = render_build_sheet(tmp_path, text)
    fit = section(sheet, "Fit")

    # docs/research/05 §3.1: a 57 cm head is US size 7 1/8; §7.1 with the backing strip: its
    # opening is 570 + 2 pi x 2.7 = 587.0 mm round.
    assert "Head circumference: 570 mm (57.0 cm), US hat size 7 1/8 (" in fit
    assert "brim:opening is 587.0 mm round" in fit
    assert "a 570 mm head needs 587.0 mm" in fit
    assert "an oval 203.9 x 169.0 mm, with end arcs of 74.1 mm radius" in fit
    assert "a regular oval, 35 mm longer than wide, which needs 203.9 x 168.9 mm" in fit
    assert "band stands 110 mm high (usually 95 to 127 mm)" in fit
    assert "its top 10 mm in from brim:opening" in fit
    assert "brim is 90 to 90 mm wide (usually 64 to 100 mm)" in fit
    rules = section(sheet, "Rules used")
    for rule in (
        "head opening perimeter per mm from the head out to the middle of the band (2 pi): "
        "6.28319 mm/mm",
        "head opening allowed off the perimeter, length and width the head needs: 1 mm",
        "head length over width for a regular oval: 35 mm",
        "crown height, least usual: 95 mm",
        "crown height, most usual: 127 mm",
        "brim width, least usual: 64 mm",
        "brim width, most usual: 100 mm",
    ):
        assert f"- {rule} (**Provisional Value**: verify on a Mock-up)" in rules


def test_a_stated_head_length_and_width_replace_the_regular_oval_on_the_build_sheet(
    tmp_path: Path,
) -> None:
    head = "{circumference: 570, length: 200.48, width: 165.48}"
    sheet = render_build_sheet(tmp_path, hat(Oval(102.94, 85.44, 61.741), head=head))
    fit = section(sheet, "Fit")

    assert "Head length and width: 200.48 x 165.48 mm." in fit
    assert "an oval 205.9 x 170.9 mm, with end arcs of 61.7 mm radius" in fit
    assert "The stated head needs 205.9 x 170.9 mm" in fit
    assert "regular oval" not in sheet


@pytest.mark.parametrize(
    ("head", "error"),
    [
        ("{circumference: 57}", "head.circumference: Input should be greater than 100"),
        ("{circumference: 570, length: 200}", "state both length and width, or neither"),
        ("{circumference: 570, length: 160, width: 200}", "longer front to back"),
    ],
    ids=["centimetres", "length alone", "wider than long"],
)
def test_a_head_that_cannot_be_a_head_in_mm_is_an_invalid_design(
    tmp_path: Path, head: str, error: str
) -> None:
    result = run_cli("check", write_design(tmp_path, hat(head=head)))

    assert result.code == 2
    assert error in result.err


def test_a_band_joined_to_itself_twice_fails_a_check_rather_than_the_engine() -> None:
    twice = hat() + (
        "    - name: extra\n"
        "      kind: butt\n"
        "      edges: [{piece: band, edge: top}, {piece: band, edge: bottom}]\n"
    )

    code, results = checked(twice)

    assert code == 1
    assert not all(found["passed"] for found in results["assembly"])


def test_a_head_opening_with_no_head_stated_fails_asking_for_it() -> None:
    code, results = checked(hat().replace("head: ", "# head: "))

    assert code == 1
    (found,) = results["head-opening"]
    assert not found["passed"]
    assert "brim:opening is a head opening, but the Design states no head" in found["message"]
    assert "head: {circumference: <mm>}" in found["message"]


def test_a_head_stated_on_an_item_with_no_head_opening_fails() -> None:
    code, results = checked(two_piece_seam() + "head: {circumference: 570}\n")

    assert code == 1
    (found,) = results["head-opening"]
    assert "states a head, but no wrapped Piece stands in a Cutout" in found["message"]


def test_an_item_with_no_head_and_no_head_opening_has_no_sizing_checks() -> None:
    code, results = checked(two_piece_seam())

    assert code == 0
    assert not {"head-opening", "head-oval", "wrap-edges", "crown-inset"} & results.keys()
