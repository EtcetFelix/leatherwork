"""Animate: render a scene JSON with Blender headless into an MP4 and a key-frame strip.

Blender only renders (ADR 0003): blender/animate.py reads the scene JSON and writes PNG frames
plus one key frame per phase; ffmpeg encodes them here.
"""

import math
import shutil
import subprocess
import tempfile
from pathlib import Path

BLENDER_SCRIPT = Path(__file__).parent / "blender" / "animate.py"
FPS = 30
STRIP_COLUMNS = 4
STRIP_TILE_WIDTH = 640

INSTALL_HINTS = {
    "blender": "install Blender 4.2 or newer (https://www.blender.org/download/, "
    "or your package manager, e.g. `pacman -S blender`) and put `blender` on PATH",
    "ffmpeg": "install ffmpeg (e.g. `pacman -S ffmpeg`) and put `ffmpeg` on PATH",
}


class AnimateError(Exception):
    """The animation could not be made; the message says why and what to do."""


def strip_path(video: Path) -> Path:
    """The key-frame strip written beside `video`: <stem>-frames.png."""
    return video.with_name(f"{video.stem}-frames.png")


def _tool(name: str) -> str:
    path = shutil.which(name)
    if path is None:
        raise AnimateError(f"`{name}` not found: {INSTALL_HINTS[name]}.")
    return path


def _run(command: list[str], what: str) -> None:
    done = subprocess.run(command, capture_output=True, text=True)
    if done.returncode != 0:
        tail = "\n".join((done.stdout + done.stderr).strip().splitlines()[-15:])
        raise AnimateError(f"{what} failed (exit {done.returncode}):\n{tail}")


def render_frames(
    scene_file: Path, out_dir: Path, resolution: tuple[int, int], frame_step: int = 1
) -> None:
    """Render `scene_file` with Blender into `out_dir`: frame_NNNN.png every `frame_step` frames,
    key_NN.png per phase and keys.json (each key frame's caption and camera position in mm,
    the assembled Item's centre at x = y = 0, its bottom face at z = 0)."""
    width, height = resolution
    _run(
        [
            _tool("blender"),
            "--background",
            "--factory-startup",
            "--python-exit-code",
            "1",
            "--python",
            str(BLENDER_SCRIPT),
            "--",
            str(scene_file),
            str(out_dir),
            f"{width}x{height}",
            str(frame_step),
        ],
        "Blender",
    )


def animate_scene_file(
    scene_file: Path, video: Path, resolution: tuple[int, int], frame_step: int = 1
) -> None:
    """Render `scene_file` to `video` (MP4) and its key-frame strip. `frame_step` renders every
    Nth frame and holds each for N frames, so a quick preview keeps the full duration."""
    _tool("blender")
    ffmpeg = _tool("ffmpeg")
    width, _ = resolution
    with tempfile.TemporaryDirectory(prefix="leatherwork-animate-") as tmp:
        frames = Path(tmp)
        render_frames(scene_file, frames, resolution, frame_step)
        keys = sorted(frames.glob("key_*.png"))
        if not keys:
            raise AnimateError("Blender wrote no key frames")
        video.parent.mkdir(parents=True, exist_ok=True)
        _run(
            [
                ffmpeg,
                "-v",
                "error",
                "-y",
                "-framerate",
                f"{FPS}/{frame_step}",
                "-pattern_type",
                "glob",
                "-i",
                str(frames / "frame_*.png"),
                "-r",
                str(FPS),
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-crf",
                "20",
                "-movflags",
                "+faststart",
                str(video),
            ],
            "ffmpeg (video)",
        )
        columns = min(STRIP_COLUMNS, len(keys))
        rows = math.ceil(len(keys) / columns)
        tile = min(width, STRIP_TILE_WIDTH)
        _run(
            [
                ffmpeg,
                "-v",
                "error",
                "-y",
                "-pattern_type",
                "glob",
                "-i",
                str(frames / "key_*.png"),
                "-vf",
                f"scale={tile}:-2,tile={columns}x{rows}:padding=4",
                "-frames:v",
                "1",
                "-update",
                "1",
                str(strip_path(video)),
            ],
            "ffmpeg (key-frame strip)",
        )
