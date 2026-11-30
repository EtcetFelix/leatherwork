"""Lap, fold-over and sandwich Seams: each side's Allowance beyond its Stitch Line, its strain,
and what the Pattern, Build Sheet and scene make of it (ADR 0007)."""

import json
import math
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.hat import allowance_hat
from tests.helpers import (
    hole_centres,
    layer_paths,
    piece,
    render_build_sheet,
    run_cli,
    section,
    step_blocks,
    two_piece_seam,
    write_design,
)


def _results(tmp_path: Path, text: str, check: str) -> list[dict[str, object]]:
    report = json.loads(run_cli("check", write_design(tmp_path, text), "--json").out)
    return [r for r in report["results"] if r["check"] == check]


def sandwich(edges: str) -> str:
    return f"""\
name: test item
material: {{tannage: vegetable, weight_oz: 3, temper: firm}}
pieces:
{piece("upper", 100, 60)}{piece("under", 100, 60)}{piece("tab", 100, 60)}stitching:
  pitch: 3.38
  seams:
    - name: tab
      kind: sandwich
      edges: [{edges}]
"""


THREE = "{piece: tab, edge: left}, {piece: upper, edge: right}, {piece: under, edge: right}"


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        (
            sandwich("{piece: tab, edge: left}, {piece: upper, edge: right}"),
            "a sandwich Seam names its flange, then at least two layers",
        ),
        (
            two_piece_seam("      kind: lap\n").replace(
                "{piece: back, edge: left}]",
                "{piece: back, edge: left}, {piece: back, edge: right}]",
            ),
            "a lap Seam joins exactly two edges",
        ),
    ],
)
def test_a_seam_of_the_wrong_edge_count_for_its_kind_is_an_invalid_design(
    tmp_path: Path, text: str, reason: str
) -> None:
    result = run_cli("check", write_design(tmp_path, text))

    assert result.code == 2
    assert reason in result.err


def disc(name: str, r: float) -> str:
    return f"""\
  - name: {name}
    outline:
      start: [{r}, 0]
      segments:
        - {{type: arc, to: [{-r}, 0], radius: {r}, clockwise: true, edge: edge}}
        - {{type: arc, to: [{r}, 0], radius: {r}, clockwise: true, edge: edge}}
"""


def folded_discs(r: float, offset: float) -> str:
    return f"""\
name: test item
material: {{tannage: vegetable, weight_oz: 3, temper: firm}}
pieces:
{disc("top", r)}{disc("lining", r)}stitching:
  pitch: 3.38
  seams:
    - name: round
      kind: fold-over
      offset: {offset}
      edges: [{{piece: top, edge: edge}}, {{piece: lining, edge: edge}}]
"""


@settings(deadline=None, max_examples=25)
@given(r=st.floats(30, 200), offset=st.floats(3.2, 4.8))
def test_a_closed_edge_allowance_is_strained_2pi_e_over_its_perimeter(
    tmp_path_factory: pytest.TempPathFactory, r: float, offset: float
) -> None:
    perimeter = 2 * math.pi * r
    [result] = _results(tmp_path_factory.mktemp("d"), folded_discs(r, offset), "seam-allowance")

    strain = float(str(result["message"]).split("strained ")[1].split("%")[0])
    assert strain == pytest.approx(2 * math.pi * offset / perimeter * 100, abs=0.006)
    assert result["blocking"] is True
    assert result["passed"] is (strain <= 5)


def test_a_straight_lap_carries_no_strain_and_passes(tmp_path: Path) -> None:
    [result] = _results(tmp_path, two_piece_seam("      kind: lap\n"), "seam-allowance")

    assert result["passed"] is True
    assert "Seam 'side' (lap): 3.20 mm Allowance strained 0.00%" in str(result["message"])


