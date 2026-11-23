import itertools
import math
import re
import tempfile
from pathlib import Path

import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from tests.helpers import card_slot, panel, run_cli, write_design


def check(tmp_path: Path, text: str) -> str:
    result = run_cli("check", write_design(tmp_path, text))
    assert result.code in (0, 1), result.err
    return result.out


def test_pocket_with_room_for_its_cards_passes_check_5(tmp_path: Path) -> None:
    # Two 3 oz layers stack 2.4 mm, so the Stitch Lines sit 3.2 mm in: 93.6 x 56.8 mm inside.
    # Two cards stack 1.52 mm; need 85.60 + 1.52 + 3 wide and 53.98 + 2 deep.
    assert (
        "PASS [blocking] pocket-fit: Pocket 'quick slot' holds 2 ID-1 cards (1.52 mm stack): "
        "93.60 x 56.80 mm inside its Stitch Lines, needs 90.12 x 55.98 mm"
        in check(tmp_path, card_slot())
    )


def test_pocket_too_narrow_inside_its_stitch_lines_fails_check_5(tmp_path: Path) -> None:
    # The 95 mm cut outline is wider than 90.12 mm, but 3.2 mm Stitch Lines leave 88.6 mm.
    result = run_cli("check", write_design(tmp_path, card_slot(front_width=95)))

    assert result.code == 1
    assert (
        "FAIL [blocking] pocket-fit: Pocket 'quick slot' holds 2 ID-1 cards (1.52 mm stack): "
        "88.60 x 56.80 mm inside its Stitch Lines, needs 90.12 x 55.98 mm; 1.52 mm too narrow"
        in result.out
    )


def test_more_cards_need_more_width_and_a_shallow_pocket_reports_both_shortfalls(
    tmp_path: Path,
) -> None:
    six_cards = (
        "  - name: main\n"
        "    opening: {piece: front, edge: top}\n"
        "    seams: [left, right]\n"
        "    contents: {type: id-1-card, count: 6}\n"
    )
    out = check(tmp_path, card_slot(front_width=95, pocket=six_cards))

    # 6 x 0.76 = 4.56 mm stack: 85.60 + 4.56 + 3 = 93.16 wide. Without the bottom Seam the
    # side Stitch Lines stop 3.2 mm above the bottom edge: 56.8 deep.
    assert (
        "FAIL [blocking] pocket-fit: Pocket 'main' holds 6 ID-1 cards (4.56 mm stack): "
        "88.60 x 56.80 mm inside its Stitch Lines, needs 93.16 x 55.98 mm; 4.56 mm too narrow"
        in out
    )


def test_slot_that_leaves_cards_proud_needs_less_depth(tmp_path: Path) -> None:
    proud = (
        "  - name: quick slot\n"
        "    opening: {piece: front, edge: top}\n"
        "    seams: [left, bottom, right]\n"
        "    contents: {type: id-1-card, count: 1}\n"
        "    reveal: 20\n"
    )
    text = card_slot(pocket=proud).replace("[0, 60]", "[0, 30]").replace(", 60]", ", 30]")

    out = check(tmp_path, text)

    # 30 mm tall front: 26.8 mm deep inside; 53.98 - 20 + 2 = 35.98 needed.
    assert (
        "FAIL [blocking] pocket-fit: Pocket 'quick slot' holds 1 ID-1 card (0.76 mm stack): "
        "93.60 x 26.80 mm inside its Stitch Lines, needs 89.36 x 35.98 mm; 9.18 mm too shallow"
        in out
    )


@pytest.mark.parametrize(
    ("old", "new", "reason"),
    [
        ("{piece: front, edge: top}", "{piece: frnt, edge: top}", "pockets.0.opening.piece"),
        (
            "{piece: front, edge: top}",
            "{piece: front, edge: lid}",
            "pockets.0.opening.edge: Piece 'front' has no edge named 'lid'",
        ),
        ("[left, bottom, right]", "[left, base, right]", "pockets.0.seams.1: no Seam named 'base'"),
        ("count: 2", "count: 0", "pockets.0.contents.count"),
        ("type: id-1-card", "type: passport", "pockets.0.contents.type"),
    ],
)
def test_pocket_that_does_not_resolve_is_an_invalid_design(
    tmp_path: Path, old: str, new: str, reason: str
) -> None:
    result = run_cli("check", write_design(tmp_path, card_slot().replace(old, new, 1)))

    assert result.code == 2
    assert reason in result.err


