"""Everything the site states about the engine and the Items, read from their real outputs.

Writes site/src/data/facts.json (the CLI's commands, each shown Item's Build Sheet figures and
Check results), draws the line art in site/src/assets/views/ from the Designs, and copies each
shown Item's Pattern files and animation into site/public/assets/.
With --check it writes nothing and exits 1 naming whatever is stale; tests/test_site_facts.py
runs that, so `make check` fails when the site falls behind the engine or the Items.

Usage: uv run python site/scripts/site_facts.py [--check]

The rasters beside the copies are made by hand from them (provenance):
  pdftoppm -r 80 -png site/public/assets/card-holder/pattern-a4.pdf a4   (a4-1.png, a4-2.png)
  ffmpeg -ss 14.5 -i site/public/assets/card-holder/assembly.mp4 -frames:v 1 -q:v 4 poster.jpg
  ffmpeg -ss 12.5 -i site/public/assets/wide-brim-hat/assembly.mp4 -frames:v 1 -q:v 4 poster.jpg
"""

import argparse
import io
import json
import os
import re
import sys
from contextlib import redirect_stdout
from pathlib import Path

from envelope_art import pieces, view

from leatherwork.checks import CheckResult, run_checks
from leatherwork.cli import main as leatherwork
from leatherwork.design import load_design
from leatherwork.renderers.pattern import render_pattern

REPO = Path(__file__).resolve().parents[2]
FACTS = REPO / "site/src/data/facts.json"
ASSETS = REPO / "site/public/assets"
VIEWS = REPO / "site/src/assets/views"
PATTERN_FILES = ("out/pattern-a4.pdf", "out/pattern-letter.pdf", "out/pattern.svg")
SHOWN: dict[str, tuple[str, ...]] = {
    "card-holder": (*PATTERN_FILES, "assembly.mp4"),
    "card-holder-fresh": PATTERN_FILES,
    "wide-brim-hat": (*PATTERN_FILES, "assembly.mp4"),
}
"""Each Item the site shows, and the files of it the site serves."""


def one(pattern: str, text: str) -> re.Match[str]:
    found = re.search(pattern, text, re.MULTILINE)
    if found is None:
        raise ValueError(f"site_facts.py expects /{pattern}/ in:\n{text[:400]}")
    return found


def spread(values: list[float]) -> str:
    low, high = min(values), max(values)
    return f"{low:.2f}" if low == high else f"{low:.2f} to {high:.2f}"


def commands() -> list[dict[str, str]]:
    """The CLI's commands and their one-line help, from `leatherwork --help`."""
    os.environ["COLUMNS"] = "500"  # one line per command, however long its help
    out = io.StringIO()
    try:
        with redirect_stdout(out):
            leatherwork(["--help"])
    except SystemExit:
        pass
    names = one(r"\{([a-z,]+)\}", out.getvalue())[1].split(",")
    return [
        {"name": name, "help": one(rf"^\s+{name}\s+(\S.*)$", out.getvalue())[1]} for name in names
    ]


