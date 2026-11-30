"""A hat's crown sewn on by a fold-over Seam (docs/research/05 §2 [H1][H6]): the band's top
Allowance folds in at its Stitch Line and the crown lies on it, stitched through both (ADR 0007)."""

import itertools
import json
import math
import re
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from leatherwork.rules import HOLE_PAIR_TOLERANCE
from tests.hat import FOLD_OFFSET, REGULAR_OVAL, fold_hat, hat
from tests.helpers import render_build_sheet, run_cli, step_blocks, write_design
from tests.test_allowance_seams import inside
from tests.test_hat import ovals
from tests.test_wrap import hat_scene, length, pieces


def _results(tmp_path: Path, text: str) -> dict[str, list[dict[str, object]]]:
    report = json.loads(run_cli("check", write_design(tmp_path, text), "--json").out)
    found: dict[str, list[dict[str, object]]] = {}
    for result in report["results"]:
        found.setdefault(str(result["check"]), []).append(result)
    return found


def test_a_hat_whose_crown_is_folded_on_passes_every_blocking_check(tmp_path: Path) -> None:
    results = _results(tmp_path, fold_hat())

    failed = [r for rs in results.values() for r in rs if r["blocking"] and not r["passed"]]
    assert failed == []
    [assembly] = results["assembly"]
    assert assembly["passed"] is True


@pytest.mark.parametrize("offset", [3.2, 4.0, 4.8])
def test_the_folded_allowance_is_strained_2pi_e_over_the_crown_and_judged_at_5_percent(
    tmp_path: Path, offset: float
) -> None:
    slant = math.hypot(110, 10)
    crown = REGULAR_OVAL.offset(offset - 10 * (slant - offset) / slant)
    [result] = _results(tmp_path, fold_hat(offset=offset))["seam-allowance"]

    strain = float(str(result["message"]).split("strained ")[1].split("%")[0])
    assert strain == pytest.approx(2 * math.pi * offset / crown.perimeter * 100, abs=0.006)
    assert (result["blocking"], result["passed"]) == (True, strain <= 5)


def test_the_build_sheet_skives_folds_and_stitches_the_crown_on_right_side_out(
    tmp_path: Path,
) -> None:
    sheet = render_build_sheet(tmp_path, fold_hat())
    titles = [title for title, _ in step_blocks(sheet)]
    steps = dict(step_blocks(sheet))

    assert titles.index("Skive band:top's Allowance") < titles.index("Punch the stitch holes")
    assert titles.index("Close band into a ring") < titles.index(
        "Sew crown onto band's folded Allowance"
    )
    assert titles.index("Sew crown onto band's folded Allowance") < titles.index(
        "Join band to brim"
    )
    # Not sewn inside out, so never turned.
    assert not [title for title in titles if "inside out" in title or title.startswith("Turn")]
    # Skived for twice the fold (SKIVE_FOLD_WIDTH), the fold the 3.2 mm offset in.
    assert (
        "skive band:top's Allowance down to half its thickness for 6.40 mm"
        in (steps["Skive band:top's Allowance"])
    )
    sew = steps["Sew crown onto band's folded Allowance"]
    assert "Dampen band:top's Allowance so it folds without creasing; keep crown dry" in sew
    assert "fold band:top's Allowance in along the dashed line, 3.20 mm from its edge" in sew
    assert "crown's Stitch Line on the fold, its edge 3.20 mm outside band" in sew
    assert "sites.google.com/site/leatherlearn" in sew
    holes = re.search(r"each of the (\d+) holes on band:top under its partner of the (\d+)", sew)
    assert holes is not None and holes[1] == holes[2]
    # The folded Allowance's edge ends up inside, the crown's edge outside, finished last.
    assert "Seam 'crown' folds band:top's Allowance in under crown" in steps["Finish band:top"]
    assert "brim:rim, crown:edge: bevel, sand and burnish them." in steps["Finish the edges"]


def test_every_number_the_fold_shows_is_the_build_sheets(tmp_path: Path) -> None:
    text = fold_hat()
    sheet = render_build_sheet(tmp_path, text)
    stated = set(re.findall(r"\d+(?:\.\d+)?", sheet))

    notes = [step["note"] or "" for step in hat_scene(text)["steps"]]
    assert "band:top's 3.20 mm Allowance folded in" in notes
    for note in notes:
        assert set(re.findall(r"\d+(?:\.\d+)?", note)) <= stated, note


@st.composite
def fold_hats(draw: st.DrawFn) -> str:
    opening = draw(ovals())
    inset = draw(st.floats(min_value=2, max_value=0.25 * opening.r1))
    height = draw(st.floats(min_value=60, max_value=140))
    return fold_hat(opening, height, inset, draw(st.floats(min_value=3, max_value=4)))


Shape = list[list[list[float]]]


def _band_moments(data: dict[str, Any]) -> list[tuple[str, Shape, float | None]]:
    """The band at every moment of the build, with where the crown's bottom face is then
    (None until the crown is laid on)."""
    moments: list[tuple[str, Shape, float | None]] = []
    crown: list[float] = []
    for step in data["steps"]:
        rides = [lay["z"] for lay in step["lays"] if lay["piece"] == "crown"]
        for bend in (b for b in step["bends"] if b["name"] == "band"):
            for k, shape in enumerate(bend["moments"]):
                at = rides[0][k] if rides else crown[-1] if crown else None
                moments.append((step["title"], shape, at))
        crown += rides[0] if rides else []
    return moments