def test_pocket_seam_that_misses_the_opening_piece_is_an_invalid_design(tmp_path: Path) -> None:
    text = (
        card_slot()
        .replace("pieces:\n", "pieces:\n" + panel("tab", 20, 60))
        .replace(
            "  seams:\n    - name: left",
            "  seams:\n    - name: tab\n"
            "      edges: [{piece: back, edge: top}, {piece: tab, edge: bottom}]\n"
            "    - name: left",
        )
        .replace("seams: [left, bottom, right]", "seams: [left, tab]")
    )

    result = run_cli("check", write_design(tmp_path, text))

    assert result.code == 2
    assert (
        "pockets.0.seams.1: Seam 'tab' does not stitch Piece 'front', the Piece the Pocket "
        "opens on" in result.err
    )


def test_build_sheet_lists_pockets_and_flags_clearance_as_provisional(tmp_path: Path) -> None:
    out_dir = tmp_path / "out"
    result = run_cli("render", write_design(tmp_path, card_slot()), "-o", out_dir)
    assert result.code == 0, result.err
    sheet = (out_dir / "build-sheet.md").read_text()

    assert (
        "| quick slot | 2 ID-1 cards | 1.52 mm | front:top | left, bottom, right "
        "| 93.6 x 56.8 mm | 90.1 x 56.0 mm |" in sheet
    )
    rules = sheet.split("## Rules used", 1)[1]
    assert "Pocket Clearance across the opening: 3 mm (**Provisional Value**" in rules
    assert "Pocket Clearance below the contents: 2 mm (**Provisional Value**" in rules
    assert "ID-1 bank card width: 85.6 mm (https://en.wikipedia.org/wiki/ISO/IEC_7810)" in rules


def test_pocket_opening_on_a_stitched_edge_is_an_invalid_design(tmp_path: Path) -> None:
    lid = (
        "    - name: lid\n"
        "      edges: [{piece: front, edge: top}, {piece: back, edge: top}]\n"
        "pockets:\n"
    )
    text = card_slot().replace("pockets:\n", lid, 1)

    result = run_cli("check", write_design(tmp_path, text))

    assert result.code == 2
    assert (
        "pockets.0.opening.edge: Seam 'lid' stitches front:top; a Pocket opens on an "
        "unstitched edge" in result.err
    )


@pytest.mark.parametrize(
    ("reveal", "reason"),
    [
        ("-1", "pockets.0.reveal: Input should be greater than or equal to 0"),
        (
            "53.98",
            "pockets.0.reveal: 53.98 mm leaves nothing of the cards in the Pocket; "
            "keep it under 53.98 mm, the cards' short side",
        ),
    ],
)
def test_reveal_outside_the_cards_is_an_invalid_design(
    tmp_path: Path, reveal: str, reason: str
) -> None:
    text = card_slot() + f"    reveal: {reveal}\n"

    result = run_cli("check", write_design(tmp_path, text))

    assert result.code == 2
    assert reason in result.err


def needs(out: str, pocket: str) -> tuple[float, float]:
    """The (width, depth) Check 5 says the named Pocket needs."""
    match = re.search(rf"Pocket '{pocket}' holds .*needs ([\d.]+) x ([\d.]+) mm", out)
    assert match, out
    return float(match[1]), float(match[2])


def slot_holding(count: int, reveal: float) -> str:
    return card_slot(
        pocket="  - name: quick slot\n"
        "    opening: {piece: front, edge: top}\n"
        "    seams: [left, bottom, right]\n"
        f"    contents: {{type: id-1-card, count: {count}}}\n"
        f"    reveal: {reveal}\n"
    )


@settings(max_examples=25)
@given(
    counts=st.lists(st.integers(min_value=1, max_value=12), min_size=2, max_size=2, unique=True),
    reveal=st.floats(min_value=0, max_value=40),
)
def test_more_cards_need_a_wider_pocket(counts: list[int], reveal: float) -> None:
    fewer, more = sorted(counts)
    with tempfile.TemporaryDirectory() as tmp:
        narrow = needs(check(Path(tmp), slot_holding(fewer, reveal)), "quick slot")
        wide = needs(check(Path(tmp), slot_holding(more, reveal)), "quick slot")

    assert wide[0] > narrow[0]
    assert wide[1] == narrow[1]


@settings(max_examples=25)
@given(
    reveals=st.lists(st.floats(min_value=0, max_value=50), min_size=2, max_size=2, unique=True),
    count=st.integers(min_value=1, max_value=6),
)
def test_a_bigger_reveal_needs_a_shallower_pocket(reveals: list[float], count: int) -> None:
    low, high = sorted(reveals)
    assume(high - low > 0.01)
    with tempfile.TemporaryDirectory() as tmp:
        deep = needs(check(Path(tmp), slot_holding(count, low)), "quick slot")
        shallow = needs(check(Path(tmp), slot_holding(count, high)), "quick slot")

    assert shallow[1] < deep[1]
    assert shallow[0] == deep[0]


