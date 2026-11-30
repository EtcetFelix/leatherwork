"""Hat vocabulary in 2D: cutouts, multi-segment and closed edges, butt Seams on curves."""

import math
import tempfile
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.hat import REGULAR_OVAL, Oval, brim, hat, oval_piece
from tests.helpers import (
    hole_centres,
    layer_paths,
    render_build_sheet,
    run_cli,
    section,
    step_blocks,
    write_design,
)

OFFSET = 3.2
"""Stitch Line offset for a 3.5 oz butt Seam: one 1.4 mm layer, so Weaver's 3.2 mm minimum."""


@st.composite
def ovals(draw: st.DrawFn) -> Oval:
    a = draw(st.floats(min_value=90, max_value=150))
    b = draw(st.floats(min_value=0.75 * a, max_value=0.95 * a))
    r1 = draw(st.floats(min_value=0.3 * b, max_value=0.95 * b))
    return Oval(a, b, r1)


def opening_to_disc(opening: Oval, brim_width: float, pitch: float) -> str:
    """A brim's head opening butt-joined round an equal oval disc: two closed edges."""
    return f"""\
name: closed seam
material: {{tannage: vegetable, weight_oz: 3.5, temper: firm}}
pieces:
{brim(opening, brim_width)}{oval_piece("disc", opening, "edge")}stitching:
  pitch: {pitch}
  seams:
    - name: round
      kind: butt
      edges: [{{piece: brim, edge: opening}}, {{piece: disc, edge: edge}}]
"""


def _loop_length(points: list[tuple[float, float]]) -> float:
    cx = sum(x for x, _ in points) / len(points)
    cy = sum(y for _, y in points) / len(points)
    ring = sorted(points, key=lambda p: math.atan2(p[1] - cy, p[0] - cx))
    return sum(math.dist(p, q) for p, q in zip(ring, ring[1:] + ring[:1], strict=True))


@settings(max_examples=10, deadline=None)
@given(ovals(), st.sampled_from([3.0, 3.38, 3.85]))
def test_holes_on_closed_curved_edges_match_in_count_on_stitch_lines_2pi_e_apart(
    opening: Oval, pitch: float
) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        out_dir = Path(tmp) / "out"
        text = opening_to_disc(opening, 30, pitch)
        result = run_cli("render", write_design(Path(tmp), text), "-o", out_dir)
        assert result.code == 0, result.err + result.out
        holes = hole_centres(out_dir / "pattern.svg")

    split = 10 + 2 * (opening.a + 30)
    brim_holes = [h for h in holes if h[0] < split]
    disc_holes = [h for h in holes if h[0] > split]
    # A Stitch Line set in by e round a closed convex curve is 2*pi*e shorter inside it and
    # 2*pi*e longer outside it: the brim's lies outside its opening, the disc's inside its edge.
    p = opening.perimeter
    assert len(brim_holes) == len(disc_holes) == round(p / pitch)
    assert _loop_length(brim_holes) == pytest.approx(p + 2 * math.pi * OFFSET, rel=1e-3)
    assert _loop_length(disc_holes) == pytest.approx(p - 2 * math.pi * OFFSET, rel=1e-3)


def test_a_cutout_is_cut_as_a_second_closed_path_and_left_out_of_the_area(
    tmp_path: Path,
) -> None:
    text = f"name: brim only\npieces:\n{brim(REGULAR_OVAL, 90)}"
    out_dir = tmp_path / "out"

    result = run_cli("render", write_design(tmp_path, text), "-o", out_dir)

    assert result.code == 0, result.err
    cuts = layer_paths(out_dir / "pattern.svg", "CUT")
    assert len(cuts) == 2
    assert all(path.closed for path in cuts)
    widths = sorted(max(x for x, _ in p.points) - min(x for x, _ in p.points) for p in cuts)
    assert widths == pytest.approx([2 * 99.24, 2 * 189.24], abs=0.01)
    # Ring area = outer oval - opening; for parallel offsets, P*w + pi*w^2 (P = 570.0 mm).
    ring_cm2 = (570.0 * 90 + math.pi * 90**2) / 100
    materials = section(render_build_sheet(tmp_path, text), "Materials")
    assert f"| brim | {ring_cm2:.1f} cm²" in materials


BOX_WITH_HOLE = """\
name: box
pieces:
  - name: plate
    outline:
      start: [0, 0]
      segments:
        - {type: line, to: [100, 0], edge: top}
        - {type: line, to: [100, 100], edge: right}
        - {type: line, to: [0, 100]}
        - {type: line, to: [0, 0]}
    cutouts:
      - start: [30, 50]
        segments:
          - {type: arc, to: [70, 50], radius: 20, clockwise: true, edge: hole}
          - {type: arc, to: [30, 50], radius: 20, clockwise: true, edge: hole}
"""


def test_an_open_cutout_fails_the_closed_outline_check(tmp_path: Path) -> None:
    text = BOX_WITH_HOLE.replace(
        "[30, 50], radius: 20, clockwise: true, edge: hole", "[31, 50], radius: 20, clockwise: true"
    )

    result = run_cli("check", write_design(tmp_path, text))

    assert result.code == 1
    assert (
        "FAIL [blocking] closed-outline: Piece 'plate' cutout 1 ends at (31.0, 50.0), "
        "not at its start (30.0, 50.0)" in result.out
    )


