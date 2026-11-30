"""Orientation of a wrapped Item: the Pattern marks where the Pieces meet (the back, where the
wrapped Piece's ends land, and the front, half-way round), and the Build Sheet says which mark
meets which. The marks must agree with the scene the animation is rendered from."""

import json
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from tests.hat import REGULAR_OVAL, hat
from tests.helpers import (
    SVG_NS,
    parse_path,
    pattern_sheets,
    run_cli,
    two_piece_seam,
    write_design,
)

Point = tuple[float, float]
INSET = 10
"""`hat()`'s crown top is its head opening moved in by this much."""


def render_hat(tmp_path: Path) -> tuple[Path, dict[str, dict[str, Any]]]:
    """The test hat's rendered outputs, and its scene's Pieces by name."""
    design = write_design(tmp_path, hat())
    out_dir = tmp_path / "out"
    assert run_cli("render", design, "-o", out_dir).code == 0
    assert run_cli("scene", design, "-o", tmp_path / "scene.json").code == 0
    scene = json.loads((tmp_path / "scene.json").read_text())
    return out_dir, {p["name"]: p for p in scene["pieces"]}


def _guide(svg: Path) -> ET.Element:
    root = ET.parse(svg).getroot()
    return next(g for g in root.iter(f"{SVG_NS}g") if g.attrib.get("id") == "GUIDE")


def ticks(svg: Path) -> list[tuple[str, Point, Point]]:
    """Each orientation tick on GUIDE: its label, where it touches the edge, and its inner end.
    A tick is a single straight stroke; its label is the text nearest its inner end."""
    guide = _guide(svg)
    texts = [
        ("".join(t.itertext()), (float(t.attrib["x"]), float(t.attrib["y"])))
        for t in guide.iter(f"{SVG_NS}text")
    ]
    found: list[tuple[str, Point, Point]] = []
    for path in guide.iter(f"{SVG_NS}path"):
        stroke = re.fullmatch(r"M (\S+) (\S+) L (\S+) (\S+)", path.attrib["d"])
        if stroke:
            x0, y0, x1, y1 = (float(v) for v in stroke.groups())
            label = min(texts, key=lambda t: math.dist(t[1], (x1, y1)))[0]
            found.append((label, (x0, y0), (x1, y1)))
    return found


def on_pattern(piece: dict[str, Any], point: Point) -> Point:
    dx, dy = piece["hide_offset"]
    return point[0] + dx, point[1] + dy


def labels_at(marks: list[tuple[str, Point, Point]], point: Point, within: float) -> list[str]:
    return [label for label, at, _ in marks if math.dist(at, point) <= within]


def test_the_pattern_marks_back_where_the_bands_ends_land_and_front_half_way_round(
    tmp_path: Path,
) -> None:
    out_dir, pieces = render_hat(tmp_path)
    marks = ticks(out_dir / "pattern.svg")
    a = REGULAR_OVAL.a

    # ADR 0005: the band's ends meet at the Cutout's start point, (a, 0) on the test hat's brim;
    # the far end of the oval, (-a, 0), is half-way round. The crown top lies INSET inside.
    brim, crown = pieces["brim"], pieces["crown"]
    assert labels_at(marks, on_pattern(brim, (a, 0)), 0.01) == ["BACK"]
    assert labels_at(marks, on_pattern(brim, (-a, 0)), 0.01) == ["FRONT"]
    assert labels_at(marks, on_pattern(crown, (a - INSET, 0)), 0.01) == ["BACK"]
    assert labels_at(marks, on_pattern(crown, (-(a - INSET), 0)), 0.01) == ["FRONT"]
    assert sorted(label for label, _, _ in marks) == ["BACK"] * 4 + ["FRONT"] * 4


def test_the_bands_marks_bend_onto_the_brims_and_the_crowns_in_the_scene(tmp_path: Path) -> None:
    out_dir, pieces = render_hat(tmp_path)
    marks = ticks(out_dir / "pattern.svg")
    band = pieces["band"]
    flat, bent = band["assembled"]["flat"], band["assembled"]["bent"]

    # The ruling of the flat band that the scene bends onto the brim's FRONT mark carries the
    # band's FRONT marks at its two ends; rulings are at most 1 mm apart.
    front = min(range(len(bent)), key=lambda i: math.dist(bent[i][0][:2], (-REGULAR_OVAL.a, 0)))
    bottom, top = flat[front]
    assert labels_at(marks, on_pattern(band, bottom), 1.0) == ["FRONT"]
    assert labels_at(marks, on_pattern(band, top), 1.0) == ["FRONT"]
    # Each end edge (the first and last rulings) is marked BACK at its middle.
    for end_bottom, end_top in (flat[0], flat[-1]):
        middle = ((end_bottom[0] + end_top[0]) / 2, (end_bottom[1] + end_top[1]) / 2)
        assert labels_at(marks, on_pattern(band, middle), 0.01) == ["BACK"]