def trapezoid(name: str, top: float, bottom: float, height: float) -> str:
    """Wide at the top edge (the opening), narrowing evenly to `bottom` at `height`."""
    inset = (top - bottom) / 2
    return f"""\
  - name: {name}
    outline:
      start: [0, 0]
      segments:
        - {{type: line, to: [{top}, 0], edge: top}}
        - {{type: line, to: [{top - inset}, {height}], edge: right}}
        - {{type: line, to: [{inset}, {height}], edge: bottom}}
        - {{type: line, to: [0, 0], edge: left}}
"""


@settings(max_examples=25)
@given(
    top=st.floats(min_value=100, max_value=130),
    bottom=st.floats(min_value=40, max_value=130),
    height=st.floats(min_value=62, max_value=80),
)
def test_a_tapered_pocket_narrower_than_the_cards_fails_check_5(
    top: float, bottom: float, height: float
) -> None:
    assume(bottom < top)
    # Stitch Lines 3.2 mm in from the slanted sides sit 3.2 / cos(slant) further in across.
    across = 3.2 / math.cos(math.atan2((top - bottom) / 2, height))
    needed_width, needed_depth = 85.60 + 2 * 0.76 + 3, 53.98 + 2
    room_at_needed_depth = top - (top - bottom) * needed_depth / height - 2 * across
    assume(room_at_needed_depth < needed_width - 0.5)
    panels = card_slot().split("pieces:\n", 1)[1].split("stitching:", 1)[0]
    tapered = trapezoid("front", top, bottom, height) + trapezoid("back", top, bottom, height)
    with tempfile.TemporaryDirectory() as tmp:
        out = check(Path(tmp), card_slot().replace(panels, tapered))

    # The mouth alone is wide enough; the cards jam where the sides close in.
    assert top - 2 * across > needed_width
    line = next(line for line in out.splitlines() if "pocket-fit" in line)
    assert line.startswith("FAIL [blocking] pocket-fit: Pocket 'quick slot'"), line
    assert "too narrow" in line or "too shallow" in line, line


def closure(out: str) -> str:
    return next(line for line in out.splitlines() if "pocket-closed" in line)


def test_pocket_stitched_on_every_side_but_its_opening_is_closed(tmp_path: Path) -> None:
    assert closure(check(tmp_path, card_slot())) == (
        "PASS [blocking] pocket-closed: Pocket 'quick slot' is closed by its Seams apart from "
        "its opening front:top"
    )


def test_pocket_whose_seams_leave_a_side_open_fails_naming_the_gap(tmp_path: Path) -> None:
    open_bottom = (
        "  - name: quick slot\n"
        "    opening: {piece: front, edge: top}\n"
        "    seams: [left, right]\n"
        "    contents: {type: id-1-card, count: 2}\n"
    )
    result = run_cli("check", write_design(tmp_path, card_slot(pocket=open_bottom)))

    # The side Stitch Lines sit 3.2 mm in and stop 3.2 mm above the bottom edge of the
    # 100 x 60 mm front, so the bottom is open for 100 - 2 x 3.2 = 93.6 mm.
    assert result.code == 1
    assert closure(result.out) == (
        "FAIL [blocking] pocket-closed: Pocket 'quick slot' is not closed: 93.60 mm gap between "
        "Seams 'right' and 'left', from (96.80, 56.80) to (3.20, 56.80) on front; stitch it "
        "shut and list the Seam (round a rounded corner, draw the corner as an arc in one "
        "Seam's edge), or name the unstitched edge there and list it under the Pocket's gaps"
    )


def split_bottom_slot(cuts: list[float], stitched: list[bool], gaps: str = "") -> str:
    """A card slot whose 100 mm bottom edge is cut at `cuts` (x, ascending) into edges b0, b1,
    ... running right to left as the outline does; `stitched[i]` gives edge bi a Seam, listed
    in the Pocket. The sides are always stitched."""
    ends = [*reversed(cuts), 0]
    bottom = "".join(
        f"        - {{type: line, to: [{x}, 60], edge: b{i}}}\n" for i, x in enumerate(ends)
    )
    panels = "".join(
        f"  - name: {name}\n    outline:\n      start: [0, 0]\n      segments:\n"
        "        - {type: line, to: [100, 0], edge: top}\n"
        "        - {type: line, to: [100, 60], edge: right}\n"
        f"{bottom}"
        "        - {type: line, to: [0, 0], edge: left}\n"
        for name in ("front", "back")
    )
    names = ["right", *(f"b{i}" for i, sewn in enumerate(stitched) if sewn), "left"]
    seams = "".join(
        f"    - name: {name}\n"
        f"      edges: [{{piece: front, edge: {name}}}, {{piece: back, edge: {name}}}]\n"
        for name in names
    )
    return (
        "name: split slot\n"
        "material: {tannage: vegetable, weight_oz: 3, temper: firm}\n"
        f"pieces:\n{panels}stitching:\n  pitch: 3.38\n  seams:\n{seams}pockets:\n"
        "  - name: quick slot\n"
        "    opening: {piece: front, edge: top}\n"
        f"    seams: [{', '.join(names)}]\n"
        "    contents: {type: id-1-card, count: 2}\n"
        f"{gaps}"
    )


