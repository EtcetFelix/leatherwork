"""`render` writes the Mock-up Checklist from the Design: everything the Build Sheet flags as
Provisional, each with how to measure or check it, so the list cannot go stale."""

import tempfile
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from tests.hat import hat
from tests.helpers import (
    card_slot,
    rectangle_design,
    run_cli,
    section,
    step_blocks,
    two_piece_seam,
    write_design,
)

PROVISIONAL_VALUE = " (**Provisional Value**: verify on a Mock-up)"
ORDER = "Its place in the order"


def render(directory: Path, design: str) -> tuple[str, str]:
    """(Build Sheet, Mock-up Checklist) rendered from the Design."""
    out = directory / "out"
    result = run_cli("render", write_design(directory, design), "-o", out)
    assert result.code == 0, result.err
    return (out / "build-sheet.md").read_text(), (out / "mockup-checklist.md").read_text()


def rows(checklist: str, heading: str) -> list[list[str]]:
    """The cells of each row of the table under a heading, without its two header rows."""
    table = [line for line in section(checklist, heading).splitlines() if line.startswith("|")]
    return [[cell.strip() for cell in line.strip("|").split("|")] for line in table[2:]]


def test_the_checklist_says_how_to_measure_each_provisional_value(tmp_path: Path) -> None:
    _, checklist = render(tmp_path, card_slot())

    assert checklist.startswith("# Mock-up Checklist: card slot\n")
    assert [
        "Pocket Clearance across the opening",
        "3 mm",
        "Load each Pocket fully and measure the gaps between the stack's sides and the Stitch "
        "Lines, left plus right.",
        "",
    ] in rows(checklist, "Provisional Values")


def test_the_checklist_lists_the_steps_whose_order_has_no_source(tmp_path: Path) -> None:
    _, checklist = render(tmp_path, card_slot())

    unsourced_order = [
        [step, what] for step, what, *_ in rows(checklist, "Provisional steps") if what == ORDER
    ]
    assert unsourced_order == [
        ["1. Print the Pattern", ORDER],
        ["3. Finish the hidden edges", ORDER],
        ["9. Load the Pockets", ORDER],
    ]


def test_the_checklist_quotes_each_method_that_has_no_source(tmp_path: Path) -> None:
    _, checklist = render(tmp_path, hat())

    assert [
        "8. Close band into a ring",
        "The backing strip has no holes: open each one through it with the scratch awl as the "
        "stitching reaches it.",
        "Did the method work as written? Note what you changed.",
        "",
    ] in rows(checklist, "Provisional steps")


def slot(count: int, reveal: int) -> str:
    return card_slot(
        pocket="  - name: quick slot\n"
        "    opening: {piece: front, edge: top}\n"
        "    seams: [left, bottom, right]\n"
        f"    contents: {{type: id-1-card, count: {count}}}\n"
        f"    reveal: {reveal}\n"
    )


designs = st.one_of(
    st.builds(rectangle_design, st.integers(40, 150), st.integers(40, 150)),
    st.builds(slot, st.integers(1, 6), st.integers(0, 40)),
    st.sampled_from([two_piece_seam(), hat()]),
    st.sampled_from(["vegetable", "chrome"]).map(
        lambda tannage: card_slot().replace("tannage: vegetable", f"tannage: {tannage}")
    ),
)


@settings(max_examples=15, deadline=None)
@given(design=designs)
def test_everything_the_build_sheet_flags_provisional_is_on_the_checklist(design: str) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        sheet, checklist = render(Path(tmp), design)

    flagged = [
        line.removeprefix("- ").removesuffix(PROVISIONAL_VALUE)
        for line in section(sheet, "Rules used").splitlines()
        if line.endswith(PROVISIONAL_VALUE)
    ]
    values = rows(checklist, "Provisional Values")
    assert [f"{name}: {value}" for name, value, _, _ in values] == flagged
    assert all(how and not measured for _, _, how, measured in values)

    steps = step_blocks(sheet)
    listed = rows(checklist, "Provisional steps")
    assert [step for step, what, *_ in listed if what == ORDER] == [
        f"{n}. {title}"
        for n, (title, text) in enumerate(steps, 1)
        if "(**Provisional**: order not sourced" in text.splitlines()[0]
    ]
    methods = [what for _, what, *_ in listed if what != ORDER]
    assert len(methods) == sum(
        text.count("(**Provisional**: method not sourced") for _, text in steps
    )
    assert all(f"{method} (**Provisional**: method not sourced" in sheet for method in methods)
    assert all(check and not result for *_, check, result in listed)
