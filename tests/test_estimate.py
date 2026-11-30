import re
import tempfile
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from leatherwork.rules import BEGINNER_MAX_LAYERS, INTERMEDIATE_MAX_LAYERS, TIME_RULES
from tests.hat import hat
from tests.helpers import card_slot, panel, rectangle_design, render_build_sheet, section


def minutes(sheet: str) -> int:
    match = re.search(r"Estimated build time: about (?:(\d+) h )?(\d+) min", sheet)
    assert match, sheet
    return int(match[1] or 0) * 60 + int(match[2])


def run_holes(sheet: str) -> int:
    run = re.search(r"\| left, bottom, right \| (\d+) \|", sheet)
    assert run, sheet
    return int(run[1])


def stack(layers: int, height: float = 60.4, sides: tuple[str, ...] = ("left",)) -> str:
    """`layers` equal panels stitched together along each of `sides`."""
    names = [f"layer {n}" for n in range(layers)]
    seams = "".join(
        f"    - name: {side}\n"
        f"      edges: [{', '.join(f'{{piece: {n}, edge: {side}}}' for n in names)}]\n"
        for side in sides
    )
    pieces = "".join(panel(n, 99.4, height) for n in names)
    return f"name: stack\npieces:\n{pieces}stitching:\n  pitch: 3\n  seams:\n{seams}"


def test_build_sheet_opens_with_difficulty_and_time(tmp_path: Path) -> None:
    sheet = render_build_sheet(tmp_path, rectangle_design(100, 60))

    # One Piece: 10 min to cut, 320 mm of edge at 0.05 min/mm: 26 min, rounded up to 5 min.
    assert sheet.split("\n## ")[1].startswith("Difficulty and time\n")
    assert "Estimated build time: about 30 min" in section(sheet, "Difficulty and time")
    assert "Difficulty: Beginner (no Seams to stitch)" in sheet


def test_time_counts_seams_holes_and_pockets(tmp_path: Path) -> None:
    sheet = render_build_sheet(tmp_path, card_slot())

    # 2 Pieces 20; 640 mm of edge less the 220 mm stitched under the other layer, 420 mm: 21;
    # 3 Seams glued 15, 1 Pocket 5, and the one run's holes punched (0.1) and stitched (0.5).
    expected = 20 + 21 + 15 + 5 + run_holes(sheet) * 0.6
    assert minutes(sheet) == -(-expected // 5) * 5


def test_an_edge_stacked_in_a_seam_is_finished_once_not_per_layer(tmp_path: Path) -> None:
    sheet = render_build_sheet(tmp_path, stack(3, sides=("left", "bottom", "right")))

    # 3 Pieces 30. Each 99.4 x 60.4 panel has 319.6 mm of edge, 958.8 mm in all; the three
    # stitched sides (60.4 + 99.4 + 60.4 mm) are finished once, not 3 times: 440.4 mm less,
    # 518.4 mm at 0.05 min/mm: 25.92. 3 Seams glued 15, then the run's holes at 0.6 each.
    expected = 30 + 25.92 + 15 + run_holes(sheet) * 0.6
    assert minutes(sheet) == -(-expected // 5) * 5


def test_difficulty_follows_the_most_layers_in_one_seam(tmp_path: Path) -> None:
    levels = {}
    for layers in (2, 3, 4):
        (tmp_path / str(layers)).mkdir()
        levels[layers] = section(
            render_build_sheet(tmp_path / str(layers), stack(layers)), "Difficulty and time"
        )

    assert "Difficulty: Beginner (one Seam stitches 2 layers, Beginner up to 2;" in levels[2]
    assert "Difficulty: Intermediate (one Seam stitches 3 layers, Beginner up to 2;" in levels[3]
    assert "Difficulty: Advanced (one Seam stitches 4 layers, Intermediate up to 3;" in levels[4]


def test_difficulty_weighs_the_whole_build_not_only_layers(tmp_path: Path) -> None:
    sheet = render_build_sheet(tmp_path, hat())
    level = section(sheet, "Difficulty and time")

    # Two layers a Seam, but hundreds of holes, hours of work, a turn inside out and a
    # wet-formed brim.
    assert "Difficulty: Advanced (" in level
    assert re.search(r"\d+ holes to stitch, Intermediate up to \d+", level)
    assert re.search(r"about \d+ h \d+ min of work, Intermediate up to \d+ h", level)
    assert "Beginner" not in level.split("Difficulty: ")[1].split("(")[0]
    rules = section(sheet, "Rules used")
    for name in (
        "most holes to stitch for a Beginner",
        "most holes to stitch for an Intermediate",
        "most build time for a Beginner",
        "most build time for an Intermediate",
        "least level for an Item turned inside out or wet-formed",
    ):
        assert re.search(rf"- {re.escape(name)}: .*\*\*Provisional Value\*\*", rules), name


def test_turning_inside_out_and_wet_forming_are_named(tmp_path: Path) -> None:
    level = section(
        render_build_sheet(tmp_path, hat(brim_width=70, height=96)), "Difficulty and time"
    )

    assert "turned inside out and wet-formed" in level


def test_every_time_rate_and_difficulty_threshold_is_flagged_provisional(
    tmp_path: Path,
) -> None:
    rules = section(render_build_sheet(tmp_path, card_slot()), "Rules used")

    for rule in (*TIME_RULES, BEGINNER_MAX_LAYERS, INTERMEDIATE_MAX_LAYERS):
        assert re.search(rf"- {re.escape(rule.name)}: .*\*\*Provisional Value\*\*", rules), rule


SIDES = ("left", "bottom", "right", "top")


@settings(max_examples=25)
@given(
    # Stitch Lines run 3.2 mm in from each corner, so 6.4 + 3k mm sides hold whole Pitches.
    height=st.integers(min_value=5, max_value=25).map(lambda k: 6.4 + 3 * k),
    extra_height=st.integers(min_value=1, max_value=20).map(lambda k: 3.0 * k),
    stitched=st.integers(min_value=1, max_value=len(SIDES)),
)
def test_adding_holes_or_pieces_never_lowers_the_estimate(
    height: float, extra_height: float, stitched: int
) -> None:
    sides = SIDES[:stitched]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        designs = {
            "base": stack(2, height, sides),
            "more holes": stack(2, height + extra_height, sides),
            "more pieces": stack(3, height, sides),
        }
        times = {}
        for label, text in designs.items():
            (root / label).mkdir()
            times[label] = minutes(render_build_sheet(root / label, text))

    assert times["more holes"] >= times["base"]
    assert times["more pieces"] >= times["base"]
