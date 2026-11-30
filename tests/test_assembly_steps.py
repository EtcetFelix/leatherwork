"""The scene's steps: what each Build Sheet step does to the leather, so the animation shows
the build the Build Sheet describes."""

import itertools
import math
import re
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.hat import fold_hat, hat
from tests.helpers import render_build_sheet, section, step_blocks
from tests.test_allowance_seams import laid, sandwiched
from tests.test_wrap import distance_to_loop, hat_scene, hats, length, pieces, to_world

ITEMS = Path(__file__).parent.parent / "items"


def steps_named(data: dict[str, Any], title: str) -> list[dict[str, Any]]:
    found = [step for step in data["steps"] if step["title"] == title]
    assert found, [step["title"] for step in data["steps"]]
    return found


def track(step: dict[str, Any], kind: str, name: str) -> dict[str, Any]:
    key = {"lays": "piece", "bends": "name", "threads": "run"}[kind]
    [found] = [t for t in step[kind] if t[key] == name]
    return found


ITEM_DESIGNS = [(ITEMS / item.name / "design.yaml").read_text() for item in sorted(ITEMS.iterdir())]


ALLOWANCE_DESIGNS = [laid("lap"), laid("fold-over"), sandwiched()]


@pytest.mark.parametrize(
    "text", [*ITEM_DESIGNS, hat(), fold_hat(), *ALLOWANCE_DESIGNS], ids=lambda text: text[:40]
)
def test_every_build_sheet_step_is_a_step_of_the_scene_that_shows_something(
    text: str, tmp_path: Path
) -> None:
    sheet = [title for title, _ in step_blocks(render_build_sheet(tmp_path, text))]
    data = hat_scene(text)

    shown = [(step["number"], step["title"]) for step in data["steps"]]
    assert list(dict.fromkeys(shown)) == list(enumerate(sheet, start=1))
    for step in data["steps"]:
        does = (
            "lays_out",
            "cuts",
            "punches",
            "lays",
            "bends",
            "threads",
            "folds",
            "works",
            "fills",
        )
        assert any(step[what] for what in does), step["title"]


def test_a_step_that_works_pieces_where_they_lie_marks_the_edges_it_works(
    tmp_path: Path,
) -> None:
    blocks = dict(step_blocks(render_build_sheet(tmp_path, hat())))
    data = hat_scene(hat())
    brim = pieces(data)["brim"]

    [skive] = steps_named(data, "Skive brim:opening")
    [[piece, [edge]]] = [(work["piece"], work["edges"]) for work in skive["works"]]
    opening = to_world(brim["cutouts"][0], 0.0)
    assert piece == "brim"
    assert all(distance_to_loop([x, -y, 0.0], opening) < 0.01 for x, y in edge)
    round_the_opening = [list(point) for point in [*opening, opening[0]]]
    assert length([*edge, edge[0]]) == pytest.approx(length(round_the_opening), abs=0.5)

    # Marks go on every Piece, so each is marked whole.
    [transfer] = steps_named(data, "Transfer the Pattern's marks")
    assert [(work["piece"], work["edges"]) for work in transfer["works"]] == [
        ("brim", []),
        ("band", []),
        ("crown", []),
    ]

    # The scene names the edges the Build Sheet's own step names.
    [finish] = steps_named(data, "Finish the edges")
    assert finish["note"] == "brim:rim"
    assert "brim:rim: bevel" in blocks["Finish the edges"]
    assert [work["piece"] for work in finish["works"]] == ["brim"]


@pytest.mark.parametrize("item", ["card-holder", "card-holder-fresh"])
def test_a_stacked_items_punch_step_counts_holes_as_its_build_sheet_does(item: str) -> None:
    sheet = (ITEMS / item / "out" / "build-sheet.md").read_text()
    data = hat_scene((ITEMS / item / "design.yaml").read_text())

    [punch] = steps_named(data, "Punch the stitch holes")
    stated = re.search(r": (\d+) holes in one run", dict(step_blocks(sheet))[punch["title"]])
    assert stated is not None
    assert punch["note"] == f"{stated[1]} stitch holes through the glued layers, 3 mm Pitch"


