import re
import tempfile
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from tests.helpers import rectangle_design
from tests.test_construction import render_build_sheet, section
from tests.test_pockets import card_slot, panel


def minutes(sheet: str) -> int:
    match = re.search(r"Estimated build time: about (?:(\d+) h )?(\d+) min", sheet)
    assert match, sheet
    return int(match[1] or 0) * 60 + int(match[2])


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

    # 2 Pieces 20, 640 mm of edge 32, 3 Seams glued 15, 1 Pocket 5, and the one run's holes
    # punched (0.1 min) and stitched (0.5 min) each.
    run = re.search(r"\| left, bottom, right \| (\d+) \|", sheet)
    assert run
    holes = int(run[1])
    expected = 20 + 32 + 15 + 5 + holes * 0.6
    assert minutes(sheet) == -(-expected // 5) * 5


def test_difficulty_follows_the_most_layers_in_one_seam(tmp_path: Path) -> None:
    levels = {}
    for layers in (2, 3, 4):
        (tmp_path / str(layers)).mkdir()
        levels[layers] = section(
            render_build_sheet(tmp_path / str(layers), stack(layers)), "Difficulty and time"
        )

    assert "Difficulty: Beginner (one Seam stitches up to 2 layers)" in levels[2]
    assert "Difficulty: Intermediate (one Seam stitches 3 layers; Beginner up to 2)" in levels[3]
    assert "Difficulty: Advanced (one Seam stitches 4 layers; Intermediate up to 3)" in levels[4]


def test_time_rates_and_difficulty_thresholds_are_flagged_provisional(tmp_path: Path) -> None:
    rules = section(render_build_sheet(tmp_path, stack(2)), "Rules used")

    for name in (
        "cutting time per Piece",
        "edge finishing time per mm of edge",
        "gluing time per Seam",
        "punching time per stitch hole",
        "stitching time per stitch hole",
        "most layers in one Seam for a Beginner",
    ):
        assert re.search(rf"- {name}: .*\*\*Provisional Value\*\*", rules), name


@settings(max_examples=25, deadline=None)
@given(
    # Stitch Lines run 3.2 mm in from each corner, so 6.4 + 3k mm sides hold whole Pitches.
    height=st.integers(min_value=5, max_value=25).map(lambda k: 6.4 + 3 * k),
    extra_height=st.integers(min_value=0, max_value=20).map(lambda k: 3.0 * k),
    sides=st.sampled_from([("left",), ("left", "right"), ("left", "bottom", "right")]),
    extra_side=st.sampled_from(["top", "bottom", "right"]),
)
def test_adding_seams_or_holes_never_lowers_the_estimate(
    height: float, extra_height: float, sides: tuple[str, ...], extra_side: str
) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        designs = {
            "base": stack(2, height, sides),
            "more holes": stack(2, height + extra_height, sides),
            "more seams": stack(2, height, tuple(dict.fromkeys((*sides, extra_side)))),
        }
        times = {}
        for label, text in designs.items():
            (root / label).mkdir()
            times[label] = minutes(render_build_sheet(root / label, text))

    assert times["more holes"] >= times["base"]
    assert times["more seams"] >= times["base"]