def test_a_declared_gap_passes_and_the_build_sheet_mentions_it(tmp_path: Path) -> None:
    # The bottom is stitched a whole number of 3.38 mm Pitches in from each corner's hole, to
    # x = 59.62 and x = 33.62; the 26 mm between is left open on purpose.
    text = split_bottom_slot([33.62, 59.62], [True, False, True], "    gaps: [b1]\n")
    out_dir = tmp_path / "out"

    result = run_cli("render", write_design(tmp_path, text), "-o", out_dir)

    assert result.code == 0, result.err
    assert closure(check(tmp_path, text)) == (
        "PASS [blocking] pocket-closed: Pocket 'quick slot' is closed by its Seams apart from "
        "its opening front:top and its Gap front:b1 (26.00 mm between Seams 'b0' and 'b2')"
    )
    pockets = (out_dir / "build-sheet.md").read_text().split("## Pockets", 1)[1]
    assert (
        "Pocket 'quick slot' is left open at its Gap front:b1 as well as its opening: 26.0 mm "
        "unstitched between Seams 'b0' and 'b2'." in pockets.split("\n## ", 1)[0]
    )


def test_a_gap_declared_where_stitching_carries_on_fails(tmp_path: Path) -> None:
    # The 2 mm between x = 35 and 37 is less than a stitch, so the Seams either side meet.
    text = split_bottom_slot([35, 37], [True, False, True], "    gaps: [b1]\n")

    assert closure(check(tmp_path, text)) == (
        "FAIL [blocking] pocket-closed: Pocket 'quick slot' is not closed: front:b1 is listed "
        "under gaps, but the Pocket's Seams do not stop short of each other either side of "
        "it; take it off the list"
    )


@pytest.mark.parametrize(
    ("gaps", "reason"),
    [
        ("[b9]", "pockets.0.gaps.0: Piece 'front' has no edge named 'b9'"),
        (
            "[b1, b0]",
            "pockets.0.gaps.1: Seam 'b0' stitches front:b0; a Gap is an unstitched edge",
        ),
    ],
)
def test_a_gap_that_is_not_an_unstitched_edge_is_an_invalid_design(
    tmp_path: Path, gaps: str, reason: str
) -> None:
    text = split_bottom_slot([35, 60], [True, False, True], f"    gaps: {gaps}\n")

    result = run_cli("check", write_design(tmp_path, text))

    assert result.code == 2
    assert reason in result.err


REACH_MM = 3.38 * 1.03
"""Stitch Lines whose ends are within a stitch of each other are stitched as one run."""


@settings(max_examples=40)
@given(data=st.data())
def test_every_unstitched_stretch_of_a_pockets_boundary_is_reported_until_declared(
    data: st.DataObject,
) -> None:
    cuts = sorted(
        data.draw(st.lists(st.integers(2, 18).map(lambda n: n * 5.0), max_size=5, unique=True))
    )
    stitched = data.draw(st.lists(st.booleans(), min_size=len(cuts) + 1, max_size=len(cuts) + 1))
    # Edge bi runs from ends[i] down to ends[i + 1]. Side Stitch Lines stop at x = 96.8 and
    # 3.2, 3.2 mm above the bottom, and a stitched bottom edge reaches no further than them.
    ends = [100.0, *reversed(cuts), 0.0]
    sewn = [(96.8, 96.8)] + [
        (min(ends[i], 96.8), max(ends[i + 1], 3.2)) for i, s in enumerate(stitched) if s
    ]
    sewn.append((3.2, 3.2))
    expected = sorted(
        round(a_end - b_start, 2)
        for (_, a_end), (b_start, _) in itertools.pairwise(sewn)
        if a_end - b_start > REACH_MM
    )
    open_edges = [f"b{i}" for i, s in enumerate(stitched) if not s]

    with tempfile.TemporaryDirectory() as tmp:
        undeclared = closure(check(Path(tmp), split_bottom_slot(cuts, stitched)))
        declared = closure(
            check(
                Path(tmp),
                split_bottom_slot(cuts, stitched, f"    gaps: [{', '.join(open_edges)}]\n"),
            )
        )

    reported = sorted(float(mm) for mm in re.findall(r"([\d.]+) mm gap between", undeclared))
    assert reported == expected
    assert undeclared.startswith("PASS" if not expected else "FAIL"), undeclared
    assert declared.startswith("PASS"), declared
