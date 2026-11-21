import itertools
import json
import math
import tempfile
from pathlib import Path
from typing import Any

import pytest
from hypothesis import assume, example, given, settings
from hypothesis import strategies as st

from tests.helpers import ParsedPath, layer_paths, run_cli, write_design


def piece(name: str, width: float, height: float, weight_oz: float | None = None) -> str:
    """A rectangle whose right edge is named `right` and left edge `left`."""
    material = (
        f"    material: {{tannage: vegetable, weight_oz: {weight_oz}, temper: firm}}\n"
        if weight_oz
        else ""
    )
    return f"""\
  - name: {name}
{material}    outline:
      start: [0, 0]
      segments:
        - {{type: line, to: [{width}, 0]}}
        - {{type: line, to: [{width}, {height}], edge: right}}
        - {{type: line, to: [0, {height}]}}
        - {{type: line, to: [0, 0], edge: left}}
"""


def two_piece_seam(seam_extra: str = "", front_height: float = 60, back_height: float = 60) -> str:
    return f"""\
name: test item
pieces:
{piece("front", 100, front_height, 3)}{piece("back", 100, back_height, 3)}stitching:
  pitch: 3.38
  seams:
    - name: side
      edges: [{{piece: front, edge: right}}, {{piece: back, edge: left}}]
{seam_extra}"""


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        (
            two_piece_seam().replace("{piece: back, edge: left}", "{piece: bak, edge: left}"),
            "stitching.seams.0.edges.1.piece: no Piece named 'bak'",
        ),
        (
            two_piece_seam().replace("{piece: back, edge: left}", "{piece: back, edge: top}"),
            "stitching.seams.0.edges.1.edge: Piece 'back' has no edge named 'top'; "
            "its edges are left, right",
        ),
        (
            two_piece_seam().replace("  pitch: 3.38\n", ""),
            "stitching.pitch: Field required",
        ),
        (
            two_piece_seam("      pitch: 3.85\n"),
            "stitching.seams.0.pitch: Extra inputs are not permitted",
        ),
    ],
)
def test_seam_that_does_not_resolve_is_an_invalid_design(
    tmp_path: Path, text: str, reason: str
) -> None:
    result = run_cli("check", write_design(tmp_path, text))

    assert result.code == 2
    assert reason in result.err