def test_a_hats_punch_step_counts_holes_as_its_build_sheet_does(tmp_path: Path) -> None:
    sheet = render_build_sheet(tmp_path, hat())
    data = hat_scene(hat())

    [punch] = steps_named(data, "Punch the stitch holes")
    stated = re.search(r"(\d+) holes in all: (.+)\.", dict(step_blocks(sheet))[punch["title"]])
    assert stated is not None
    assert punch["note"] == f"{stated[1]} stitch holes: {stated[2]}, 3.85 mm Pitch"


def test_the_pattern_is_laid_out_then_cut_as_the_build_sheets_first_two_steps() -> None:
    data = hat_scene(hat())

    first, second = data["steps"][:2]
    assert (first["number"], first["title"], first["lays_out"]) == (1, "Print the Pattern", True)
    assert (second["number"], second["title"], second["cuts"]) == (2, "Cut", True)
    assert (
        second["note"] == "the Pattern laid on the leather and traced, then cut: brim, band, crown"
    )
    assert [step["title"] for step in data["steps"] if step["lays_out"] or step["cuts"]] == [
        "Print the Pattern",
        "Cut",
    ]


STACKED_ITEMS = ["card-holder", "card-holder-fresh"]


@pytest.mark.parametrize("item", STACKED_ITEMS)
def test_a_stacked_item_is_glued_tight_stitched_then_lifted_by_what_its_pockets_hold(
    item: str,
) -> None:
    data = hat_scene((ITEMS / item / "design.yaml").read_text())
    layers = sorted(data["pieces"], key=lambda piece: piece["assembled"]["z"])
    names = [piece["name"] for piece in layers]

    # Each Piece is carried in above the stack and set down in its Layer Order, layer on
    # layer: nothing holds the layers apart until the Pockets are filled.
    [glue] = steps_named(data, "Glue the Seams")
    glued = {lay["piece"]: lay["z"][-1] for lay in glue["lays"]}
    stack_top = max(piece["assembled"]["z"] + piece["thickness"] for piece in layers)
    assert list(glued) == names
    assert all(lay["z"][0] > stack_top for lay in glue["lays"])
    assert glued[names[0]] == 0
    for lower, upper in itertools.pairwise(layers):
        assert glued[upper["name"]] == pytest.approx(
            glued[lower["name"]] + lower["thickness"], abs=1e-3
        )

    # The thread is sewn on the glued stack: on glued top faces.
    [stitch] = steps_named(data, "Saddle stitch")
    tops = [glued[piece["name"]] + piece["thickness"] for piece in layers]
    assert [thread["run"] for thread in stitch["threads"]] == [
        run["name"] for run in data["stitch_runs"]
    ]
    for thread in stitch["threads"]:
        [front] = thread["moments"]
        assert all(min(abs(z - top) for top in tops) < 1e-3 for _, _, z in front)

    # Filling the Pockets, lowest first, lifts the layers over each by the thickness of what
    # it holds, to where the finished Item has them, and the thread on them with them.
    risen = dict.fromkeys(names, 0.0)
    floors: list[float] = []
    for load in data["loads"]:
        held = [card for card in data["contents"] if card["pocket"] == load["pocket"]]
        floors.append(min(card["centre"][2] - card["size"][2] / 2 for card in held))
        over = [piece["name"] for piece in layers if piece["assembled"]["z"] > floors[-1] - 1e-3]
        assert [lift["piece"] for lift in load["lifts"]] == over
        for lift in load["lifts"]:
            stack = sum(card["size"][2] for card in held)
            assert lift["swell"] == pytest.approx(risen[lift["piece"]] + stack, abs=1e-3)
            risen[lift["piece"]] = lift["swell"]
    assert floors == sorted(floors)
    assert sorted(load["pocket"] for load in data["loads"]) == sorted(
        {card["pocket"] for card in data["contents"]}
    )
    for piece in layers:
        flat = piece["assembled"]
        assert flat["swell"] == pytest.approx(risen[piece["name"]], abs=1e-3)
        assert flat["z"] == pytest.approx(glued[piece["name"]] + flat["swell"], abs=1e-3)
    fronts = {thread["run"]: thread["moments"][-1] for thread in stitch["threads"]}
    fronts.update(
        (thread["run"], thread["moments"][-1])
        for load in data["loads"]
        for thread in load["threads"]
    )
    assert fronts == {run["name"]: run["front"] for run in data["stitch_runs"]}
    assert data["supplies"] == []