@settings(deadline=None, max_examples=15)
@given(height=st.floats(70, 200))
def test_a_laps_two_hole_rows_coincide(
    tmp_path_factory: pytest.TempPathFactory, height: float
) -> None:
    out = tmp_path_factory.mktemp("d")
    text = two_piece_seam("      kind: lap\n", height, height)

    result = run_cli("render", write_design(out, text), "-o", out / "out")

    assert result.code == 0, result.err
    holes = hole_centres(out / "out" / "pattern.svg")
    front = sorted(y for x, y in holes if x < 115)
    back = sorted(y for x, y in holes if x > 115)
    assert front == pytest.approx(back, abs=0.01)


def _vertical_guides(svg: Path) -> list[float]:
    """x of every long vertical straight line on GUIDE."""
    return sorted(
        round(path.points[0][0], 2)
        for path in layer_paths(svg, "GUIDE")
        if len(path.points) == 2
        and abs(path.points[0][0] - path.points[1][0]) < 0.01
        and abs(path.points[0][1] - path.points[1][1]) > 20
    )


@pytest.mark.parametrize(
    ("kind", "lines"),
    [
        # front's right edge is x = 110, back's left x = 120; 2 x 3 oz stack 2.4 mm, offset 3.2.
        ("lap", [103.6, 126.4]),  # where the other side's edge lands, 2 offsets in
        ("fold-over", [106.8]),  # front turned at its Stitch Line
    ],
)
def test_the_pattern_draws_the_allowance_line_on_guide(
    tmp_path: Path, kind: str, lines: list[float]
) -> None:
    out = tmp_path / "out"
    text = two_piece_seam(f"      kind: {kind}\n")

    assert run_cli("render", write_design(tmp_path, text), "-o", out).code == 0
    assert _vertical_guides(out / "pattern.svg") == lines


def _steps(tmp_path: Path, text: str) -> dict[str, str]:
    return dict(step_blocks(render_build_sheet(tmp_path, text)))


def test_a_lap_is_skived_then_glued_over_its_partner_and_punched_together(
    tmp_path: Path,
) -> None:
    steps = _steps(tmp_path, two_piece_seam("      kind: lap\n"))

    skive = steps["Skive the Allowances"]
    assert "leatherworker.net/forum/topic/58680" in skive
    assert (
        "Seam 'side': skive the end of front:right to half its thickness for 6.40 mm, the "
        "overlap." in skive
    )
    glue = steps["Glue the Seams"]
    assert (
        "Seam 'side' (front:right, back:left): lap front:right over back:left, its edge on the "
        "dashed line 6.40 mm in, so the Stitch Lines lie on each other; glue the overlap." in glue
    )
    assert "Seam 'side': 17 holes." in steps["Punch the stitch holes"]
    # Saddle stitched along the longer Stitch Line, 4x: 53.6 mm x 4 + a 200 mm tail.
    assert "Seam 'side': 414 mm of thread." in steps["Saddle stitch"]


def test_the_stitching_section_reports_each_allowance_and_its_strain(tmp_path: Path) -> None:
    sheet = render_build_sheet(tmp_path, round_sandwich())

    assert (
        "Seam 'flange' (sandwich): its 3.60 mm Allowance beyond the Stitch Line is strained "
        "4.00% (allowed 5%), saddle stitched through every layer." in section(sheet, "Stitching")
    )


def test_a_fold_over_side_is_skived_dampened_and_folded_on_its_guide_line(
    tmp_path: Path,
) -> None:
    steps = _steps(tmp_path, two_piece_seam("      kind: fold-over\n"))

    skive = steps["Skive the Allowances"]
    assert (
        "Seam 'side': skive front:right's Allowance to half its thickness for 6.40 mm, twice "
        "the fold." in skive
    )
    assert (
        "Seam 'side': dampen front:right's Allowance and fold it along the dashed line onto "
        "back:left." in skive
    )
    assert "sites.google.com/site/leatherlearn" in skive
    punch = steps["Punch the stitch holes"]
    assert "Seam 'side' (fold-over): punch each side on its own" in punch
    assert "Seam 'side': 414 mm of thread." in steps["Saddle stitch"]


