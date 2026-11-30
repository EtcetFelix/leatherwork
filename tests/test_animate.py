import json
import math
import re
import struct
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from leatherwork.animate import AnimateError, animate_scene_file, render_frames
from tests.helpers import run_cli, step_blocks

ITEMS = Path(__file__).parent.parent / "items"


def png_size(path: Path) -> tuple[int, int]:
    width, height = struct.unpack(">II", path.read_bytes()[16:24])
    return width, height


def video_stream(path: Path) -> dict[str, str]:
    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,duration",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(probe.stdout)["streams"][0]


def test_animate_writes_an_mp4_and_a_key_frame_strip(tmp_path: Path) -> None:
    video = tmp_path / "assembly.mp4"
    result = run_cli(
        "animate",
        ITEMS / "card-holder" / "design.yaml",
        "-o",
        video,
        "--resolution",
        "320x180",
        "--frame-step",
        "40",
    )

    assert result.code == 0, result.err
    stream = video_stream(video)
    assert (int(stream["width"]), int(stream["height"])) == (320, 180)
    assert 8 <= float(stream["duration"]) <= 40
    strip = tmp_path / "assembly-frames.png"
    width, height = png_size(strip)
    assert width >= 2 * 320
    assert height >= 180


def test_animate_without_blender_says_how_to_install_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))

    result = run_cli("animate", ITEMS / "card-holder" / "design.yaml", "-o", tmp_path / "a.mp4")

    assert result.code == 3
    assert "blender" in result.err.lower()
    assert "install" in result.err.lower()
    assert not (tmp_path / "a.mp4").exists()


def test_an_assembled_form_the_renderer_does_not_know_is_an_error(tmp_path: Path) -> None:
    scene_file = tmp_path / "scene.json"
    assert run_cli("scene", ITEMS / "card-holder" / "design.yaml", "-o", scene_file).code == 0
    scene = json.loads(scene_file.read_text())
    scene["pieces"][0]["assembled"] = {"form": "origami"}
    scene_file.write_text(json.dumps(scene))

    with pytest.raises(AnimateError, match="origami"):
        animate_scene_file(scene_file, tmp_path / "a.mp4", (320, 180), frame_step=40)


ALL_ITEMS = sorted(item.name for item in ITEMS.iterdir())
HATS = [item for item in ALL_ITEMS if "hat" in item]

Keys = Callable[[str], list[dict[str, Any]]]


@pytest.fixture(scope="module")
def key_frames(tmp_path_factory: pytest.TempPathFactory) -> Keys:
    """Each Item's key frames, rendered small and once: every phase's caption and where the
    camera stands (mm, the assembled Item's centre at x = y = 0, its bottom face at z = 0)."""
    rendered: dict[str, list[dict[str, Any]]] = {}

    def of(item: str) -> list[dict[str, Any]]:
        if item not in rendered:
            out = tmp_path_factory.mktemp(item)
            scene_file = out / "scene.json"
            assert run_cli("scene", ITEMS / item / "design.yaml", "-o", scene_file).code == 0
            render_frames(scene_file, out, (160, 90), frame_step=5000)
            rendered[item] = json.loads((out / "keys.json").read_text())
            assert len(rendered[item]) == len(list(out.glob("key_*.png")))
        return rendered[item]

    return of


def build_sheet(item: str) -> str:
    return (ITEMS / item / "out" / "build-sheet.md").read_text()


def key_named(keys: list[dict[str, Any]], words: str) -> dict[str, Any]:
    [found] = [key for key in keys if words in key["caption"]]
    return found


@pytest.mark.parametrize("item", ALL_ITEMS)
def test_every_build_sheet_step_has_a_phase_under_its_number_and_title(
    item: str, key_frames: Keys
) -> None:
    titles = [title for title, _ in step_blocks(build_sheet(item))]

    captions = [key["caption"] for key in key_frames(item)]

    named = [re.match(r"Build Sheet step (\d+): ([^\n]+)", caption) for caption in captions]
    shown = [(int(m[1]), m[2]) for m in named if m]
    assert list(dict.fromkeys(shown)) == list(enumerate(titles, start=1))
    # Then the contents go in, and the finished Item is shown.
    after = [caption for caption, m in zip(captions, named, strict=True) if not m]
    assert captions[-len(after) :] == after


@pytest.mark.parametrize("item", ALL_ITEMS)
def test_every_number_in_a_caption_is_on_the_build_sheet(item: str, key_frames: Keys) -> None:
    number = r"\d+(?:\.\d+)?"
    stated = set(re.findall(number, build_sheet(item)))

    for key in key_frames(item):
        for found in re.findall(number, key["caption"]):
            assert found in stated, key["caption"]


@pytest.mark.parametrize("item", HATS)
def test_a_hats_build_is_watched_from_where_each_step_shows(item: str, key_frames: Keys) -> None:
    keys = key_frames(item)
    first = keys.index(key_named(keys, "Close band into a ring\n"))
    last = keys.index(key_named(keys, "Fit the sweatband\nsaddle stitched"))

    for key in keys[first : last + 1]:
        x, y, z = key["camera"]
        # The band's ends meet on +x (where the opening's outline starts), so the build is
        # watched from that side, to the front.
        assert x > 0
        assert y < 0
        # The sweatband goes in from below; the crown top goes down inside the band, so it
        # is seen from overhead; the rest from above and to one side.
        caption = key["caption"]
        if "sweatband" in caption:
            assert z < 0
        elif "set into band" in caption:
            assert z > 3 * math.hypot(x, y)
        else:
            assert 0 < z < math.hypot(x, y)


def test_each_pocket_is_loaded_in_its_own_phase(key_frames: Keys) -> None:
    captions = [key["caption"] for key in key_frames("card-holder")]

    loading = [caption for caption in captions if "Load the Pockets" in caption]
    # Lowest first: the quick slot lies under the main Pocket.
    assert [caption.split("\n")[1] for caption in loading] == [
        "Pocket 'quick slot': 2 ID-1 cards",
        "Pocket 'main': 4 ID-1 cards",
    ]


@pytest.mark.parametrize("item", ["card-holder", "card-holder-fresh"])
def test_each_pocket_is_loaded_in_view_of_the_face_its_opening_is_on(
    item: str, key_frames: Keys
) -> None:
    keys = key_frames(item)

    # Both quick slots open on the back face (the bottom of the stack), the main Pockets on
    # the front (its top).
    assert key_named(keys, "Pocket 'quick slot'")["camera"][2] < 0
    assert key_named(keys, "Pocket 'main'")["camera"][2] > 0


@pytest.mark.parametrize("item", ALL_ITEMS)
def test_the_finished_item_is_shown_from_the_side_from_overhead_and_from_below(
    item: str, key_frames: Keys
) -> None:
    finished, above, back = key_frames(item)[-3:]

    assert finished["caption"].startswith("Finished: ")
    assert 0 < finished["camera"][2] < math.hypot(*finished["camera"][:2])
    assert above["caption"].startswith("Seen from above: ")
    # A true plan: straight over the Item's middle.
    assert above["camera"][:2] == pytest.approx([0, 0], abs=1e-6)
    assert above["camera"][2] > 0
    assert back["caption"].startswith("Turned over: the back of the ")
    assert back["camera"][2] < 0
