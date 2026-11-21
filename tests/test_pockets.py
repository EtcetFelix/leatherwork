import math
import re
import tempfile
from pathlib import Path

import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from tests.helpers import run_cli, write_design


def panel(name: str, width: float, height: float) -> str:
    return f"""\
  - name: {name}
    outline:
      start: [0, 0]
      segments:
        - {{type: line, to: [{width}, 0], edge: top}}
        - {{type: line, to: [{width}, {height}], edge: right}}
        - {{type: line, to: [0, {height}], edge: bottom}}
        - {{type: line, to: [0, 0], edge: left}}
"""


def card_slot(front_width: float = 100, pocket: str = "") -> str:
    """A front panel stitched to a back on three sides; the front's top edge is the opening."""
    seams = "".join(
        f"    - name: {side}\n"
        f"      edges: [{{piece: front, edge: {side}}}, {{piece: back, edge: {side}}}]\n"
        for side in ("left", "bottom", "right")
    )
    pocket = pocket or (
        "  - name: quick slot\n"
        "    opening: {piece: front, edge: top}\n"
        "    seams: [left, bottom, right]\n"
        "    contents: {type: id-1-card, count: 2}\n"
    )
    return f"""\
name: card slot
material: {{tannage: vegetable, weight_oz: 3, temper: firm}}
pieces:
{panel("front", front_width, 60)}{panel("back", front_width, 60)}stitching:
  pitch: 3.38
  seams:
{seams}pockets:
{pocket}"""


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
    assert "pocket Clearance across the opening: 3 mm (**Provisional Value**" in rules
    assert "pocket Clearance below the contents: 2 mm (**Provisional Value**" in rules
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


@settings(max_examples=25, deadline=None)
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


@settings(max_examples=25, deadline=None)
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


@settings(max_examples=25, deadline=None)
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
