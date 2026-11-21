import math
import tempfile
from dataclasses import dataclass
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.helpers import (
    extent,
    layer_path_extents,
    layer_paths,
    pattern_sheets,
    run_cli,
    write_design,
)

HALF_ROUND_END = """\
name: test item
pieces:
  - name: tab
    outline:
      start: [0, 0]
      segments:
        - {type: line, to: [100, 0]}
        - {type: arc, to: [100, 40], radius: 20, clockwise: true}
        - {type: line, to: [0, 40]}
        - {type: line, to: [0, 0]}
"""


def rounded_rectangle(width: float, height: float, radii: tuple[float, float, float, float]) -> str:
    """Corner radii in order: top-right, bottom-right, bottom-left, top-left (the start)."""
    tr, br, bl, tl = radii
    return f"""\
name: test item
pieces:
  - name: front
    outline:
      start: [0, 0]
      segments:
        - {{type: line, to: [{width}, 0], corner_radius: {tr}}}
        - {{type: line, to: [{width}, {height}], corner_radius: {br}}}
        - {{type: line, to: [0, {height}], corner_radius: {bl}}}
        - {{type: line, to: [0, 0], corner_radius: {tl}}}
"""


def test_corner_radius_rounds_each_corner_without_changing_size(tmp_path: Path) -> None:
    out_dir = tmp_path / "out"
    design = write_design(tmp_path, rounded_rectangle(100, 60, (10, 10, 10, 10)))

    result = run_cli("render", design, "-o", out_dir)

    assert result.code == 0, result.err
    assert layer_path_extents(out_dir / "pattern.svg", "CUT") == [pytest.approx((100.0, 60.0))]
    [path] = layer_paths(out_dir / "pattern.svg", "CUT")
    assert path.closed
    xs, ys = [x for x, _ in path.points], [y for _, y in path.points]
    sharp_corners = [(x, y) for x in (min(xs), max(xs)) for y in (min(ys), max(ys))]
    # A 10 mm radius pulls the outline 10 * (sqrt(2) - 1) ~ 4.14 mm away from each sharp corner.
    for corner in sharp_corners:
        nearest = min(math.dist(corner, p) for p in path.points)
        assert nearest == pytest.approx(10 * (math.sqrt(2) - 1), abs=0.01)


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        (rounded_rectangle(100, 60, (40, 30, 0.5, 0.5)), "segments.1: its corner radii need"),
        (
            HALF_ROUND_END.replace("radius: 20", "radius: 10"),
            "segments.1.radius: 10.0 mm is too small to span 40.000 mm",
        ),
        (
            HALF_ROUND_END.replace("[100, 0]}", "[100, 0], corner_radius: 5}"),
            "segments.0.corner_radius: only a corner between two lines rounds",
        ),
    ],
)
def test_curves_that_cannot_fit_are_rejected(tmp_path: Path, text: str, reason: str) -> None:
    result = run_cli("check", write_design(tmp_path, text))

    assert result.code == 2
    assert "pieces.0.outline: " in result.err
    assert reason in result.err


@dataclass(frozen=True)
class GeneratedOutline:
    design: str
    width: float
    height: float


def _corner(radius: float) -> str:
    return f", corner_radius: {radius}" if radius else ""


@st.composite
def outlines(draw: st.DrawFn) -> GeneratedOutline:
    """A box whose corners may be rounded and whose top edge may bulge outward as an arc."""
    mm = st.floats(min_value=10, max_value=300).map(lambda v: round(v, 2))
    w, h = draw(mm), draw(mm)
    x0, y0 = (
        draw(st.floats(min_value=-500, max_value=500).map(lambda v: round(v, 2))) for _ in "xy"
    )
    radius = st.one_of(
        st.just(0.0), st.floats(min_value=0.5, max_value=min(w, h) / 2).map(lambda v: round(v, 2))
    )
    tr, br, bl, tl = (draw(radius) for _ in range(4))
    height = h
    if draw(st.booleans()):
        top_radius = draw(
            st.floats(min_value=w / 2 + 0.01, max_value=4 * w).map(lambda v: round(v, 2))
        )
        top = f"{{type: arc, to: [{x0 + w}, {y0}], radius: {top_radius}, clockwise: true}}"
        tr = tl = 0.0
        height += top_radius - math.sqrt(top_radius**2 - (w / 2) ** 2)
    else:
        top = f"{{type: line, to: [{x0 + w}, {y0}]{_corner(tr)}}}"
    design = f"""\
name: generated
pieces:
  - name: piece
    outline:
      start: [{x0}, {y0}]
      segments:
        - {top}
        - {{type: line, to: [{x0 + w}, {y0 + h}]{_corner(br)}}}
        - {{type: line, to: [{x0}, {y0 + h}]{_corner(bl)}}}
        - {{type: line, to: [{x0}, {y0}]{_corner(tl)}}}
"""
    return GeneratedOutline(design, w, height)


