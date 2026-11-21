import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.helpers import extent, read_pdf, rectangle_design, run_cli, write_design

A4_MM = (210.0, 297.0)
LETTER_MM = (215.9, 279.4)


def render(tmp_path: Path, design_text: str) -> Path:
    out_dir = tmp_path / "out"
    result = run_cli("render", write_design(tmp_path, design_text), "-o", out_dir)
    assert result.code == 0, result.err
    return out_dir


@pytest.mark.parametrize(
    ("name", "paper"), [("pattern-a4.pdf", A4_MM), ("pattern-letter.pdf", LETTER_MM)]
)
def test_small_pattern_prints_on_one_sheet_of_each_paper(
    tmp_path: Path, name: str, paper: tuple[float, float]
) -> None:
    pages = read_pdf(render(tmp_path, rectangle_design(100, 60)) / name)

    assert len(pages) == 1
    assert (pages[0].width_mm, pages[0].height_mm) == pytest.approx(paper, abs=0.01)


def test_pdf_draws_the_piece_at_1_to_1(tmp_path: Path) -> None:
    [page] = read_pdf(render(tmp_path, rectangle_design(100, 60)) / "pattern-a4.pdf")

    pieces = [extent(points) for tag, points in page.paths if tag is None]
    assert pytest.approx((100.0, 60.0), abs=0.01) in pieces


@pytest.mark.parametrize("name", ["pattern-a4.pdf", "pattern-letter.pdf"])
def test_every_sheet_has_a_25_mm_test_square(tmp_path: Path, name: str) -> None:
    pages = read_pdf(render(tmp_path, rectangle_design(400, 300)) / name)

    assert len(pages) > 1
    for page in pages:
        squares = [extent(points) for tag, points in page.paths if tag == "TestSquare"]
        assert squares == [pytest.approx((25.0, 25.0), abs=0.005)]


@pytest.mark.parametrize(("name", "sheets"), [("pattern-a4.pdf", 2), ("pattern-letter.pdf", 4)])
def test_large_piece_tiles_with_alignment_marks_on_every_sheet(
    tmp_path: Path, name: str, sheets: int
) -> None:
    # 180 x 210 mm piece + 10 mm margins = 200 x 230 mm: two A4 sheets wide, 2 x 2 Letter.
    pages = read_pdf(render(tmp_path, rectangle_design(180, 210)) / name)

    assert len(pages) == sheets
    for page in pages:
        assert any(tag == "AlignmentMarks" for tag, _ in page.paths)


def test_single_sheet_pattern_has_no_alignment_marks(tmp_path: Path) -> None:
    [page] = read_pdf(render(tmp_path, rectangle_design(100, 60)) / "pattern-a4.pdf")

    assert not any(tag == "AlignmentMarks" for tag, _ in page.paths)


def test_tiled_sheets_together_show_the_whole_piece_at_1_to_1(tmp_path: Path) -> None:
    pages = read_pdf(render(tmp_path, rectangle_design(180, 210)) / "pattern-a4.pdf")

    # The clipped outline is drawn whole on each sheet; sheet offsets put it back in place.
    for page in pages:
        pieces = [extent(points) for tag, points in page.paths if tag is None]
        assert pytest.approx((180.0, 210.0), abs=0.01) in pieces


def test_pdfs_are_byte_identical_across_processes(tmp_path: Path) -> None:
    design = write_design(tmp_path, rectangle_design(180, 230))
    outputs: list[bytes] = []
    for seed in ("1", "2"):
        out_dir = tmp_path / seed
        subprocess.run(
            [sys.executable, "-m", "leatherwork.cli", "render", str(design), "-o", str(out_dir)],
            check=True,
            env={**os.environ, "PYTHONHASHSEED": seed},
        )
        outputs.append(
            (out_dir / "pattern-a4.pdf").read_bytes()
            + (out_dir / "pattern-letter.pdf").read_bytes()
        )
    assert outputs[0] == outputs[1]
