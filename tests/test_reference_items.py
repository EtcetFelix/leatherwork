import re
from pathlib import Path

import pytest

from tests.helpers import run_cli

ITEMS = Path(__file__).parent.parent / "items"


@pytest.mark.parametrize("item", sorted(p.name for p in ITEMS.iterdir()), ids=str)
def test_rendering_an_items_design_reproduces_its_committed_outputs(
    item: str, tmp_path: Path
) -> None:
    folder = ITEMS / item
    result = run_cli("render", folder / "design.yaml", "-o", tmp_path)

    assert result.code == 0, result.err
    committed = sorted(p.name for p in (folder / "out").iterdir())
    assert sorted(p.name for p in tmp_path.iterdir()) == committed
    for name in committed:
        assert (tmp_path / name).read_bytes() == (folder / "out" / name).read_bytes(), (
            f"{item}/out/{name} is stale; re-render with "
            f"`uv run leatherwork render items/{item}/design.yaml -o items/{item}/out`"
        )


DIMENSION = re.compile(r"(\d+\.\d+)(?: x (\d+\.\d+))? mm")


def _dimensions(text: str) -> set[str]:
    return {n for found in DIMENSION.findall(text) for n in found if n}


@pytest.mark.parametrize("item", sorted(p.name for p in ITEMS.iterdir()), ids=str)
def test_an_items_mockup_notes_state_no_dimension_the_build_sheet_does_not(item: str) -> None:
    folder = ITEMS / item
    sheet = [float(n) for n in _dimensions((folder / "out" / "build-sheet.md").read_text())]

    def on_sheet(stated: str) -> bool:
        places = len(stated.split(".")[1])
        return any(round(n, places) == float(stated) for n in sheet)

    stale = sorted(n for n in _dimensions((folder / "mockup.md").read_text()) if not on_sheet(n))
    assert not stale, (
        f"items/{item}/mockup.md states {', '.join(f'{n} mm' for n in stale)}, which "
        f"items/{item}/out/build-sheet.md does not: cite the Build Sheet (or the generated "
        "out/mockup-checklist.md) instead of copying its dimensions by hand"
    )


COUNT = re.compile(
    # A number, up to two words that are not units, then what it counts: "4 main cards".
    r"\b(\d+) (?:(?!(?:mm|oz|in|of)\b)[A-Za-z][\w-]* ){0,2}?"
    r"(page|sheet|hole|card|length|layer|stitch|piece|seam)(?:e?s)?\b",
    re.IGNORECASE,
)


def _counts(text: str) -> set[tuple[int, str]]:
    return {(int(n), noun.lower()) for n, noun in COUNT.findall(text)}


@pytest.mark.parametrize("item", sorted(p.name for p in ITEMS.iterdir()), ids=str)
def test_an_items_mockup_notes_state_no_count_the_build_sheet_or_check_does_not(
    item: str,
) -> None:
    folder = ITEMS / item
    generated = (folder / "out" / "build-sheet.md").read_text() + run_cli(
        "check", folder / "design.yaml"
    ).out

    stale = sorted(_counts((folder / "mockup.md").read_text()) - _counts(generated))
    assert not stale, (
        f"items/{item}/mockup.md counts {', '.join(f'{n} {noun}s' for n, noun in stale)}, which "
        f"neither items/{item}/out/build-sheet.md nor `leatherwork check` states: cite the "
        "generated file (the Build Sheet, the check report or out/mockup-checklist.md) instead "
        "of copying its counts by hand"
    )