def hole_centres(svg: Path) -> list[tuple[float, float]]:
    """Each stitch hole is a small circle on SCORE; its centre is the mean of its samples."""
    centres: list[tuple[float, float]] = []
    for path in layer_paths(svg, "SCORE"):
        xs, ys = [x for x, _ in path.points], [y for _, y in path.points]
        centres.append(((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2))
    return centres


def test_holes_are_drawn_on_score_along_each_stitch_line(tmp_path: Path) -> None:
    out_dir = tmp_path / "out"

    result = run_cli("render", write_design(tmp_path, two_piece_seam()), "-o", out_dir)

    assert result.code == 0, result.err
    holes = hole_centres(out_dir / "pattern.svg")
    # Two 3 oz layers stack 2.4 mm, below Weaver's 3.2 mm minimum, so the offset is 3.2 mm.
    # front sits at x 10..110 and its right edge is x = 110; back starts at x = 120.
    front = sorted(h for h in holes if h[0] < 115)
    back = sorted(h for h in holes if h[0] > 115)
    assert len(front) == len(back) == 17  # 60 - 2 * 3.2 = 53.6 mm of Stitch Line / 3.38 pitch
    assert {round(x, 2) for x, _ in front} == {106.8}
    assert {round(x, 2) for x, _ in back} == {123.2}
    for side in (front, back):
        assert side[0][1] == pytest.approx(13.2, abs=0.01)
        assert side[-1][1] == pytest.approx(66.8, abs=0.01)
    assert not layer_paths(out_dir / "pattern.svg", "ENGRAVE")


def check(tmp_path: Path, text: str) -> str:
    return run_cli("check", write_design(tmp_path, text)).out


def test_matching_edges_with_holes_at_the_pitch_pass_check_2(tmp_path: Path) -> None:
    # 53.6 mm of Stitch Line in 16 gaps: 3.35 mm, 0.9% under the 3.38 mm Pitch.
    assert (
        "PASS [blocking] seam-hole-count: Seam 'side': 17 holes on each side, spaced "
        "3.35 mm on front:right, 3.35 mm on back:left against the 3.38 mm Pitch; within 3%"
        in check(tmp_path, two_piece_seam())
    )


def test_edges_too_different_to_share_a_hole_count_fail_check_2(tmp_path: Path) -> None:
    out = check(tmp_path, two_piece_seam(back_height=80))

    # 53.6 and 73.6 mm Stitch Lines share 20 holes: 2.82 mm (17% under) and 3.87 mm apart.
    assert (
        "FAIL [blocking] seam-hole-count: Seam 'side': 20 holes on each side, spaced "
        "2.82 mm on front:right, 3.87 mm on back:left against the 3.38 mm Pitch; "
        "17% off the Pitch and 37% apart between sides (allowed 3%); make each Stitch Line "
        "a whole number of Pitches long and the sides' edges the same length" in out
    )


def test_holes_that_cannot_land_on_the_pitch_fail_check_2(tmp_path: Path) -> None:
    # 15.5 - 2 * 3.2 = 9.1 mm of Stitch Line: 4 holes at 3.03 mm, 10% under the 3.38 mm Pitch,
    # so a stitching iron punched along it would not meet the end holes.
    out = check(tmp_path, two_piece_seam(front_height=15.5, back_height=15.5))

    assert (
        "FAIL [blocking] seam-hole-count: Seam 'side': 4 holes on each side, spaced "
        "3.03 mm on front:right, 3.03 mm on back:left against the 3.38 mm Pitch; "
        "10% off the Pitch (allowed 3%); make each Stitch Line a whole number of Pitches long"
        in out
    )


def test_sides_a_little_apart_fail_check_2_although_each_is_near_the_pitch(
    tmp_path: Path,
) -> None:
    # 53.6 and 55.4 mm Stitch Lines in 16 gaps: 3.35 and 3.46 mm, each within 3% of the
    # Pitch but 3.4% apart, so holes punched through both layers drift 1.8 mm by the end.
    out = check(tmp_path, two_piece_seam(back_height=61.8))

    assert "FAIL [blocking] seam-hole-count: Seam 'side'" in out
    assert "3.35 mm on front:right, 3.46 mm on back:left" in out
    assert "3% apart between sides (allowed 3%)" in out


def test_holes_within_weaver_offset_range_pass_check_3(tmp_path: Path) -> None:
    assert (
        "PASS [blocking] stitch-line-offset: Seam 'side': every hole is 3.20 to 3.20 mm "
        "from its Piece's edge (allowed 3.2 to 4.8 mm for a 2.40 mm stack)"
        in check(tmp_path, two_piece_seam())
    )


def test_offset_closer_than_weaver_minimum_fails_check_3(tmp_path: Path) -> None:
    out = check(tmp_path, two_piece_seam("      offset: 2\n"))

    assert (
        "FAIL [blocking] stitch-line-offset: Seam 'side': holes are 2.00 to 2.00 mm "
        "from its Piece's edge (allowed 3.2 to 4.8 mm for a 2.40 mm stack)" in out
    )


def test_wide_offset_is_justified_by_a_thick_stack(tmp_path: Path) -> None:
    thick = two_piece_seam("      offset: 6\n").replace("weight_oz: 3", "weight_oz: 7.5")

    assert "PASS [blocking] stitch-line-offset: Seam 'side'" in check(tmp_path, thick)
    assert "(allowed 3.2 to 6.0 mm for a 6.00 mm stack)" in check(tmp_path, thick)


def test_build_sheet_gives_thread_length_per_seam_from_weavers_4x_rule(tmp_path: Path) -> None:
    out_dir = tmp_path / "out"
    assert run_cli("render", write_design(tmp_path, two_piece_seam()), "-o", out_dir).code == 0

    sheet = (out_dir / "build-sheet.md").read_text()

    stitching = sheet.split("## Stitching", 1)[1].split("##", 1)[0]
    assert "Pitch: 3.38 mm" in stitching
    # 53.6 mm Stitch Line x 4 = 214.4 mm of thread.
    assert "| side | front:right, back:left | 3.20 mm | 53.6 mm | 17 | 214 mm |" in stitching
    rules = sheet.split("## Rules used", 1)[1]
    assert (
        "saddle-stitch thread length per length of Stitch Line: 4 x "
        "(https://weaverleathersupply.com/pages/hand-sewing-leather)" in rules
    )
    assert "Stitch Line offset from the edge, minimum: 3.2 mm (https://www.weaver" in rules
    assert "between the sides of a Seam: 3 % (**Provisional Value**" in rules


def test_build_sheet_has_no_stitching_section_without_seams(tmp_path: Path) -> None:
    out_dir = tmp_path / "out"
    design = "name: test item\npieces:\n" + piece("front", 100, 60)
    assert run_cli("render", write_design(tmp_path, design), "-o", out_dir).code == 0

    assert "## Stitching" not in (out_dir / "build-sheet.md").read_text()


def generated_piece(name: str, height: float, side: int, shape: str, size: float, oz: int) -> Any:
    """A 70 mm wide Piece whose right (side 1) or left (side 3) edge, named `seam`, is a line,
    a line between rounded corners of radius `size`, or an outward arc of `size` x its chord."""
    segments: list[dict[str, Any]] = []
    for i, to in enumerate([[70, 0], [70, height], [0, height], [0, 0]]):
        segment: dict[str, Any] = {"type": "line", "to": to}
        if i == side:
            segment["edge"] = "seam"
            if shape == "arc":
                segment.update(type="arc", radius=size * height, clockwise=True)
        if shape == "rounded" and i in (side - 1, side):
            segment["corner_radius"] = size
        segments.append(segment)
    return {
        "name": name,
        "material": {"tannage": "vegetable", "weight_oz": oz, "temper": "firm"},
        "outline": {"start": [0, 0], "segments": segments},
    }


Pt = tuple[float, float]


def _distance_to_segment(p: Pt, a: Pt, b: Pt) -> float:
    (ax, ay), (bx, by) = a, b
    length2 = (bx - ax) ** 2 + (by - ay) ** 2
    t = 0.0 if length2 == 0 else ((p[0] - ax) * (bx - ax) + (p[1] - ay) * (by - ay)) / length2
    t = min(1.0, max(0.0, t))
    return math.dist(p, (ax + t * (bx - ax), ay + t * (by - ay)))


def _distance_to_cut(p: Pt, cut: ParsedPath) -> float:
    return min(_distance_to_segment(p, a, b) for a, b in itertools.pairwise(cut.points))


@settings(max_examples=40, deadline=None)
@given(
    height=st.floats(min_value=40, max_value=150),
    delta=st.floats(min_value=-0.5, max_value=0.5),
    shape=st.sampled_from(["line", "rounded", "arc"]),
    corner=st.floats(min_value=1, max_value=8),
    bulge=st.floats(min_value=0.5, max_value=3),
    pitch=st.sampled_from([2.7, 3.0, 3.38, 3.85, 4.0]),
    weights=st.tuples(st.integers(min_value=1, max_value=8), st.integers(min_value=1, max_value=8)),
)
# A half-circle edge: its centre is ill-conditioned, so holes land a hair beyond 4.8 mm.
@example(height=133.0, delta=0.0, shape="arc", corner=1.0, bulge=0.5, pitch=2.7, weights=(6, 6))
def test_every_seam_side_gets_matching_holes_on_its_stitch_line(
    height: float,
    delta: float,
    shape: str,
    corner: float,
    bulge: float,
    pitch: float,
    weights: tuple[int, int],
) -> None:
    size = bulge if shape == "arc" else corner
    sides = [{"piece": "front", "edge": "seam"}, {"piece": "back", "edge": "seam"}]
    design = {
        "name": "generated",
        "pieces": [
            generated_piece("front", height, 1, shape, size, weights[0]),
            generated_piece("back", height + delta, 3, shape, size, weights[1]),
        ],
        "stitching": {"pitch": pitch, "seams": [{"name": "side", "edges": sides}]},
    }
    with tempfile.TemporaryDirectory() as tmp:
        path = write_design(Path(tmp), json.dumps(design))
        report = json.loads(run_cli("check", path, "--json").out)
        failed = {r["check"] for r in report["results"] if not r["passed"]}
        assert not failed - {"seam-hole-count"}, report
        # Whether the edge is a whole number of Pitches long is up to the generated sizes.
        assume("seam-hole-count" not in failed)
        out_dir = Path(tmp) / "out"
        result = run_cli("render", path, "-o", out_dir)

        assert result.code == 0, result.out + result.err
        cuts = layer_paths(out_dir / "pattern.svg", "CUT")
        holes = hole_centres(out_dir / "pattern.svg")

    stack = sum(weights) * 0.4  # 1 oz = 0.4 mm (Weaver)
    expected_offset = min(4.8, max(3.2, stack))  # Stohlman's stack rule within Weaver's range
    per_piece: list[list[Pt]] = [[], []]
    for hole in holes:
        distances = [_distance_to_cut(hole, cut) for cut in cuts]
        per_piece[distances.index(min(distances))].append(hole)
        assert min(distances) == pytest.approx(expected_offset, abs=0.01)
    assert len(per_piece[0]) == len(per_piece[1]) >= 2
    for side in per_piece:
        side.sort(key=lambda p: p[1])
        for a, b in itertools.pairwise(side):
            assert math.dist(a, b) == pytest.approx(pitch, rel=0.031)
