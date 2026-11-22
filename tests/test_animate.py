import json
import struct
import subprocess
from pathlib import Path

import pytest

from leatherwork.animate import AnimateError, animate_scene_file, render_frames
from tests.hat import hat
from tests.helpers import run_cli, write_design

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


def test_a_hat_animates_its_band_bending_round_between_cutting_and_stitching(
    tmp_path: Path,
) -> None:
    scene_file = tmp_path / "scene.json"
    assert run_cli("scene", write_design(tmp_path, hat()), "-o", scene_file).code == 0

    render_frames(scene_file, tmp_path, (160, 90), frame_step=60)

    keys = json.loads((tmp_path / "keys.json").read_text())
    captions = [k["caption"] for k in keys]
    assert "Cut out brim, band, crown" in captions[1]
    assert "Bend band round until its ends meet; join brim, band, crown" in captions[3]
    assert "Baseball stitch 3 runs (28, 129, 150 hole pairs)" in captions[4]
    # The stitching key frame looks at the back Seam: the test hat's band ends meet on +x
    # (the opening's start point), so the camera stands within 30 degrees of that side.
    x, y, _ = keys[4]["camera"]
    assert x > 0
    assert abs(y) < x * 0.58