def check_cells(results: list[CheckResult]) -> dict[str, list[str]]:
    """What each kind of Check measured on one Item, as the lines of a chart cell."""
    failed = [r.message for r in results if not r.passed]
    if failed:
        raise ValueError(f"the site only shows Items whose Checks pass: {failed}")
    by_kind: dict[str, list[str]] = {}
    for r in results:
        by_kind.setdefault(r.check, []).append(r.message)

    def cell(kind: str, messages: list[str]) -> list[str]:
        text = "\n".join(messages)
        if kind == "closed-outline":
            return [f"{len(messages)} outlines closed"]
        if kind == "seam-hole-count":
            spacings = [float(v) for v in re.findall(r"([\d.]+) mm on ", text)]
            pitch = one(r"the ([\d.]+) mm Pitch; within (\d+)%", text)
            return [
                f"{len(messages)} Seams, holes {spread(spacings)} mm apart",
                f"{pitch[1]} mm Pitch, within {pitch[2]}%",
            ]
        if kind == "stitch-line-offset":
            offsets = [float(v) for m in re.findall(r"is ([\d.]+) to ([\d.]+) mm", text) for v in m]
            allowed = one(r"allowed ([\d.]+) to ([\d.]+) mm", text)
            return [f"{spread(offsets)} mm in", f"{allowed[1]} to {allowed[2]} mm allowed"]
        if kind == "seam-allowance":
            strains = re.findall(r"Seam '(.+?)' \((.+?)\): .* strained ([\d.]+)%", text)
            allowed = one(r"within (\d+)%", text)
            return [f"{seam} ({k}): {s}% strain" for seam, k, s in strains] + [
                f"within {allowed[1]}%"
            ]
        if kind == "thread-passes":
            passes = one(r"(\d+) holes: no hole carries more than (\d+) thread passes", text)
            return [f"{passes[1]} holes", f"at most {passes[2]} passes each"]
        if kind == "pocket-fit":
            fits = re.findall(
                r"'(.+?)' holds .*?: (\S+) x (\S+) mm inside.*needs (\S+) x (\S+)", text
            )
            return [f"{name}: {w} x {h} mm, needs {nw} x {nh}" for name, w, h, nw, nh in fits]
        if kind == "pocket-closed":
            cells: list[str] = []
            for message in messages:
                name = one(r"Pocket '(.+?)' is closed", message)[1]
                gaps = re.findall(r"\(([\d.]+) mm between", message)
                cells.append(f"{name}: closed" + "".join(f", {g} mm gap declared" for g in gaps))
            return cells
        if kind == "pocket-reach":
            reaches = re.findall(
                r"Pocket '(.+?)': .*? stand ([\d.]+) mm out of \S+, bare on the (\w+)", text
            )
            return [f"{name}: {mm} mm bare on the {face}" for name, mm, face in reaches]
        if kind == "wrap-ends":
            ends = one(r"\(([\d.]+) and ([\d.]+) mm\)", text)
            return [f"Ends {ends[1]} and {ends[2]} mm"]
        if kind == "assembly":
            return ["Goes together in 3D"]
        if kind == "head-opening":
            fit = one(r"is ([\d.]+) mm round; a ([\d.]+) mm head needs ([\d.]+) mm", text)
            return [f"{fit[1]} mm round", f"{fit[2]} mm head needs {fit[3]}"]
        if kind == "head-oval":
            oval = one(r"oval (\S+) x (\S+) mm .* needs (\S+) x (\S+) mm", text)
            return [f"{oval[1]} x {oval[2]} mm", f"needs {oval[3]} x {oval[4]}"]
        if kind == "wrap-edges":
            joins = re.findall(r"Seam '(.+?)': \S+ is (\S+) mm long and \S+ is (\S+) mm", text)
            return [f"{seam}: {own} and {far} mm" for seam, own, far in joins]
        if kind == "crown-inset":
            inset = one(r"stands ([\d.]+) mm in from .* end arcs are ([\d.]+) mm", text)
            return [f"{inset[1]} mm in", f"end arcs {inset[2]} mm"]
        if kind in ("crown-height", "brim-width"):
            size = one(r" (?:stands|is) ([\d.]+(?: to [\d.]+)?) mm (high|wide)", text)
            usual = one(r"usually (.+) mm", text)
            return [f"{size[1]} mm {size[2]}", f"usually {usual[1]}"]
        if kind == "mockup-sheet":
            whole = len(re.findall(r"is whole on A4", text))
            tiled = len(messages) - whole
            return [f"{whole} whole on A4" + (f", {tiled} tiled with marks" if tiled else "")]
        if kind == "test-square":
            sheets = re.findall(r"(A4|Letter) PDF: (\d+) of (\d+) sheets", text)
            return [f"{paper}: {good} of {total}" for paper, good, total in sheets]
        raise ValueError(f"site_facts.py has no chart cell for Check '{kind}'; add one")

    cells = {kind: cell(kind, messages) for kind, messages in by_kind.items()}
    empty = [kind for kind, lines in cells.items() if not lines]
    if empty:
        raise ValueError(f"no figures read from the messages of {empty}")
    return cells


