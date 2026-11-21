import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from leatherwork.renderers import pattern, pdf
from tests.helpers import extent, pattern_sheets, read_pdf, rectangle_design, run_cli, write_design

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
    pages = pattern_sheets(render(tmp_path, rectangle_design(100, 60)) / name)

    assert len(pages) == 1
    assert (pages[0].width_mm, pages[0].height_mm) == pytest.approx(paper, abs=0.01)


def test_pdf_draws_the_piece_at_1_to_1(tmp_path: Path) -> None:
    [page] = pattern_sheets(render(tmp_path, rectangle_design(100, 60)) / "pattern-a4.pdf")

    pieces = [extent(points) for tag, points in page.paths if tag == "CUT"]
    assert pytest.approx((100.0, 60.0), abs=0.01) in pieces


def _boxes(page: Any, tag: str) -> list[tuple[float, float, float, float]]:
    return [
        (
            min(x for x, _ in pts),
            min(y for _, y in pts),
            max(x for x, _ in pts),
            max(y for _, y in pts),
        )
        for t, pts in page.paths
        if t == tag
    ]


def _inside(point: tuple[float, float], box: tuple[float, float, float, float]) -> bool:
    return box[0] < point[0] < box[2] and box[1] < point[1] < box[3]


@pytest.mark.parametrize("name", ["pattern-a4.pdf", "pattern-letter.pdf"])
def test_every_sheet_has_a_25_mm_and_a_1_in_test_square(tmp_path: Path, name: str) -> None:
    pages = pattern_sheets(render(tmp_path, rectangle_design(400, 300)) / name)

    assert len(pages) > 1
    for page in pages:
        squares = sorted(extent(points) for tag, points in page.paths if tag == "TestSquare")
        assert squares == [
            pytest.approx((25.0, 25.0), abs=0.005),
            pytest.approx((25.4, 25.4), abs=0.005),
        ]
        mm_box, inch_box = sorted(_boxes(page, "TestSquare"), key=lambda b: b[2] - b[0])
        assert mm_box[2] < inch_box[0] or inch_box[2] < mm_box[0], "squares overlap"
        origins = dict(page.text_origins)
        assert _inside(origins["25 mm"], mm_box)
        assert _inside(origins["1 in"], inch_box)
        # Every other line of text (the sheet label) sits clear above both squares; page y is up.
        top = max(mm_box[3], inch_box[3])
        for text, (_, y) in page.text_origins:
            if text not in ("25 mm", "1 in"):
                assert y > top + 1, text


@pytest.mark.parametrize(("name", "sheets"), [("pattern-a4.pdf", 4), ("pattern-letter.pdf", 4)])
def test_large_piece_tiles_with_alignment_marks_on_every_sheet(
    tmp_path: Path, name: str, sheets: int
) -> None:
    # 250 x 300 mm is over both windows (A4 190 x 242, Letter 195.9 x 224.4) both ways: 2 x 2.
    pages = pattern_sheets(render(tmp_path, rectangle_design(250, 300)) / name)

    assert len(pages) == sheets
    for page in pages:
        assert any(tag == "AlignmentMarks" for tag, _ in page.paths)


def test_single_sheet_pattern_has_no_alignment_marks(tmp_path: Path) -> None:
    [page] = pattern_sheets(render(tmp_path, rectangle_design(100, 60)) / "pattern-a4.pdf")

    assert not any(tag == "AlignmentMarks" for tag, _ in page.paths)


def test_tiled_sheets_together_show_the_whole_piece_at_1_to_1(tmp_path: Path) -> None:
    pages = pattern_sheets(render(tmp_path, rectangle_design(250, 300)) / "pattern-a4.pdf")

    # The clipped outline is drawn whole on each sheet; sheet offsets put it back in place.
    for page in pages:
        pieces = [extent(points) for tag, points in page.paths if tag == "CUT"]
        assert pytest.approx((250.0, 300.0), abs=0.01) in pieces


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


def two_pieces(width: float, height: float) -> str:
    second = rectangle_design(width, height, name="back").split("pieces:\n", 1)[1]
    return rectangle_design(width, height) + second