def test_a_sandwich_flange_is_notched_provisionally_and_stitched_through_every_layer(
    tmp_path: Path,
) -> None:
    steps = _steps(tmp_path, round_sandwich())

    skive = steps["Skive the Allowances"]
    assert (
        "Seam 'flange': fold tab:left's flange out along the dashed line, between "
        "upper:opening, under:opening." in skive
    )
    # Three 3 oz layers stack 3.6 mm, the offset; the openings strain 3.6 / 90 mm (2 pi e / P).
    assert (
        "Seam 'flange': notch tab:left's flange, strained 4.00%, every few holes so it lies "
        "flat (**Provisional**: method not sourced; verify on a Mock-up)" in skive
    )
    assert (
        "Seam 'flange' (sandwich): punch each side on its own" in (steps["Punch the stitch holes"])
    )


def test_a_straight_sandwich_flange_needs_no_notching(tmp_path: Path) -> None:
    steps = _steps(tmp_path, sandwich(THREE))

    assert "notch" not in steps["Skive the Allowances"]


def ring(name: str, outer: float, inner: float) -> str:
    return (
        disc(name, outer).replace("edge: edge", "edge: rim")
        + f"""\
    cutouts:
      - start: [{inner}, 0]
        segments:
          - {{type: arc, to: [{-inner}, 0], radius: {inner}, clockwise: true, edge: opening}}
          - {{type: arc, to: [{inner}, 0], radius: {inner}, clockwise: true, edge: opening}}
"""
    )


def round_sandwich() -> str:
    """A strip's edge turned out as a flange between a doubled ring, two Pieces cut alike with
    a stacked Seam on their rims (ADR 0007); the strip is as long as the openings' Stitch
    Lines, 2 pi (90 + 3.6) mm, plus its corners' insets."""
    flange = (
        "{piece: tab, edge: left}, {piece: upper, edge: opening}, {piece: under, edge: opening}"
    )
    return f"""\
name: test item
material: {{tannage: vegetable, weight_oz: 3, temper: firm}}
pieces:
{piece("tab", 40, 595.3)}{ring("upper", 130, 90)}{ring("under", 130, 90)}stitching:
  pitch: 3.38
  seams:
    - name: flange
      kind: sandwich
      edges: [{flange}]
    - name: rim
      edges: [{{piece: upper, edge: rim}}, {{piece: under, edge: rim}}]
"""


def test_a_hat_with_turned_seams_reports_the_researchs_strains_and_refuses_its_3d(
    tmp_path: Path,
) -> None:
    text = allowance_hat()

    strains = {
        str(r["message"]).split("'")[1]: str(r["message"]).split("strained ")[1].split(" on")[0]
        for r in _results(tmp_path, text, "seam-allowance")
    }
    # docs/research/05 §7.5: about 5% on the crown top, 4.4% on the brim for e = 4 mm; here
    # 2 pi x 3.2 mm over the 507 mm crown, 2 pi x 4.2 mm over the 570 mm opening.
    assert strains == {"back": "0.00%", "crown": "3.96%", "brim": "4.63%"}
    [assembly] = _results(tmp_path, text, "assembly")
    assert (assembly["blocking"], assembly["passed"]) == (True, False)
    assert "Seam 'back' is a lap Seam; the scene does not lay lap" in str(assembly["message"])


@pytest.mark.parametrize("kind", ["lap", "fold-over"])
def test_the_assembly_check_warns_and_the_scene_refuses_a_flat_item_with_a_turned_or_lapped_seam(
    tmp_path: Path, kind: str
) -> None:
    text = two_piece_seam(f"      kind: {kind}\n") + "layer_order: [back, front]\n"
    [assembly] = _results(tmp_path, text, "assembly")

    result = run_cli("scene", write_design(tmp_path, text), "-o", tmp_path / "scene.json")

    assert (assembly["blocking"], assembly["passed"]) == (False, False)
    assert f"Seam 'side' is a {kind} Seam" in str(assembly["message"])
    assert result.code == 2
    assert f"Seam 'side' is a {kind} Seam; the scene does not lay lap, fold-over or" in result.err