def item_facts(slug: str) -> dict[str, object]:
    """One Item's Brief and figures, from its committed files and a fresh run of its Checks."""
    folder = REPO / "items" / slug
    sheet = (folder / "out/build-sheet.md").read_text()
    results = run_checks(render_pattern(load_design(folder / "design.yaml")))
    messages = "\n".join(r.message for r in results)

    materials = re.findall(
        r"^\| \w+ \| ([\d.]+) oz \([\d.]+ mm\) \| \w+ \| ([^|]+) \| [^|]+ "
        r"\| ([\d.]+) cm² \(([\d.]+) ft²\) \|$",
        sheet,
        re.MULTILINE,
    )
    runs = re.findall(
        r"^\| [^|]+ \| (\d+) \| [\d.]+ mm \| (\d+) mm \| [^|]+ \|$", sheet, re.MULTILINE
    )
    if not materials or not runs:
        raise ValueError(f"{slug}: no Materials or Stitching run rows read from its Build Sheet")
    in_all = re.search(r"(\d+) holes in all", sheet)
    head = re.search(
        r"^Head circumference: \d+ mm \(([\d.]+) cm\), US hat size ([\d /]+) \(",
        sheet,
        re.MULTILINE,
    )
    return {
        "name": one(r"^# Build Sheet: (.+)$", sheet)[1],
        "brief": one(r"\A# Brief\n\n(.+)$", (folder / "brief.md").read_text())[1],
        "difficulty": one(r"^Difficulty: (\w+)", sheet)[1],
        "time": one(r"^Estimated build time: about (.+?), from", sheet)[1],
        "head": {"cm": head[1], "usSize": head[2]} if head else None,
        "leather": [{"oz": oz, "pieces": pieces} for oz, pieces, _, _ in materials],
        "leatherCm2": f"{sum(float(cm2) for _, _, cm2, _ in materials):.0f}",
        "leatherFt2": f"{sum(float(ft2) for _, _, _, ft2 in materials):.2f}",
        "pitch": one(r"^Pitch: ([\d.]+) mm", sheet)[1],
        "holeSize": one(r"cutting ([\d.]+-[\d.]+) mm holes", sheet)[1],
        "threadSize": one(r"^- Thread, ([\d.]+-[\d.]+) mm", sheet)[1],
        "tools": re.findall(
            r"^- (.+)$", one(r"^## Tools\n\n((?:- .+\n)+)", sheet)[1], re.MULTILINE
        ),
        "runs": len(runs),
        "holes": in_all[1] if in_all else str(sum(int(holes) for holes, _ in runs)),
        "threadMm": sum(int(thread) for _, thread in runs),
        "pieces": [
            {"name": name, "width": width, "height": height}
            for name, width, height in re.findall(
                r"Piece '(.+?)' \(([\d.]+) x ([\d.]+) mm\)", messages
            )
        ],
        "pockets": [
            {"name": name, "cards": cards}
            for name, cards in re.findall(r"Pocket '(.+?)' holds (\d+) ", messages)
        ],
        "checks": check_cells(results),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="write nothing; exit 1 if stale")
    check: bool = parser.parse_args().check

    facts = {"commands": commands(), "items": {slug: item_facts(slug) for slug in SHOWN}}
    wanted: dict[Path, bytes] = {
        FACTS: (json.dumps(facts, indent=2, ensure_ascii=False) + "\n").encode()
    }
    designs = {slug: load_design(REPO / "items" / slug / "design.yaml") for slug in SHOWN}
    art = {
        "view-a.svg": view(designs["card-holder"], back=True),
        "view-b.svg": view(designs["card-holder-fresh"], back=True),
        "pieces-a.svg": pieces(designs["card-holder"]),
        "pieces-b.svg": pieces(designs["card-holder-fresh"]),
        "pieces-hat.svg": pieces(designs["wide-brim-hat"]),
    }
    wanted.update({VIEWS / name: svg.encode() for name, svg in art.items()})
    for slug, files in SHOWN.items():
        for name in files:
            wanted[ASSETS / slug / Path(name).name] = (REPO / "items" / slug / name).read_bytes()

    stale = [
        path for path, data in wanted.items() if not path.exists() or path.read_bytes() != data
    ]
    if check:
        if stale:
            names = ", ".join(str(path.relative_to(REPO)) for path in stale)
            sys.exit(f"Stale: {names}. Run `uv run python site/scripts/site_facts.py`.")
        return
    for path in stale:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(wanted[path])
        print(f"wrote {path.relative_to(REPO)}")


if __name__ == "__main__":
    main()
