import tempfile
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tests.helpers import layer_path_extents, rectangle_design, run_cli, write_design

dimension_mm = st.floats(min_value=1, max_value=500, allow_nan=False).map(lambda v: round(v, 2))


def test_render_writes_true_scale_rectangle_on_cut_layer(tmp_path: Path) -> None:
    design = write_design(tmp_path, rectangle_design(100, 60))
    out_dir = tmp_path / "out"

    result = run_cli("render", design, "-o", out_dir)

    assert result.code == 0, result.err
    assert layer_path_extents(out_dir / "pattern.svg", "CUT") == [pytest.approx((100.0, 60.0))]


def test_svg_has_named_laser_layers(tmp_path: Path) -> None:
    out_dir = tmp_path / "out"
    run_cli("render", write_design(tmp_path, rectangle_design(85.6, 53.98)), "-o", out_dir)

    svg = (out_dir / "pattern.svg").read_text()
    for layer in ("CUT", "SCORE", "ENGRAVE", "GUIDE"):
        assert f'id="{layer}" inkscape:label="{layer}" inkscape:groupmode="layer"' in svg


@given(width=dimension_mm, height=dimension_mm)
def test_rendered_piece_dimensions_match_the_design(width: float, height: float) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        out_dir = Path(tmp) / "out"
        run_cli("render", write_design(Path(tmp), rectangle_design(width, height)), "-o", out_dir)

        [(w, h)] = layer_path_extents(out_dir / "pattern.svg", "CUT")
        assert w == pytest.approx(width, abs=0.001)
        assert h == pytest.approx(height, abs=0.001)


@given(width=dimension_mm, height=dimension_mm)
def test_rendering_the_same_design_twice_is_byte_identical(width: float, height: float) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        material = "material: {tannage: vegetable, weight_oz: 3, temper: firm}\n"
        design = write_design(Path(tmp), material + rectangle_design(width, height))
        first, second = Path(tmp) / "a", Path(tmp) / "b"

        assert run_cli("render", design, "-o", first).code == 0
        assert run_cli("render", design, "-o", second).code == 0

        for name in (
            "pattern.svg",
            "pattern-a4.pdf",
            "pattern-letter.pdf",
            "build-sheet.md",
            "mockup-checklist.md",
        ):
            assert (first / name).read_bytes() == (second / name).read_bytes()
