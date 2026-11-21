import json
from pathlib import Path

from tests.helpers import rectangle_design, run_cli, write_design

OPEN_OUTLINE = """\
name: test item
pieces:
  - name: flap
    outline:
      start: [0, 0]
      segments:
        - {type: line, to: [100, 0]}
        - {type: line, to: [100, 60]}
        - {type: line, to: [0, 60]}
"""


def test_check_passes_closed_outline_with_text_report(tmp_path: Path) -> None:
    result = run_cli("check", write_design(tmp_path, rectangle_design(100, 60)))

    assert result.code == 0
    assert "PASS [blocking] closed-outline: Piece 'front' outline is closed" in result.out


def test_check_fails_open_outline_naming_the_piece(tmp_path: Path) -> None:
    result = run_cli("check", write_design(tmp_path, OPEN_OUTLINE))

    assert result.code == 1
    assert "FAIL [blocking] closed-outline: Piece 'flap'" in result.out


def test_check_json_report_is_machine_readable(tmp_path: Path) -> None:
    result = run_cli("check", write_design(tmp_path, OPEN_OUTLINE), "--json")

    report = json.loads(result.out)
    assert report["passed"] is False
    [entry] = [r for r in report["results"] if r["check"] == "closed-outline"]
    assert entry["check"] == "closed-outline"
    assert entry["blocking"] is True
    assert entry["passed"] is False
    assert "flap" in entry["message"]


def test_render_refuses_when_a_blocking_check_fails(tmp_path: Path) -> None:
    out_dir = tmp_path / "out"

    result = run_cli("render", write_design(tmp_path, OPEN_OUTLINE), "-o", out_dir)

    assert result.code == 1
    assert "closed-outline" in result.err
    assert not out_dir.exists()


def test_check_reports_pieces_that_fit_one_mockup_sheet(tmp_path: Path) -> None:
    result = run_cli("check", write_design(tmp_path, rectangle_design(100, 60)))

    assert (
        "PASS [blocking] mockup-sheet: Piece 'front' (100.0 x 60.0 mm) is whole on A4 sheet 1; "
        "whole on Letter sheet 1" in result.out
    )


def test_check_reports_large_piece_is_tiled_with_alignment_marks(tmp_path: Path) -> None:
    # 230 mm tall: fits A4's 242 mm print window but not Letter's 224.4 mm.
    result = run_cli("check", write_design(tmp_path, rectangle_design(180, 230)))

    assert result.code == 0
    assert (
        "PASS [blocking] mockup-sheet: Piece 'front' (180.0 x 230.0 mm) is whole on A4 sheet 1; "
        "tiled over Letter sheets 1, 2, each with alignment marks" in result.out
    )


def test_check_measures_test_square_in_each_pdf(tmp_path: Path) -> None:
    result = run_cli("check", write_design(tmp_path, rectangle_design(250, 300)))

    assert (
        "PASS [blocking] test-square: A4 PDF: 4 of 4 sheets have 25.00 mm and 1 in test squares"
        in result.out
    )
    assert (
        "PASS [blocking] test-square: Letter PDF: 4 of 4 sheets have 25.00 mm and 1 in test squares"
        in result.out
    )