def test_a_closed_cutout_passes_the_closed_outline_check(tmp_path: Path) -> None:
    result = run_cli("check", write_design(tmp_path, BOX_WITH_HOLE))

    assert result.code == 0, result.out
    assert "PASS [blocking] closed-outline: Piece 'plate' cutout 1 is closed" in result.out


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        (
            BOX_WITH_HOLE.replace("[0, 100]}", "[0, 100], edge: top}"),
            "segments.2.edge: 'top' is already the name of segments.0; "
            "an edge's segments are consecutive",
        ),
        (
            BOX_WITH_HOLE.replace("edge: right", "edge: top"),
            "segments.1.edge: 'top' turns a corner where segments.0 meets this segment",
        ),
        (
            BOX_WITH_HOLE.replace("edge: hole}\n          -", "edge: top}\n          -"),
            "cutouts.0: edge 'top' is already named on the Piece",
        ),
    ],
)
def test_edges_that_are_not_one_smooth_run_are_an_invalid_design(
    tmp_path: Path, text: str, reason: str
) -> None:
    result = run_cli("check", write_design(tmp_path, text))

    assert result.code == 2
    assert reason in result.err


def test_a_butt_jointed_hat_passes_every_check_with_its_brim_tiled(tmp_path: Path) -> None:
    result = run_cli("check", write_design(tmp_path, hat()))

    assert result.code == 0, result.out
    lines = result.out.splitlines()
    # Butt Seams round the curves: each side's holes within 5% of the 3.85 mm Pitch.
    seams = [line for line in lines if "seam-hole-count" in line]
    assert len(seams) == 3
    assert all(line.startswith("PASS") and "within 5%" in line for line in seams)
    brim_line = next(line for line in lines if "mockup-sheet: Piece 'brim'" in line)
    assert "tiled over A4 sheets" in brim_line


def test_the_same_hat_stitched_as_stacked_layers_fails_check_2(tmp_path: Path) -> None:
    result = run_cli("check", write_design(tmp_path, hat(kind="stacked")))

    assert result.code == 1
    brim_line = next(line for line in result.out.splitlines() if "Seam 'brim'" in line)
    assert brim_line.startswith("FAIL [blocking] seam-hole-count:")
    assert "apart between sides (allowed 3%)" in brim_line


def test_the_hat_build_sheet_follows_the_hatmakers_order(tmp_path: Path) -> None:
    sheet = render_build_sheet(tmp_path, hat())

    assert [title for title, _ in step_blocks(sheet)] == [
        "Print the Pattern",
        "Cut",
        "Transfer the Pattern's marks",
        "Skive brim:opening",
        "Mark the Stitch Lines",
        "Punch the stitch holes",
        "Finish band:top and crown:edge",
        "Close band into a ring",
        "Sew crown into band inside out",
        "Turn band right side out",
        "Join band to brim",
        "Wet-form brim",
        "Finish the edges",
        "Fit the sweatband",
    ]


def test_hat_steps_derive_from_the_seams_and_cite_the_hat_research(tmp_path: Path) -> None:
    sheet = render_build_sheet(tmp_path, hat())
    steps = dict(step_blocks(sheet))

    assert "Glue the Seams" not in steps
    assert "the 12.7 mm backing strip; butt the edges" in steps["Close band into a ring"]
    assert "has no backing strip" in steps["Sew crown into band inside out"]
    assert "the 12.7 mm backing strip; fold each length" in steps["Join band to brim"]
    assert "half its thickness for 12.7 mm" in steps["Skive brim:opening"]
    assert "each side of every Seam on its own" in steps["Punch the stitch holes"]
    for title in ("Close band into a ring", "Join band to brim"):
        assert "Baseball stitch across the join" in steps[title]
        assert "BeaverslayerHat.pdf" in steps[title]
    assert "americanhatmakers.com" in steps["Sew crown into band inside out"]
    assert "hatalk.com/project/preparing-a-leather-sweatband" in steps["Fit the sweatband"]
    rules = section(sheet, "Rules used")
    assert "sweatband width: 44 mm (**Provisional Value**" in rules
    assert "baseball-stitch thread per stitch" in rules


def test_the_hat_materials_list_backing_strips_and_a_sweatband(tmp_path: Path) -> None:
    materials = section(render_build_sheet(tmp_path, hat()), "Materials")

    assert "- Backing strip, suede, 0.8 mm thick, 12.7 mm wide: back " in materials
    assert ", brim " in materials
    assert "- Sweatband, vegetable 3 oz, 44 mm wide" in materials


def test_the_scene_refuses_a_butt_seam_between_flat_pieces_rather_than_stack_them(
    tmp_path: Path,
) -> None:
    text = opening_to_disc(REGULAR_OVAL, 30, 3.85) + "layer_order: [brim, disc]\n"

    result = run_cli("scene", write_design(tmp_path, text), "-o", tmp_path / "scene.json")

    assert result.code == 2
    assert "Seam 'round' butt-joins flat Pieces" in result.err
    assert not (tmp_path / "scene.json").exists()


def test_holes_too_close_to_a_cutout_fail_the_stitch_line_offset_check(tmp_path: Path) -> None:
    text = hat().replace(
        "    - name: brim\n      kind: butt\n",
        "    - name: brim\n      kind: butt\n      offset: 2.5\n",
    )

    result = run_cli("check", write_design(tmp_path, text))

    assert result.code == 1
    assert (
        "FAIL [blocking] stitch-line-offset: Seam 'brim': holes are 2.50 to 2.50 mm from its "
        "Piece's edge" in result.out
    )
