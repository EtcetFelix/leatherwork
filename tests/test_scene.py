import itertools
import json
import math
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tests.helpers import layer_paths, panel, run_cli, write_design

ITEMS = Path(__file__).parent.parent / "items"
CARD_HOLDERS = ["card-holder", "card-holder-fresh"]


def scene(tmp_path: Path, design: Path) -> dict[str, Any]:
    out = tmp_path / "scene.json"
    result = run_cli("scene", design, "-o", out)
    assert result.code == 0, result.err
    return json.loads(out.read_text())


@pytest.mark.parametrize("item", CARD_HOLDERS)
def test_both_card_holders_export_the_same_scene_every_time(item: str, tmp_path: Path) -> None:
    design = ITEMS / item / "design.yaml"
    first, second = tmp_path / "a.json", tmp_path / "b.json"

    assert run_cli("scene", design, "-o", first).code == 0
    assert run_cli("scene", design, "-o", second).code == 0

    assert first.read_bytes() == second.read_bytes()
    assert len(json.loads(first.read_text())["pieces"]) == 3


@st.composite
def stacks(draw: st.DrawFn) -> str:
    """2-4 equal panels of random weights in a random Layer Order, stitched left, bottom and
    right through every layer, with a Pocket under the front layer and maybe one on the back."""
    count = draw(st.integers(min_value=2, max_value=4))
    names = [f"p{i}" for i in range(count)]
    order = draw(st.permutations(names))
    pieces = "".join(
        panel(name, 100, 70).replace(
            "    outline:",
            f"    material: {{tannage: vegetable, weight_oz: {oz}, temper: firm}}\n    outline:",
        )
        for name in names
        for oz in [draw(st.integers(min_value=1, max_value=5))]
    )
    seams = "".join(
        f"    - name: {side}\n"
        f"      edges: [{', '.join(f'{{piece: {n}, edge: {side}}}' for n in names)}]\n"
        for side in ("left", "bottom", "right")
    )
    pockets = [(order[-1], draw(st.integers(min_value=1, max_value=4)))]
    if draw(st.booleans()):
        pockets.append((order[0], draw(st.integers(min_value=1, max_value=4))))
    pocket_text = "".join(
        f"  - name: slot {i}\n    opening: {{piece: {piece}, edge: top}}\n"
        f"    seams: [left, bottom, right]\n    contents: {{type: id-1-card, count: {cards}}}\n"
        for i, (piece, cards) in enumerate(pockets)
    )
    return (
        f"name: stack\nlayer_order: [{', '.join(order)}]\npieces:\n{pieces}"
        f"stitching:\n  pitch: 3.0\n  seams:\n{seams}pockets:\n{pocket_text}"
    )


def any_scene(design: str | None, item: str) -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmp:
        if design is None:
            return scene(Path(tmp), ITEMS / item / "design.yaml")
        return scene(Path(tmp), write_design(Path(tmp), design))


designs = given(design=st.none() | stacks(), item=st.sampled_from(CARD_HOLDERS))


def _height_ranges(data: dict[str, Any]) -> list[tuple[str, float, float]]:
    layers = [
        (p["name"], p["assembled"]["z"], p["assembled"]["z"] + p["thickness"])
        for p in data["pieces"]
    ]
    cards = [
        (
            f"card in {c['pocket']}",
            c["centre"][2] - c["size"][2] / 2,
            c["centre"][2] + c["size"][2] / 2,
        )
        for c in data["contents"]
    ]
    return layers + cards


@designs
def test_no_two_layers_or_cards_share_a_height(design: str | None, item: str) -> None:
    data = any_scene(design, item)

    ranges = sorted(_height_ranges(data), key=lambda r: r[1])
    assert all(top > bottom for _, bottom, top in ranges)
    for (a, _, a_top), (b, b_bottom, _) in itertools.pairwise(ranges):
        assert a_top <= b_bottom + 1e-4, f"{a} overlaps {b}"


@designs
def test_every_thread_point_is_a_hole_on_its_pieces_top_or_bottom_face(
    design: str | None, item: str
) -> None:
    data = any_scene(design, item)

    def on_face(point: list[float], face: str) -> bool:
        x, y, z = point[0], -point[1], point[2]
        for p in data["pieces"]:
            bottom = p["assembled"]["z"]
            height = bottom + p["thickness"] if face == "top" else bottom
            if abs(z - height) < 1e-3 and any(math.dist((x, y), h) < 1e-3 for h in p["holes"]):
                return True
        return False

    assert data["stitch_runs"]
    for run in data["stitch_runs"]:
        assert len(run["front"]) == len(run["back"])
        assert all(on_face(p, "top") for p in run["front"])
        assert all(on_face(p, "bottom") for p in run["back"])
        for f, b in zip(run["front"], run["back"], strict=True):
            assert math.dist(f[:2], b[:2]) < 1e-3, "front and back pass the same hole"