@settings(max_examples=6, deadline=None)
@given(text=st.just(fold_hat()) | fold_hats())
def test_the_allowance_turns_in_at_its_fold_keeping_its_lengths_and_passing_through_nothing(
    text: str,
) -> None:
    data = hat_scene(text)
    brim, crown, band = pieces(data)["brim"], pieces(data)["crown"], pieces(data)["band"]
    shapes = _band_moments(data)
    as_cut = shapes[0][1]

    for title, shape, crown_z in shapes:
        for was, now in zip(as_cut, shape, strict=True):
            # Every ruling keeps its length, its Allowance past the fold included.
            for (a, b), (c, d) in zip(
                itertools.pairwise(was), itertools.pairwise(now), strict=True
            ):
                assert math.dist(c, d) == pytest.approx(math.dist(a, b), abs=1e-3), title
            # The Allowance turns about the fold, never down into the wall below it.
            assert now[-1][2] >= now[-2][2] - 1e-6, title
        # The wall keeps every length along the band; the Allowance's edge only comes in.
        for row in range(len(as_cut[0]) - 1):
            before, after = (length([ruling[row] for ruling in s]) for s in (as_cut, shape))
            assert after == pytest.approx(before, rel=5e-3), title
        edge = length([ruling[-1] for ruling in shape])
        assert edge <= length([ruling[-1] for ruling in as_cut]) + 0.01, title
        for x, y, z in (point for ruling in shape for point in ruling):
            if crown_z is not None and 0.01 < z - crown_z < crown["thickness"] - 0.01:
                assert not inside((x, -y), crown["outline"]), title
            if z < brim["assembled"]["z"] + brim["thickness"] - 1e-3:
                assert z >= brim["assembled"]["z"], title

    # Assembled: the Allowance lies level, turned in towards the middle, the crown on it.
    _, final, _ = shapes[-1]
    half = band["thickness"] / 2
    for ruling in final:
        fold_point, edge = ruling[-2], ruling[-1]
        assert edge[2] == pytest.approx(fold_point[2], abs=1e-3)
        assert math.hypot(*edge[:2]) < math.hypot(*fold_point[:2])
        assert crown["assembled"]["z"] == pytest.approx(fold_point[2] + half, abs=1e-3)


@settings(max_examples=10, deadline=None)
@given(text=st.just(fold_hat()) | fold_hats())
def test_every_band_hole_lies_on_its_crown_partner_once_assembled(text: str) -> None:
    data = hat_scene(text)
    band, crown = pieces(data)["band"], pieces(data)["crown"]

    # The band's holes at its fold, just under the crown, within half a stitch of a crown
    # hole: its folded row. Any further are its back Seam's, running up beside its ends.
    fold = crown["assembled"]["z"] - band["thickness"]
    bent = [(x, y) for x, y, z in band["assembled"]["holes"] if z > fold]
    under = [(x, -y) for x, y in crown["holes"]]
    pitch = data["pitch"]
    folded = [hole for hole in bent if min(math.dist(hole, c) for c in under) < pitch / 2]
    partners = [min(under, key=lambda c: math.dist(hole, c)) for hole in folded]
    assert len(set(partners)) == len(folded) == len(under)
    for hole, partner in zip(folded, partners, strict=True):
        assert math.dist(hole, partner) <= HOLE_PAIR_TOLERANCE.value


def test_the_crown_is_stitched_through_the_folded_allowance() -> None:
    data = hat_scene(fold_hat())
    crown = pieces(data)["crown"]

    # The band's Allowance turns with the band, not as a flat Piece's strip under it.
    assert [piece["allowances"] for piece in data["pieces"]] == [[], [], []]
    band = pieces(data)["band"]
    assert band["body"] == [band["outline"]]
    [run] = [run for run in data["stitch_runs"] if run["seams"] == ["crown"]]
    assert run["stitch"] == "saddle"
    top = crown["assembled"]["z"] + crown["thickness"]
    assert all(z == pytest.approx(top, abs=1e-3) for _, _, z in run["front"])
    # Each hole on the crown is over its partner at the band's fold, within a stitch.
    for front, back in zip(run["front"], run["back"], strict=True):
        assert math.dist(front[:2], back[:2]) < 3.85


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        (
            hat().replace(
                "    - name: crown\n      kind: butt\n",
                f"    - name: crown\n      kind: fold-over\n      offset: {FOLD_OFFSET}\n",
            ),
            "Seam 'crown': crown:edge's Stitch Line lies 3.49 mm off band:top's fold once band "
            "is bent; the Allowance folds in at its Stitch Line and crown lies on it, so draw "
            "crown with its Stitch Line along the fold, its edge the 3.20 mm offset outside it",
        ),
        (
            fold_hat().replace(
                "[{piece: band, edge: top}, {piece: crown, edge: edge}]",
                "[{piece: crown, edge: edge}, {piece: band, edge: top}]",
            ),
            "Seam 'crown' is a fold-over Seam; on an Item with a wrapped Piece the scene lays "
            "only butt Seams, and fold-over Seams that fold a wrapped Piece's edge onto the flat "
            "Piece closing it (set kind: butt, or for fold-over list the wrapped Piece's edge "
            "first)",
        ),
        (
            fold_hat().replace(
                "kind: butt\n      edges: [{piece: band, edge: bottom}",
                "kind: fold-over\n      edges: [{piece: band, edge: bottom}",
            ),
            "Seam 'brim' folds wrapped Piece 'band' onto a Cutout; the scene stands a wrapped "
            "Piece in a Cutout only on a butt Seam (set kind: butt)",
        ),
    ],
)
def test_a_fold_over_hat_the_scene_cannot_build_fails_check_saying_what_to_change(
    tmp_path: Path, text: str, reason: str
) -> None:
    [assembly] = _results(tmp_path, text)["assembly"]

    assert (assembly["blocking"], assembly["passed"]) == (True, False)
    assert reason in str(assembly["message"])
