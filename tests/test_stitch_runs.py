from pathlib import Path

from tests.helpers import layer_paths, run_cli, write_design
from tests.test_construction import section, step_blocks
from tests.test_pockets import card_slot
from tests.test_seams import hole_centres, two_piece_seam


def render(tmp_path: Path, text: str) -> Path:
    out_dir = tmp_path / "out"
    result = run_cli("render", write_design(tmp_path, text), "-o", out_dir)
    assert result.code == 0, result.err
    return out_dir


def test_a_corner_hole_two_seams_share_is_drawn_once(tmp_path: Path) -> None:
    out_dir = render(tmp_path, card_slot())

    # Per Piece: left 17 + bottom 29 + right 17 holes, two of them the corners they share.
    holes = hole_centres(out_dir / "pattern.svg")
    front = [h for h in holes if h[0] < 115]
    assert len(front) == 61
    assert len({(round(x, 2), round(y, 2)) for x, y in front}) == 61
    assert len(layer_paths(out_dir / "pattern.svg", "SCORE")) == 2 * 61


def test_build_sheet_gives_thread_per_seam_and_per_continuous_run(tmp_path: Path) -> None:
    sheet = (render(tmp_path, card_slot()) / "build-sheet.md").read_text()

    stitching = section(sheet, "Stitching")
    assert "| left | front:left, back:left | 3.20 mm | 53.6 mm | 17 | 214 mm |" in stitching
    # One run round three sides: 53.6 + 93.6 + 53.6 = 200.8 mm of Stitch Line, 4 x that plus
    # 200 mm of tails.
    assert "| left, bottom, right | 61 | 200.8 mm | 1003 mm |" in stitching
    assert "thread tail allowance per stitching run: 200 mm (**Provisional Value**" in (
        section(sheet, "Rules used")
    )


def test_punching_and_stitching_count_a_shared_hole_once(tmp_path: Path) -> None:
    blocks = dict(step_blocks((render(tmp_path, card_slot()) / "build-sheet.md").read_text()))

    assert (
        "Seams left, bottom, right: 61 holes in one run (left 17, bottom 29, right 17; "
        "shared corner holes punched once)." in blocks["Punch the stitch holes"]
    )
    assert "Seams left, bottom, right: 1003 mm of thread for one run." in blocks["Saddle stitch"]


def test_seams_meeting_round_a_rounded_corner_are_one_run_without_a_shared_hole(
    tmp_path: Path,
) -> None:
    rounded = (
        card_slot()
        .replace("[100, 60], edge: right}", "[100, 60], edge: right, corner_radius: 5}")
        .replace("[0, 60], edge: bottom}", "[0, 60], edge: bottom, corner_radius: 5}")
    )

    sheet = (render(tmp_path, rounded) / "build-sheet.md").read_text()

    # Sides 60 - 5 - 3.2 = 51.8 mm (16 holes), bottom 100 - 2 x 5 = 90 mm (28 holes); each
    # corner's end holes sit a stitch apart, (5 - 3.2) x sqrt(2) = 2.55 mm, so the thread runs
    # on round it: 51.8 + 90 + 51.8 + 2 x 2.55 = 198.7 mm, x 4 + 200 mm of tails.
    assert "| left, bottom, right | 60 | 198.7 mm | 995 mm |" in section(sheet, "Stitching")
    assert (
        "Seams left, bottom, right: 60 holes in one run (left 16, bottom 28, right 16)."
        in (dict(step_blocks(sheet))["Punch the stitch holes"])
    )


def test_seams_that_do_not_meet_are_separate_runs(tmp_path: Path) -> None:
    sheet = (render(tmp_path, two_piece_seam()) / "build-sheet.md").read_text()

    # 53.6 mm x 4 + 200 mm of tails.
    assert "| side | 17 | 53.6 mm | 414 mm |" in section(sheet, "Stitching")
