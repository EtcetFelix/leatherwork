import json
import re
import struct
import subprocess
from pathlib import Path

import pytest

from leatherwork.animate import AnimateError, animate_scene_file, render_frames
from tests.hat import hat
from tests.helpers import render_build_sheet, run_cli, step_blocks, write_design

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


def test_the_last_key_frames_show_the_finished_item_from_above_then_from_below(
    tmp_path: Path,
) -> None:
    scene_file = tmp_path / "scene.json"
    design = ITEMS / "card-holder-fresh" / "design.yaml"
    assert run_cli("scene", design, "-o", scene_file).code == 0
    top = max(
        p["assembled"]["z"] + p["thickness"] for p in json.loads(scene_file.read_text())["pieces"]
    )

    render_frames(scene_file, tmp_path, (160, 90), frame_step=60)

    keys = json.loads((tmp_path / "keys.json").read_text())
    assert len(keys) == len(list(tmp_path.glob("key_*.png")))
    finished, back = keys[-2], keys[-1]
    assert "Finished" in finished["caption"]
    assert finished["camera"][2] > top
    assert "back" in back["caption"]
    assert back["camera"][2] < 0


def test_a_hat_animates_the_build_sheets_steps_in_its_order_under_its_numbers(
    tmp_path: Path,
) -> None:
    scene_file = tmp_path / "scene.json"
    assert run_cli("scene", write_design(tmp_path, hat()), "-o", scene_file).code == 0

    render_frames(scene_file, tmp_path, (160, 90), frame_step=60)

    keys = json.loads((tmp_path / "keys.json").read_text())
    captions = [k["caption"] for k in keys]
    in_build_sheet_order(captions, render_build_sheet(tmp_path, hat()))
    assert "Cut out brim, band, crown" in captions[1]
    assert captions[2].endswith("\n610 stitch holes (3.85 mm Pitch)")
    assert captions[3:-2] == [
        "Build Sheet step 8: Close band into a ring",
        "Build Sheet step 8: Close band into a ring\n"
        "a backing strip glued behind Seam 'back', then stitched",
        "Build Sheet step 9: Sew crown into band inside out\nband turned inside out, grain side in",
        "Build Sheet step 9: Sew crown into band inside out\n"
        "crown set into band grain to grain, then stitched",
        "Build Sheet step 10: Turn band right side out",
        "Build Sheet step 11: Join band to brim\nbrim laid grain side up",
        "Build Sheet step 11: Join band to brim\n"
        "band stood in brim, backed with a strip, then stitched",
        "Build Sheet step 12: Wet-form brim\nbrim is cut and worn flat; forming only sets it flat",
        "Build Sheet step 14: Fit the sweatband",
    ]
    # The build is watched from between the back Seam and the front: the test hat's band ends
    # meet on +x (the opening's start point), so the camera stands on that side, to the front.
    # The sweatband goes in from below, so that step is watched from under the brim.
    for key in keys[3:-2]:
        x, y, z = key["camera"]
        assert x > 0
        assert y < 0
        assert (z < 0) == ("sweatband" in key["caption"])


def in_build_sheet_order(captions: list[str], sheet: str) -> None:
    """Every phase that names a Build Sheet step names it rightly, in the Build Sheet's order,
    and the stitch holes are punched in the phase of the step that punches them."""
    titles = [title for title, _ in step_blocks(sheet)]
    named = [re.match(r"Build Sheet step (\d+): ([^\n]+)", c) for c in captions]
    numbers = [int(m[1]) for m in named if m]
    assert numbers == sorted(numbers), captions
    for m in filter(None, named):
        assert titles[int(m[1]) - 1] == m[2]
    punch = titles.index("Punch the stitch holes") + 1
    [punching] = [c for c in captions if "stitch holes" in c]
    assert punching.startswith(f"Build Sheet step {punch}: Punch the stitch holes\n")


def test_a_card_holder_animates_gluing_then_punching_then_stitching(tmp_path: Path) -> None:
    scene_file = tmp_path / "scene.json"
    design = ITEMS / "card-holder" / "design.yaml"
    assert run_cli("scene", design, "-o", scene_file).code == 0

    render_frames(scene_file, tmp_path, (160, 90), frame_step=60)

    captions = [k["caption"] for k in json.loads((tmp_path / "keys.json").read_text())]
    in_build_sheet_order(captions, render_build_sheet(tmp_path, design.read_text()))
    assert captions[2:5] == [
        "Build Sheet step 4: Glue the Seams",
        "Build Sheet step 6: Punch the stitch holes\n171 stitch holes (3 mm Pitch)",
        "Build Sheet step 7: Saddle stitch",
    ]
    assert "Load the cards" in captions[5]