@pytest.mark.parametrize("item", STACKED_ITEMS)
def test_a_piece_lifted_by_full_pockets_stays_down_along_its_stitch_lines(item: str) -> None:
    data = hat_scene((ITEMS / item / "design.yaml").read_text())

    lifted = [piece for piece in data["pieces"] if piece["assembled"]["swell"]]
    assert lifted
    for piece in data["pieces"]:
        flat = piece["assembled"]
        if piece not in lifted:
            assert (flat["rim"], flat["inside"]) == ([], [])
            continue
        rim, inside = flat["rim"], flat["inside"]
        assert len(rim) == len(inside)
        # The rim is the Piece's outline, in small steps.
        outline = [(x, y, 0.0) for x, y in piece["body"][0]]
        assert all(distance_to_loop([x, y, 0.0], outline) < 1e-3 for x, y in rim)
        assert all(math.dist(a, b) <= 1.001 for a, b in zip(rim, rim[1:] + rim[:1], strict=True))
        # The middle begins on the Stitch Lines, so every hole is on its boundary, held down ...
        boundary = [(x, y, 0.0) for x, y in inside]
        assert all(distance_to_loop([x, y, 0.0], boundary) < 0.05 for x, y in piece["holes"])
        # ... and on the edge itself wherever no hole is near, so an open edge rises whole.
        free = [
            (at, to)
            for at, to in zip(rim, inside, strict=True)
            if min(math.dist(at, hole) for hole in piece["holes"]) > 8
        ]
        assert free
        assert all(at == to for at, to in free)


def test_the_hats_backing_strips_and_sweatband_are_the_build_sheets(tmp_path: Path) -> None:
    sheet = render_build_sheet(tmp_path, hat())
    data = hat_scene(hat())

    supplies = {s["name"]: s for s in data["supplies"]}
    assert list(supplies) == ["back backing strip", "brim backing strip", "band sweatband"]
    # 3 oz at 0.4 mm per oz.
    assert supplies["band sweatband"]["thickness"] == pytest.approx(1.2)

    close = steps_named(data, "Close band into a ring")[-1]
    back = track(close, "bends", "back backing strip")["moments"][-1]
    # 12.7 mm wide on the band (a little less across its own middle, inside the band's curve),
    # centred on the join, and as long as the back Seam's 110.45 mm slant.
    assert all(length(ruling) == pytest.approx(12.6, abs=0.15) for ruling in back)
    assert length([ruling[1] for ruling in back]) == pytest.approx(math.hypot(110, 10), abs=0.01)
    assert [t["run"] for t in close["threads"]] == ["back"]

    join = steps_named(data, "Join band to brim")[-1]
    under = track(join, "bends", "brim backing strip")["moments"][-1]
    brim = pieces(data)["brim"]
    opening = to_world(brim["cutouts"][0], brim["assembled"]["z"])
    for ruling in under[::9]:
        # Half up the inside of the band, half out under the brim, 6.35 mm from the opening.
        assert ruling[0][2] > brim["assembled"]["z"] + brim["thickness"]
        assert ruling[-1][2] < brim["assembled"]["z"]
        assert distance_to_loop([*ruling[-1][:2], opening[0][2]], opening) == pytest.approx(
            6.35, abs=0.05
        )

    fit, sewn = steps_named(data, "Fit the sweatband")
    # It goes in from below, through the head opening, so that is where the step is seen from.
    assert (fit["seen_from"], sewn["seen_from"]) == ("below", "below")
    assert "below" not in [
        step["seen_from"] for step in data["steps"] if step["title"] != "Fit the sweatband"
    ]
    # Then it is saddle stitched through its own row, the thread on its face inside the crown.
    [thread] = sewn["threads"]
    [run] = [run for run in data["stitch_runs"] if run["name"] == thread["run"]]
    assert (run["stitch"], run["seams"]) == ("saddle", [])
    assert thread["moments"] == [run["back"]]
    offered, sweatband = track(fit, "bends", "band sweatband")["moments"]
    assert all(point[2] < brim["assembled"]["z"] for ruling in offered for point in ruling)
    assert all(length(ruling) == pytest.approx(44, abs=0.01) for ruling in sweatband)
    stated = re.search(r"(\d+) mm round the inside of band", sheet)
    assert stated is not None
    round_the_inside = [ruling[0] for ruling in sweatband]
    assert length([*round_the_inside, round_the_inside[0]]) == pytest.approx(
        int(stated.group(1)), abs=1
    )