@pytest.mark.parametrize("name", ["pattern-a4.pdf", "pattern-letter.pdf"])
def test_pieces_that_fit_a_sheet_are_placed_whole_not_split(tmp_path: Path, name: str) -> None:
    # Side by side (310 mm) they are wider than a sheet; stacked they fit one sheet whole.
    [page] = pattern_sheets(render(tmp_path, two_pieces(150, 100)) / name)

    pieces = [extent(points) for tag, points in page.paths if tag == "CUT"]
    assert sum(p == pytest.approx((150.0, 100.0), abs=0.01) for p in pieces) == 2


def test_check_7_measures_the_printed_square_so_a_scaled_sheet_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A writer bug that scales everything on the sheet by 1% must fail the test square.
    real = pattern.render_pdf

    def scaled(design: Any, paper: pdf.Paper) -> bytes:
        return real(design, paper).replace(b"stream\n", b"stream\n1.01 0 0 1.01 0 0 cm\n")

    monkeypatch.setattr(pattern, "render_pdf", scaled)

    result = run_cli("check", write_design(tmp_path, rectangle_design(100, 60)))

    assert result.code == 1
    assert (
        "FAIL [blocking] test-square: A4 PDF: 0 of 1 sheets have 25.00 mm and 1 in test "
        "squares; sheet 1 measures 25.25 x 25.25 mm and 25.65 x 25.65 mm" in result.out
    )


def test_check_6_fails_a_piece_split_across_sheets_although_it_fits_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A layout bug that pushes a Piece over the edge of the printed area must fail Check 6.
    original = pdf.layout_sheets

    def shifted(drawings: list[Any], paper: pdf.Paper) -> list[list[pdf.View]]:
        return [[replace(v, x=v.x + 120) for v in sheet] for sheet in original(drawings, paper)]

    monkeypatch.setattr(pdf, "layout_sheets", shifted)

    result = run_cli("check", write_design(tmp_path, rectangle_design(100, 60)))

    assert result.code == 1
    assert (
        "FAIL [blocking] mockup-sheet: Piece 'front' (100.0 x 60.0 mm) is cut off by the "
        "edge of A4 sheet 1 although it fits on one sheet" in result.out
    )


CARD_HOLDER = Path(__file__).parent.parent / "items" / "card-holder" / "design.yaml"


def render_card_holder(tmp_path: Path) -> Path:
    result = run_cli("render", CARD_HOLDER, "-o", tmp_path)
    assert result.code == 0, result.err
    return tmp_path


@pytest.mark.parametrize("name", ["pattern-a4.pdf", "pattern-letter.pdf"])
def test_page_1_is_an_assembly_diagram_marked_not_to_scale(tmp_path: Path, name: str) -> None:
    diagram, *sheets = read_pdf(render_card_holder(tmp_path) / name)

    assert any("NOT TO SCALE" in text for text in diagram.texts)
    assert not any(tag == "TestSquare" for tag, _ in diagram.paths)
    assert sheets
    for sheet in sheets:
        assert any(tag == "TestSquare" for tag, _ in sheet.paths)


def test_assembly_diagram_shows_every_piece_and_which_edges_each_seam_joins(
    tmp_path: Path,
) -> None:
    [diagram, *_] = read_pdf(render_card_holder(tmp_path) / "pattern-a4.pdf")
    text = "\n".join(diagram.texts)

    for piece in ("back", "middle", "quick"):
        assert piece in diagram.texts
    assert "1 left upper, 2 layers: back (left upper) / middle (left upper)" in text
    assert "3 bottom, 3 layers: back (bottom) / middle (bottom) / quick (bottom)" in text
    assert "4 right lower, 3 layers: back (right lower) / middle (right lower) / quick (right)" in (
        text
    )
    # Each Seam's number is marked once on every edge it joins: 2 + 3 + 3 + 3 + 2.
    assert sorted(t for t in diagram.texts if t.isdigit()) == list("1122233344455")


def test_card_holder_passes_checks_6_and_7_with_its_diagram_page(tmp_path: Path) -> None:
    result = run_cli("check", CARD_HOLDER)

    assert result.code == 0, result.out
    assert "A4 PDF: 1 of 1 sheets have 25.00 mm and 1 in test squares" in result.out
