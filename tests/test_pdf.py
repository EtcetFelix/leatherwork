import os
import subprocess
import sys
import tempfile
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from leatherwork.renderers import pattern, pdf
from tests.helpers import (
    diagram_pages,
    extent,
    panel,
    pattern_sheets,
    read_pdf,
    rectangle_design,
    run_cli,
    write_design,
)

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

    def scaled(design: Any, paper: pdf.Paper, orientation: Any) -> pdf.Pdf:
        printed = real(design, paper, orientation)
        data = printed.data.replace(b"stream\n", b"stream\n1.01 0 0 1.01 0 0 cm\n")
        return replace(printed, data=data)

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

    assert [page.label for page in (diagram, *sheets)] == ["Diagram 1", "Sheet 1"]

    assert any("NOT TO SCALE" in text for text in diagram.texts)
    assert not any(tag == "TestSquare" for tag, _ in diagram.paths)
    assert sheets
    for sheet in sheets:
        assert any(tag == "TestSquare" for tag, _ in sheet.paths)


def test_assembly_diagram_shows_every_piece_and_which_edges_each_seam_joins(
    tmp_path: Path,
) -> None:
    [diagram] = diagram_pages(render_card_holder(tmp_path) / "pattern-a4.pdf")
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


def _first_line_y(page: Any, starts: str) -> float:
    return next(y for text, (_, y) in page.text_origins if text.startswith(starts))


def test_assembly_diagram_stacks_the_layers_with_each_pocket_between_its_layers(
    tmp_path: Path,
) -> None:
    [diagram] = diagram_pages(render_card_holder(tmp_path) / "pattern-a4.pdf")

    # Page y grows upwards, and the front layer is drawn at the top.
    back, middle, quick = (
        _first_line_y(diagram, f"layer {n}: {name}")
        for n, name in enumerate(("back", "middle", "quick"), start=1)
    )
    assert back < middle < quick
    assert back < _first_line_y(diagram, "Pocket 'main'") < middle
    assert middle < _first_line_y(diagram, "Pocket 'quick slot'") < quick


def test_without_a_layer_order_the_diagram_says_the_stacking_is_not_specified(
    tmp_path: Path,
) -> None:
    [diagram] = diagram_pages(render(tmp_path, rectangle_design(100, 60)) / "pattern-a4.pdf")

    assert any(text.startswith("Layer Order: not specified") for text in diagram.texts)
    assert not any(text.startswith("layer 1:") for text in diagram.texts)


@pytest.mark.parametrize(
    ("design", "sheets"), [(rectangle_design(100, 60), 1), (rectangle_design(250, 300), 4)]
)
def test_sheet_footer_numbers_the_sheet_and_the_pdf_page_apart(
    tmp_path: Path, design: str, sheets: int
) -> None:
    pages = read_pdf(render(tmp_path, design) / "pattern-a4.pdf")
    total = len(pages)

    for n, page in enumerate(pattern_sheets(render(tmp_path, design) / "pattern-a4.pdf"), 1):
        footer = f"A4 Pattern sheet {n} of {sheets}, PDF page {total - sheets + n} of {total}."
        assert any(text.startswith(footer) for text in page.texts), page.texts


PDF_ROUNDING_MM = 0.001
"""Operands are written to 0.0001 pt."""
YAML_WORDS = {"y", "n", "yes", "no", "on", "off", "true", "false", "null"}
NAME = st.text(alphabet="abcdefghijklmnopqrstuvwxyz", min_size=1, max_size=8).filter(
    lambda name: name not in YAML_WORDS
)
SIDES = ("top", "right", "bottom", "left")


@st.composite
def stitched_designs(draw: st.DrawFn) -> tuple[str, list[str], list[str]]:
    """Equal square panels joined by many Seams of up to every panel, optionally stacked."""
    pieces = draw(st.lists(NAME, min_size=2, max_size=8, unique=True))
    seam_names = draw(
        st.lists(
            st.lists(NAME, min_size=1, max_size=4).map(" ".join),
            min_size=1,
            max_size=40,
            unique=True,
        )
    )
    seams = ""
    for name in seam_names:
        joined = draw(st.lists(st.sampled_from(pieces), min_size=2, unique=True))
        side = draw(st.sampled_from(SIDES))
        edges = ", ".join(f"{{piece: {p}, edge: {side}}}" for p in joined)
        seams += f"    - name: {name}\n      edges: [{edges}]\n"
    order = draw(st.one_of(st.none(), st.permutations(pieces)))
    layer_order = f"layer_order: [{', '.join(order)}]\n" if order else ""
    # 6.4 + 3k mm sides hold whole 3 mm Pitches inside 3.2 mm Stitch Line offsets.
    body = "".join(panel(p, 60.4, 60.4) for p in pieces)
    text = f"name: generated\n{layer_order}pieces:\n{body}stitching:\n  pitch: 3\n  seams:\n{seams}"
    return text, pieces, seam_names


@settings(max_examples=30)
@given(generated=stitched_designs())
def test_assembly_diagram_names_every_piece_and_seam_within_the_page(
    generated: tuple[str, list[str], list[str]],
) -> None:
    text, pieces, seams = generated
    with tempfile.TemporaryDirectory() as tmp:
        out_dir = render(Path(tmp), text)
        for name in ("pattern-a4.pdf", "pattern-letter.pdf"):
            pages = diagram_pages(out_dir / name)
            shown = " ".join(t for page in pages for t in page.texts)

            for piece in pieces:
                assert any(piece in page.texts for page in pages), piece
            for seam in seams:
                assert f" {seam}, " in shown, seam
            for page in pages:
                assert any("NOT TO SCALE" in t for t in page.texts)
                for (_, (x, y)), end in zip(page.text_origins, page.text_ends, strict=True):
                    margin = pdf.SHEET_MARGIN_MM - PDF_ROUNDING_MM
                    assert margin <= x and end <= page.width_mm - margin
                    assert margin <= y <= page.height_mm - margin


def test_a_long_seam_key_continues_on_another_not_to_scale_page(tmp_path: Path) -> None:
    pieces = "".join(panel(f"layer {n}", 60.4, 60.4) for n in range(8))
    edges = ", ".join(f"{{piece: layer {n}, edge: left}}" for n in range(8))
    seams = "".join(
        f"    - name: seam number {n} with a long name\n      edges: [{edges}]\n" for n in range(40)
    )
    text = f"name: tall key\npieces:\n{pieces}stitching:\n  pitch: 3\n  seams:\n{seams}"

    pages = diagram_pages(render(tmp_path, text) / "pattern-a4.pdf")

    assert len(pages) > 1
    assert [p.label for p in pages] == [f"Diagram {n}" for n in range(1, len(pages) + 1)]
    for page in pages:
        assert any("NOT TO SCALE" in t for t in page.texts)
        assert not any(tag == "TestSquare" for tag, _ in page.paths)