def test_the_hats_crown_is_sewn_in_inside_out_then_turned_through_the_bottom_edge() -> None:
    data = hat_scene(hat())
    crown = pieces(data)["crown"]

    inside_out, set_in = steps_named(data, "Sew crown into band inside out")
    # The crown top goes down inside the band, so setting it in is seen from overhead.
    assert (inside_out["seen_from"], set_in["seen_from"]) == ("above", "overhead")
    bottom = track(inside_out, "bends", "band")["moments"][-1][0][0][2]
    # Inside out, the band hangs below its bottom edge and the crown top closes it there.
    assert all(
        point[2] <= bottom + 1e-3
        for ruling in track(inside_out, "bends", "band")["moments"][-1]
        for point in ruling
    )
    # It is carried in over the band's bottom edge, then lowered inside.
    over, sunk = track(set_in, "lays", "crown")["z"]
    assert over > bottom
    assert sunk + crown["thickness"] / 2 == pytest.approx(bottom - 110, abs=0.01)
    assert [t["run"] for t in set_in["threads"]] == ["crown"]

    [turn] = steps_named(data, "Turn band right side out")
    heights = track(turn, "lays", "crown")["z"]
    assert heights == sorted(heights)
    assert heights[-1] + crown["thickness"] / 2 == pytest.approx(bottom + 110, abs=0.01)
    # Turned, the band is its assembled shape again, still lifted clear of the brim.
    lifted = track(turn, "bends", "band")["moments"][-1]
    lift = bottom - pieces(data)["band"]["assembled"]["bent"][0][0][2]
    assert lift > 110
    assembled = pieces(data)["band"]["assembled"]["bent"]
    assert lifted[0][0] == pytest.approx([*assembled[0][0][:2], assembled[0][0][2] + lift])
    assert lifted[-1][-1] == pytest.approx([*assembled[-1][1][:2], assembled[-1][1][2] + lift])


def test_the_scene_says_the_brim_is_formed_flat() -> None:
    [form] = steps_named(hat_scene(hat()), "Wet-form brim")

    assert form["note"] == "brim is cut and worn flat; forming only sets it flat"
    assert (form["lays"], form["bends"], form["threads"]) == ([], [], [])


def _depth(point: tuple[float, float], polygon: list[list[float]]) -> float:
    """How far inside `polygon` the point lies; negative outside it."""
    x, y = point
    inside = False
    for (ax, ay), (bx, by) in zip(polygon, polygon[1:] + polygon[:1], strict=True):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            inside = not inside
    edge = distance_to_loop([x, y, 0.0], [(px, py, 0.0) for px, py in polygon])
    return edge if inside else -edge


Shape = list[list[list[float]]]
"""A band at one moment: per ruling, the points up it."""