@settings(max_examples=50, deadline=None)
@given(outline=outlines())
def test_generated_outlines_render_closed_true_size_and_deterministic(
    outline: GeneratedOutline,
) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        design = write_design(Path(tmp), outline.design)
        first, second = Path(tmp) / "a", Path(tmp) / "b"

        assert run_cli("render", design, "-o", first).code == 0
        assert run_cli("render", design, "-o", second).code == 0

        [path] = layer_paths(first / "pattern.svg", "CUT")
        assert path.closed
        [(w, h)] = layer_path_extents(first / "pattern.svg", "CUT")
        assert w == pytest.approx(outline.width, abs=0.01)
        assert h == pytest.approx(outline.height, abs=0.01)
        assert (first / "pattern.svg").read_bytes() == (second / "pattern.svg").read_bytes()


def test_segments_can_be_named_as_edges_once_per_piece(tmp_path: Path) -> None:
    named = HALF_ROUND_END.replace("[100, 0]}", "[100, 0], edge: top}").replace(
        "clockwise: true}", "clockwise: true, edge: end}"
    )
    duplicated = named.replace("edge: end", "edge: top")

    assert run_cli("check", write_design(tmp_path, named)).code == 0
    result = run_cli("check", write_design(tmp_path, duplicated))
    assert result.code == 2
    assert "segments.1.edge: 'top' is already the name of segments.0" in result.err


def test_bezier_segments_are_rejected_with_a_reason(tmp_path: Path) -> None:
    text = HALF_ROUND_END.replace(
        "{type: arc, to: [100, 40], radius: 20, clockwise: true}",
        "{type: bezier, to: [100, 40], control: [120, 20]}",
    )

    result = run_cli("check", write_design(tmp_path, text))

    assert result.code == 2
    assert "pieces.0.outline.segments.1: " in result.err
    assert "Bézier curves are not supported" in result.err


def test_arc_segment_renders_at_true_scale(tmp_path: Path) -> None:
    out_dir = tmp_path / "out"

    result = run_cli("render", write_design(tmp_path, HALF_ROUND_END), "-o", out_dir)

    assert result.code == 0, result.err
    assert layer_path_extents(out_dir / "pattern.svg", "CUT") == [pytest.approx((120.0, 40.0))]
    [path] = layer_paths(out_dir / "pattern.svg", "CUT")
    assert path.closed


def test_pdf_draws_arcs_at_1_to_1_and_carries_the_labels(tmp_path: Path) -> None:
    out_dir = tmp_path / "out"
    assert run_cli("render", write_design(tmp_path, HALF_ROUND_END), "-o", out_dir).code == 0

    [page] = pattern_sheets(out_dir / "pattern-a4.pdf")

    pieces = [extent(points) for tag, points in page.paths if tag == "CUT"]
    assert pytest.approx((120.0, 40.0), abs=0.01) in pieces
    assert {"tab", "Cut 1"} <= set(page.texts)


def test_mockup_sheet_check_measures_how_far_arcs_bulge(tmp_path: Path) -> None:
    result = run_cli("check", write_design(tmp_path, HALF_ROUND_END))

    assert "mockup-sheet: Piece 'tab' (120.0 x 40.0 mm)" in result.out


@pytest.mark.parametrize(
    ("design", "area"),
    [
        # 100 x 40 box plus a half disc of radius 20: 4000 + 200 pi mm2.
        (HALF_ROUND_END, "| tab | 46.3 cm² (0.05 ft²) |"),
        # 100 x 60 box minus four corners of (1 - pi / 4) * 10^2 mm2 each.
        (rounded_rectangle(100, 60, (10, 10, 10, 10)), "| front | 59.1 cm² (0.06 ft²) |"),
    ],
)
def test_build_sheet_area_follows_arcs_and_rounded_corners(
    tmp_path: Path, design: str, area: str
) -> None:
    out_dir = tmp_path / "out"
    assert run_cli("render", write_design(tmp_path, design), "-o", out_dir).code == 0

    assert area in (out_dir / "build-sheet.md").read_text()
