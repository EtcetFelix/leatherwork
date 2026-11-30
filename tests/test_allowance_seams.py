"""Lap, fold-over and sandwich Seams: each side's Allowance beyond its Stitch Line, its strain,
and what the Pattern, Build Sheet and scene make of it (ADR 0007)."""

import json
import math
from pathlib import Path
from typing import Any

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
from tests.test_wrap import length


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


def test_a_strain_that_reports_as_the_limit_passes(tmp_path: Path) -> None:
    # 4.8 / 95.999 is 5.00005%: the Check judges the 5.00% it reports, not a hidden digit.
    [result] = _results(tmp_path, folded_discs(95.999, 4.8), "seam-allowance")

    assert "strained 5.00%" in str(result["message"])
    assert result["passed"] is True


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
    assert "Seam 'back' is a lap Seam; on an Item with a wrapped Piece" in str(assembly["message"])


def rectangle(name: str, x0: float, width: float, height: float) -> str:
    """A rectangle from x = `x0`, its right edge `right` and left edge `left`."""
    x1 = x0 + width
    return f"""\
  - name: {name}
    outline:
      start: [{x0}, 0]
      segments:
        - {{type: line, to: [{x1}, 0]}}
        - {{type: line, to: [{x1}, {height}], edge: right}}
        - {{type: line, to: [{x0}, {height}]}}
        - {{type: line, to: [{x0}, 0], edge: left}}
"""


def laid(kind: str, order: str = "[back, front]", overlap: float = 6.4, oz: float = 3) -> str:
    """front's right edge joined to back's left by a `kind` Seam, the two drawn where they lie
    once joined: at 3 oz the 3.2 mm offset puts both Stitch Lines at x = 96.8 when they overlap
    by 6.4 mm."""
    return f"""\
name: test item
material: {{tannage: vegetable, weight_oz: {oz}, temper: firm}}
layer_order: {order}
pieces:
{rectangle("front", 0, 100, 60)}{rectangle("back", 100 - overlap, 100, 60)}stitching:
  pitch: 3.38
  seams:
    - name: side
      kind: {kind}
      edges: [{{piece: front, edge: right}}, {{piece: back, edge: left}}]
"""


def flat_scene(tmp_path: Path, text: str) -> dict[str, Any]:
    out = tmp_path / "scene.json"
    result = run_cli("scene", write_design(tmp_path, text), "-o", out)
    assert result.code == 0, result.err
    return json.loads(out.read_text())