@settings(max_examples=6, deadline=None)
@given(text=st.just(hat()) | hats())
def test_the_band_keeps_its_lengths_and_passes_through_no_other_piece_at_every_moment(
    text: str,
) -> None:
    data = hat_scene(text)
    brim, crown = pieces(data)["brim"], pieces(data)["crown"]
    brim_top = brim["assembled"]["z"] + brim["thickness"]
    as_cut: Shape = track(steps_named(data, "Close band into a ring")[0], "bends", "band")[
        "moments"
    ][0]
    crown_z: list[float] = []
    """Where the crown top is, once it is set in."""

    for step in data["steps"]:
        shapes: list[list[Shape]] = [b["moments"] for b in step["bends"] if b["name"] == "band"]
        rides: list[list[float]] = [lay["z"] for lay in step["lays"] if lay["piece"] == "crown"]
        if shapes and rides:
            assert len(rides[0]) == len(shapes[0]), step["title"]
        for k, shape in enumerate(shapes[0] if shapes else []):
            where = f"{step['title']}, moment {k}"
            # Isometric: every ruling keeps its length, and so does every line along the band.
            for was, now in zip(as_cut, shape, strict=True):
                for (a, b), (c, d) in zip(
                    itertools.pairwise(was), itertools.pairwise(now), strict=True
                ):
                    assert math.dist(c, d) == pytest.approx(math.dist(a, b), abs=1e-3), where
            for row in range(len(as_cut[0])):
                assert length([ruling[row] for ruling in shape]) == pytest.approx(
                    length([ruling[row] for ruling in as_cut]), rel=5e-3
                ), where
            at = rides[0][k] if rides else crown_z[-1] if crown_z else None
            for x, y, z in (point for ruling in shape for point in ruling):
                # Never below the brim's top face over the brim's leather.
                if z < brim_top - 1e-3:
                    assert z >= brim["assembled"]["z"], where
                    assert _depth((x, -y), brim["cutouts"][0]) > -0.01, where
                # Never inside the crown top, once it is set in.
                if at is not None and 0.01 < z - at < crown["thickness"] - 0.01:
                    assert _depth((x, -y), crown["outline"]) < 0.05, where
        crown_z += rides[0] if rides else []


@settings(max_examples=6, deadline=None)
@given(text=st.just(hat()) | hats())
def test_the_band_rolls_round_from_its_flat_cut_shape_until_its_ends_meet(text: str) -> None:
    data = hat_scene(text)
    band = pieces(data)["band"]
    roll = steps_named(data, "Close band into a ring")[0]

    moments = track(roll, "bends", "band")["moments"]
    assert len(moments) >= 8
    # It starts as cut: the Design frame's shape, level, lifted clear of the brim.
    start = moments[0]
    outline = [(x, -y, start[0][0][2]) for x, y in band["outline"]]
    assert {point[2] for ruling in start for point in ruling} == {start[0][0][2]}
    assert all(distance_to_loop(ruling[0], outline) < 0.01 for ruling in start)
    assert all(distance_to_loop(ruling[-1], outline) < 0.01 for ruling in start)
    # Its ends close steadily, and meet when it is rolled.
    gaps = [math.dist(shape[0][0], shape[-1][0]) for shape in moments]
    rolling = gaps[len(gaps) - 8 :]
    assert all(a > b for a, b in itertools.pairwise(rolling)), gaps
    assert gaps[-1] < 0.01
    assert math.dist(moments[-1][0][-1], moments[-1][-1][-1]) < 0.01
    holes = track(roll, "bends", "band")["holes"]
    assert [len(at) for at in holes] == [len(band["holes"])] * len(moments)


def test_the_sweatband_is_drawn_in_the_colour_of_its_own_leather(tmp_path: Path) -> None:
    # As heavy as the default, so the test hat's head opening still fits.
    sweatband = "{tannage: chrome, weight_oz: 3, temper: soft}"
    crown = "  - name: crown\n    outline:"
    text = hat().replace(crown, f"  - name: crown\n    material: {sweatband}\n    outline:")
    text += f"sweatband: {sweatband}\n"
    data = hat_scene(text)

    colours = {s["name"]: s["colour"] for s in data["supplies"]}
    by_piece = {p["name"]: p["colour"] for p in data["pieces"]}
    assert colours["band sweatband"] == by_piece["crown"]
    assert colours["band sweatband"] != by_piece["band"]
    sheet = render_build_sheet(tmp_path, text)
    assert "- Sweatband, chrome 3 oz, 44 mm wide" in sheet
    assert "sweatband leather weight" not in section(sheet, "Rules used")
