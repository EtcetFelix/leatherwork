"""Wrapped Pieces in 3D: a hat's band bent round until its end edges meet, standing in the
brim's head opening and closed by the crown top."""

import itertools
import math
import tempfile
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.hat import hat
from tests.helpers import run_cli, write_design
from tests.test_hat import ovals
from tests.test_scene import scene

Point3 = tuple[float, float, float]


def hat_scene(text: str) -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmp:
        return scene(Path(tmp), write_design(Path(tmp), text))


def pieces(data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {p["name"]: p for p in data["pieces"]}


@st.composite
def hats(draw: st.DrawFn) -> str:
    """Test hats over a range of head ovals, crown heights and insets (wall slopes; the band
    generator needs some inset)."""
    opening = draw(ovals())
    inset = draw(st.floats(min_value=2, max_value=0.25 * opening.r1))
    height = draw(st.floats(min_value=60, max_value=140))
    return hat(opening, height=height, inset=inset)


wrapped_hats = given(text=st.just(hat()) | hats())


def _length(points: list[list[float]]) -> float:
    return sum(math.dist(p, q) for p, q in itertools.pairwise(points))


def _to_world(points: list[list[float]], z: float) -> list[Point3]:
    return [(x, -y, z) for x, y in points]


def _distance_to_loop(point: list[float], loop: list[Point3]) -> float:
    def to_segment(a: Point3, b: Point3) -> float:
        ab = [q - p for p, q in zip(a, b, strict=True)]
        ap = [q - p for p, q in zip(a, point, strict=True)]
        t = sum(x * y for x, y in zip(ab, ap, strict=True)) / sum(x * x for x in ab)
        t = max(0.0, min(1.0, t))
        return math.dist(point, [p + t * d for p, d in zip(a, ab, strict=True)])

    return min(to_segment(a, b) for a, b in zip(loop, loop[1:] + loop[:1], strict=True))


def test_the_test_hats_band_wraps_round_into_its_crown_side() -> None:
    band = pieces(hat_scene(hat()))["band"]

    wrap = band["assembled"]
    assert wrap["form"] == "wrap"
    assert sorted(wrap["ends"]) == ["left", "right"]
    assert len(wrap["holes"]) == len(band["holes"])
    # 110 mm crown height, 10 mm inset: the top edge stands 110 mm above the brim's middle.
    tops = [top[2] for _, top in wrap["bent"]]
    assert min(tops) == pytest.approx(110 + 0.7, abs=0.01)
    assert max(tops) == pytest.approx(110 + 0.7, abs=0.01)


@settings(max_examples=10, deadline=None)
@wrapped_hats
def test_a_wrapped_bands_end_edges_meet(text: str) -> None:
    wrap = pieces(hat_scene(text))["band"]["assembled"]

    (bottom_0, top_0), (bottom_1, top_1) = wrap["bent"][0], wrap["bent"][-1]
    assert math.dist(bottom_0, bottom_1) < 0.01
    assert math.dist(top_0, top_1) < 0.01


@settings(max_examples=10, deadline=None)
@wrapped_hats
def test_bending_keeps_every_length_along_and_up_the_band(text: str) -> None:
    wrap = pieces(hat_scene(text))["band"]["assembled"]
    flat, bent = wrap["flat"], wrap["bent"]

    for edge in (0, 1):
        assert _length([b[edge] for b in bent]) == pytest.approx(
            _length([f[edge] for f in flat]), rel=1e-4
        )
    for (f0, f1), (b0, b1) in zip(flat, bent, strict=True):
        assert math.dist(b0, b1) == pytest.approx(math.dist(f0, f1), abs=0.01)


@settings(max_examples=10, deadline=None)
@wrapped_hats
def test_the_band_stands_in_the_brims_opening_and_the_crown_top_closes_it(text: str) -> None:
    data = pieces(hat_scene(text))
    brim, band, crown = data["brim"], data["band"], data["crown"]
    opening = _to_world(brim["cutouts"][0], brim["assembled"]["z"] + brim["thickness"] / 2)
    rim = _to_world(crown["outline"], crown["assembled"]["z"] + crown["thickness"] / 2)

    for bottom, top in band["assembled"]["bent"][::7]:
        assert _distance_to_loop(bottom, opening) < 0.01
        assert _distance_to_loop(top, rim) < 0.01


def test_each_butt_seam_is_a_baseball_run_crossing_its_join() -> None:
    data = hat_scene(hat())

    runs = {run["name"]: run for run in data["stitch_runs"]}
    # Check 2 counts 28 holes a side on the back seam, 129 round the crown, 150 round the brim.
    assert {n: len(r["front"]) for n, r in runs.items()} == {
        "back": 56,
        "crown": 258,
        "brim": 300,
    }
    for run in runs.values():
        assert run["stitch"] == "baseball"
        # Each hop crosses the join between Stitch Lines 3.2 mm either side of it: 6.4 mm
        # straight across, less round the brim, where the band stands at right angles to it.
        crossings = [math.dist(a, b) for a, b in itertools.batched(run["front"], 2)]
        assert all(3 < c < 7 for c in crossings), max(crossings)


def test_a_wrap_whose_end_edges_differ_in_length_fails_its_check(tmp_path: Path) -> None:
    good = run_cli("check", write_design(tmp_path, hat()))
    assert good.code == 0, good.out
    assert "PASS [blocking] wrap-ends: Piece 'band'" in good.out

    # The left end edge stops 5 mm short of the band's top corner; an unnamed line finishes it.
    shorter_left = hat().replace(
        "        - {type: line, to: [0.0, 0.0], edge: left}\n",
        "        - {type: line, to: [0.0, 5.0], edge: left}\n"
        "        - {type: line, to: [0.0, 0.0]}\n",
    )
    bad = run_cli("check", write_design(tmp_path, shorter_left))

    assert bad.code == 1
    assert "FAIL [blocking] wrap-ends: Piece 'band'" in bad.out
    assert "the same length" in bad.out