def test_every_tick_runs_from_the_edge_into_its_piece(tmp_path: Path) -> None:
    out_dir, pieces = render_hat(tmp_path)

    for _, at, inner in ticks(out_dir / "pattern.svg"):
        piece = next(p for p in pieces.values() if _edge_distance(p, at) < 1.0)
        dx, dy = piece["hide_offset"]
        assert _inside(piece, (inner[0] - dx, inner[1] - dy))


def _edge_distance(piece: dict[str, Any], pattern_point: Point) -> float:
    """From a point on the Pattern to the Piece's nearest cut edge."""
    dx, dy = piece["hide_offset"]
    px, py = pattern_point[0] - dx, pattern_point[1] - dy

    def to_segment(a: Point, b: Point) -> float:
        ex, ey = b[0] - a[0], b[1] - a[1]
        t = max(0.0, min(1.0, ((px - a[0]) * ex + (py - a[1]) * ey) / (ex * ex + ey * ey)))
        return math.dist((px, py), (a[0] + t * ex, a[1] + t * ey))

    loops: list[list[Point]] = [piece["outline"], *piece["cutouts"]]
    return min(
        to_segment(a, b) for loop in loops for a, b in zip(loop, loop[1:] + loop[:1], strict=True)
    )


def _inside(piece: dict[str, Any], point: Point) -> bool:
    def within(loop: list[Point]) -> bool:
        crossings = 0
        for (x0, y0), (x1, y1) in zip(loop, loop[1:] + loop[:1], strict=True):
            if (y0 > point[1]) != (y1 > point[1]):
                crossings += point[0] < x0 + (point[1] - y0) * (x1 - x0) / (y1 - y0)
        return crossings % 2 == 1

    return within(piece["outline"]) and not any(within(c) for c in piece["cutouts"])


def test_the_printed_sheets_carry_the_marks(tmp_path: Path) -> None:
    out_dir, _ = render_hat(tmp_path)

    for paper in ("a4", "letter"):
        texts = [t for page in pattern_sheets(out_dir / f"pattern-{paper}.pdf") for t in page.texts]
        assert texts.count("BACK") >= 4, paper
        assert texts.count("FRONT") >= 4, paper


def test_a_stacked_item_has_no_orientation_marks(tmp_path: Path) -> None:
    out_dir = tmp_path / "out"
    assert run_cli("render", write_design(tmp_path, two_piece_seam()), "-o", out_dir).code == 0

    assert ticks(out_dir / "pattern.svg") == []
    assert start_rings(out_dir / "pattern.svg") == []


def start_rings(svg: Path) -> list[Point]:
    """Centres of the circles on GUIDE: the ringed stitch holes."""
    centres: list[Point] = []
    for path in _guide(svg).iter(f"{SVG_NS}path"):
        if " A " in path.attrib["d"]:
            points = parse_path(path.attrib["d"]).points
            xs, ys = [x for x, _ in points], [y for _, y in points]
            centres.append(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2))
    return centres


def hole_under(pieces: dict[str, dict[str, Any]], thread_point: list[float]) -> Point:
    """Where the Pattern draws the stitch hole a scene thread point passes through."""
    found: list[tuple[float, Point]] = []
    for piece in pieces.values():
        if piece["assembled"]["form"] == "wrap":
            placed: list[list[float]] = piece["assembled"]["holes"]
        else:
            placed = [[x, -y, thread_point[2]] for x, y in piece["holes"]]
        gap, i = min((math.dist(thread_point, hole), i) for i, hole in enumerate(placed))
        found.append((gap, on_pattern(piece, piece["holes"][i])))
    return min(found)[1]


def test_each_seams_first_pair_of_holes_in_the_scene_is_ringed_on_the_pattern(
    tmp_path: Path,
) -> None:
    out_dir, pieces = render_hat(tmp_path)
    rings = start_rings(out_dir / "pattern.svg")
    # The Seams' runs; the sweatband's, sewn last through its own row, sews no Seam.
    scene = json.loads((tmp_path / "scene.json").read_text())
    runs = [run for run in scene["stitch_runs"] if run["seams"]]

    starts = {hole_under(pieces, point) for run in runs for point in run["front"][:2]}
    assert len(runs) == 3
    for start in starts:
        assert min(math.dist(start, ring) for ring in rings) < 0.01
    assert len(rings) == len(starts)