def by_name(data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {p["name"]: p for p in data["pieces"]}


def test_a_flat_lap_lays_its_lapping_piece_over_the_other_stitched_through_both(
    tmp_path: Path,
) -> None:
    data = flat_scene(tmp_path, laid("lap"))

    pieces = by_name(data)
    assert pieces["back"]["assembled"]["z"] == 0
    assert pieces["front"]["assembled"]["z"] == pytest.approx(1.2)
    [run] = data["stitch_runs"]
    assert run["stitch"] == "saddle"
    # Through both: on front's top face, under back's bottom face, at x = 96.8.
    assert {(p[0], p[2]) for p in run["front"]} == {(96.8, 2.4)}
    assert {(p[0], p[2]) for p in run["back"]} == {(96.8, 0.0)}


def test_a_flat_item_not_drawn_where_its_lap_lies_is_refused_saying_how_to_draw_it(
    tmp_path: Path,
) -> None:
    text = laid("lap", overlap=0)
    [assembly] = _results(tmp_path, text, "assembly")

    result = run_cli("scene", write_design(tmp_path, text), "-o", tmp_path / "scene.json")

    assert (assembly["blocking"], assembly["passed"]) == (False, False)
    assert result.code == 2
    reason = (
        "Seam 'side': front:right's Stitch Line lies 6.40 mm off back:left's in the Design; a "
        "flat Item is laid as drawn, so draw front where it lies once joined, its Stitch Line "
        "on back:left's"
    )
    assert reason in result.err
    assert reason in str(assembly["message"])


@pytest.mark.parametrize(
    ("kind", "order", "reason"),
    [
        ("lap", "[front, back]", "front laps over back; list front after back in layer_order"),
        (
            "fold-over",
            "[front, back]",
            "front's Allowance turns onto back; list front straight after back in layer_order",
        ),
    ],
)
def test_a_flat_item_whose_layer_order_puts_the_allowance_on_the_wrong_side_is_refused(
    tmp_path: Path, kind: str, order: str, reason: str
) -> None:
    result = run_cli("scene", write_design(tmp_path, laid(kind, order)), "-o", tmp_path / "s.json")

    assert result.code == 2
    assert f"Seam 'side': {reason}" in result.err


def folds(data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    [step] = [s for s in data["steps"] if s["title"] == "Skive the Allowances"]
    return {fold["name"]: fold for fold in step["folds"]}


def test_a_flat_fold_over_turns_its_allowance_under_itself_onto_the_other_piece_edge_to_edge(
    tmp_path: Path,
) -> None:
    data = flat_scene(tmp_path, laid("fold-over"))

    front = by_name(data)["front"]
    # front lies on its own turned Allowance, which lies on back (1.2 mm each).
    assert front["assembled"]["z"] == pytest.approx(2.4)
    # Its leather left flat ends at the fold, its Stitch Line at x = 96.8.
    assert max(x for x, _ in front["body"][0]) == pytest.approx(96.8)
    [allowance] = front["allowances"]
    assert allowance["name"] == "front:right Allowance"
    flat = allowance["rulings"]
    assert {(p[0], p[2]) for ruling in flat for p in ruling} == {(96.8, 0.6), (100, 0.6)}
    moments = folds(data)["front:right Allowance"]["moments"]
    # Turned right under, its edge on back's edge at x = 93.6, flat on back's top face.
    assert {(round(p[0], 4), p[2]) for ruling in moments[-1] for p in ruling} == {
        (96.8, -0.6),
        (93.6, -0.6),
    }
    [run] = data["stitch_runs"]
    assert {(p[0], p[2]) for p in run["front"]} == {(96.8, 3.6)}
    assert {(p[0], p[2]) for p in run["back"]} == {(96.8, 0.0)}


@st.composite
def fold_overs(draw: st.DrawFn) -> tuple[str, float]:
    """Flat fold-over Items drawn where they lie, and the strain their Allowance takes up: a
    straight join of two panels (none), or a disc turned onto a lining cut alike (2 pi e / P,
    ADR 0007)."""
    oz = draw(st.floats(1, 6))
    offset = min(4.8, max(3.2, 2 * oz * 0.4))
    if draw(st.booleans()):
        return laid("fold-over", overlap=2 * offset, oz=oz), 0.0
    r = draw(st.floats(30, 150))
    text = folded_discs(r, offset).replace("pieces:\n", "layer_order: [lining, top]\npieces:\n")
    return text, offset / r


def inside(point: tuple[float, float], polygon: list[list[float]]) -> bool:
    x, y = point
    crossings = 0
    for (ax, ay), (bx, by) in zip(polygon, polygon[1:] + polygon[:1], strict=True):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            crossings += 1
    return crossings % 2 == 1


@settings(deadline=None, max_examples=12)
@given(item=fold_overs())
def test_a_turning_allowance_keeps_its_lengths_and_passes_through_no_piece(
    tmp_path_factory: pytest.TempPathFactory, item: tuple[str, float]
) -> None:
    text, strain = item
    data = flat_scene(tmp_path_factory.mktemp("d"), text)
    [piece] = [p for p in data["pieces"] if p["allowances"]]
    [other] = [p for p in data["pieces"] if p is not piece]
    [allowance] = piece["allowances"]
    half = piece["thickness"] / 2
    flat = allowance["rulings"]

    moments = folds(data)[allowance["name"]]["moments"]
    for shape in moments:
        for was, now in zip(flat, shape, strict=True):
            assert math.dist(*now) == pytest.approx(math.dist(*was), abs=1e-3)
        for row in (0, 1):
            before, after = (length([ruling[row] for ruling in s]) for s in (flat, shape))
            # The edge comes in by twice the offset through the fold: twice the strain.
            assert abs(after - before) <= 2 * strain * before + 0.01
        for (cx, cy, ch), (ex, ey, eh) in shape:
            for t in (0, 0.25, 0.5, 0.75, 1):
                x, y, h = cx + t * (ex - cx), cy + t * (ey - cy), ch + t * (eh - ch)
                if inside((x, -y), piece["body"][0]):
                    assert h <= -half + 1e-4, "inside its own Piece"
    # Flat under its Piece, on the other one's top face.
    bottom = piece["assembled"]["z"] + min(p[2] for ruling in moments[-1] for p in ruling) - half
    # Four heights, each written to 0.1 micron.
    assert bottom == pytest.approx(other["assembled"]["z"] + other["thickness"], abs=2.5e-4)


def sandwiched(order: str = "[under, tab, upper]", tab_x: float = 92.8) -> str:
    """tab's left edge sandwiched between a doubled panel's right edges, tab drawn where it
    lies: three 3 oz layers make the offset 3.6 mm, so its flange reaches 7.2 mm in."""
    edges = "{piece: tab, edge: left}, {piece: upper, edge: right}, {piece: under, edge: right}"
    return f"""\
name: test item
material: {{tannage: vegetable, weight_oz: 3, temper: firm}}
layer_order: {order}
pieces:
{rectangle("upper", 0, 100, 60)}{rectangle("under", 0, 100, 60)}{rectangle("tab", tab_x, 40, 60)}\
stitching:
  pitch: 3.38
  seams:
    - name: flange
      kind: sandwich
      edges: [{edges}]
"""


def test_a_flat_sandwich_lays_its_flange_between_the_layers_stitched_through_all_three(
    tmp_path: Path,
) -> None:
    data = flat_scene(tmp_path, sandwiched())

    assert {p["name"]: p["assembled"]["z"] for p in data["pieces"]} == pytest.approx(
        {"under": 0, "tab": 1.2, "upper": 2.4}
    )
    [run] = data["stitch_runs"]
    assert {(p[0], p[2]) for p in run["front"]} == {(96.4, 3.6)}
    assert {(p[0], p[2]) for p in run["back"]} == {(96.4, 0.0)}


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        (sandwiched(tab_x=100), "tab:left's Stitch Line lies 7.20 mm off upper:right's"),
        (
            sandwiched("[tab, under, upper]"),
            "tab's flange lies between the layers; list it between upper and under in layer_order",
        ),
    ],
)
def test_a_flat_sandwich_not_drawn_or_ordered_as_it_lies_is_refused(
    tmp_path: Path, text: str, reason: str
) -> None:
    result = run_cli("scene", write_design(tmp_path, text), "-o", tmp_path / "s.json")

    assert result.code == 2
    assert f"Seam 'flange': {reason}" in result.err