@designs
def test_thread_visits_the_runs_holes_in_order_and_a_shared_hole_once(
    design: str | None, item: str
) -> None:
    data = any_scene(design, item)

    for run in data["stitch_runs"]:
        steps = [math.dist(a[:2], b[:2]) for a, b in itertools.pairwise(run["front"])]
        # A step of two Pitches would skip a hole; a step of 0 would visit one twice.
        assert all(0.001 < s < 1.5 * data["pitch"] for s in steps), steps
    if design is not None:
        # The front layer is in every Seam, so the front thread passes each of its holes.
        front_layer = max(data["pieces"], key=lambda p: p["assembled"]["z"])
        [run] = data["stitch_runs"]
        visited = sorted((round(x, 3), round(-y, 3)) for x, y, _ in run["front"])
        assert visited == sorted((round(x, 3), round(y, 3)) for x, y in front_layer["holes"])


def test_the_shouldered_card_holder_is_one_59_hole_run(tmp_path: Path) -> None:
    # The first, hand-made animation counted 59 holes in its one run of stitching.
    data = scene(tmp_path, ITEMS / "card-holder" / "design.yaml")

    [run] = data["stitch_runs"]
    assert len(run["front"]) == 59


@pytest.mark.parametrize("item", CARD_HOLDERS)
def test_pieces_sit_on_the_hide_where_the_pattern_draws_them(item: str, tmp_path: Path) -> None:
    data = scene(tmp_path, ITEMS / item / "design.yaml")
    svg = ITEMS / item / "out" / "pattern.svg"
    cuts = layer_paths(svg, "CUT")

    view_box = ET.parse(svg).getroot().attrib["viewBox"].split()
    assert [data["hide"]["width"], data["hide"]["height"]] == pytest.approx(
        [float(v) for v in view_box[2:]], abs=0.001
    )
    for piece, cut in zip(data["pieces"], cuts, strict=True):
        dx, dy = piece["hide_offset"]
        on_hide = [(x + dx, y + dy) for x, y in piece["outline"]]
        assert all(min(math.dist(p, q) for q in cut.points) < 0.01 for p in on_hide)
        assert all(min(math.dist(p, q) for q in on_hide) < 1.0 for p in cut.points)


def test_cards_rest_on_the_pocket_bottom_between_their_layers(tmp_path: Path) -> None:
    data = scene(tmp_path, ITEMS / "card-holder" / "design.yaml")

    main = [c for c in data["contents"] if c["pocket"] == "main"]
    quick = [c for c in data["contents"] if c["pocket"] == "quick slot"]
    assert (len(main), len(quick)) == (4, 2)
    # Bottom Stitch Line at y = 62 - 3.2; cards 53.98 tall, centred across the 0-100 width.
    for c in main + quick:
        assert c["centre"][:2] == pytest.approx([50, -(58.8 - 53.98 / 2)], abs=0.01)
        assert c["inward"] == pytest.approx([0, -1, 0])
    pieces = {p["name"]: p for p in data["pieces"]}
    spine_top = pieces["spine"]["assembled"]["z"] + pieces["spine"]["thickness"]
    assert main[0]["centre"][2] == pytest.approx(spine_top + 0.38)
    assert pieces["front"]["assembled"]["z"] == pytest.approx(spine_top + 4 * 0.76)


def test_scene_schema_describes_the_output() -> None:
    result = run_cli("scene", "--schema")

    assert result.code == 0
    schema = json.loads(result.out)
    assert set(schema["properties"]) == {
        "name",
        "pitch",
        "hide",
        "pieces",
        "stitch_runs",
        "contents",
        "loads",
        "supplies",
        "brims",
        "steps",
    }
    assert "world" in schema["description"]


def test_scene_needs_a_layer_order(tmp_path: Path) -> None:
    text = (
        (ITEMS / "card-holder" / "design.yaml")
        .read_text()
        .replace("layer_order: [quick, spine, front]\n", "")
    )
    result = run_cli("scene", write_design(tmp_path, text), "-o", tmp_path / "s.json")

    assert result.code == 2
    assert "layer_order" in result.err
    assert not (tmp_path / "s.json").exists()


@pytest.mark.parametrize("item", CARD_HOLDERS)
def test_each_pockets_cards_are_drawn_in_that_pockets_own_colour(item: str, tmp_path: Path) -> None:
    data = scene(tmp_path, ITEMS / item / "design.yaml")

    colours: dict[str, set[tuple[float, ...]]] = {}
    for card in data["contents"]:
        colours.setdefault(card["pocket"], set()).add(tuple(card["colour"]))
    assert sorted(colours) == ["main", "quick slot"]
    assert all(len(found) == 1 for found in colours.values())
    assert colours["main"] != colours["quick slot"]


@pytest.mark.parametrize("item", CARD_HOLDERS)
def test_the_pattern_is_printed_on_paper_then_traced_on_the_leather_and_cut(
    item: str, tmp_path: Path
) -> None:
    printing, cutting = scene(tmp_path, ITEMS / item / "design.yaml")["steps"][:2]

    assert printing["lays_out"] and printing["note"] == "the Pattern printed on paper"
    assert cutting["cuts"] and cutting["note"].startswith("the Pattern laid on the leather")
