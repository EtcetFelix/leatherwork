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
    [entry] = report["results"]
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
