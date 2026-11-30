"""A run longer than a workable thread is sewn in lengths, joined mid-run; the Build Sheet's
Stitching tables show the split, and the lengths add up to the run."""

import re
import tempfile
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from tests.hat import hat, regular_opening
from tests.helpers import card_slot, render_build_sheet, section, step_blocks


def most_thread(sheet: str) -> float:
    rule = re.search(r"longest thread sewn as one length: (\d+) mm \(\*\*Provisional", sheet)
    assert rule, section(sheet, "Rules used")
    return float(rule[1])


def runs(sheet: str) -> list[tuple[str, int, float, list[int], list[float]]]:
    """Each run's name, holes, thread, and each length's holes and thread."""
    found: list[tuple[str, int, float, list[int], list[float]]] = []
    for name, holes, thread, lengths in re.findall(
        r"^\| ([^|]+?) \| (\d+) \| [\d.]+ mm \| (\d+) mm \| ([^|]+) \|$",
        section(sheet, "Stitching"),
        re.M,
    ):
        parts = re.findall(r"(\d+) holes, (\d+) mm", lengths)
        found.append(
            (
                name,
                int(holes),
                float(thread),
                [int(h) for h, _ in parts],
                [float(t) for _, t in parts],
            )
        )
    return found


def test_a_short_run_is_one_length(tmp_path: Path) -> None:
    [(_, holes, thread, each, threads)] = runs(render_build_sheet(tmp_path, card_slot()))

    assert each == [holes]
    assert threads == [thread]


def test_a_long_run_is_split_and_the_join_is_described(tmp_path: Path) -> None:
    sheet = render_build_sheet(tmp_path, hat())
    brim = next(run for run in runs(sheet) if run[0] == "brim")

    assert len(brim[3]) > 1
    join = dict(step_blocks(sheet))["Join band to brim"]
    assert f"in {len(brim[3])} lengths" in join
    assert "start the next length" in join


@settings(max_examples=6, deadline=None)
@given(
    head=st.floats(min_value=520, max_value=620),
    height=st.floats(min_value=95, max_value=127),
)
def test_every_length_is_workable_and_the_lengths_add_up_to_the_run(
    head: float, height: float
) -> None:
    with tempfile.TemporaryDirectory() as directory:
        sheet = render_build_sheet(Path(directory), hat(regular_opening(head), height))
    most = most_thread(sheet)
    tail_rule = re.search(r"thread tail allowance per stitching run: (\d+) mm", sheet)
    assert tail_rule
    tail = float(tail_rule[1])

    for name, holes, thread, each, threads in runs(sheet):
        assert sum(each) == holes, name
        assert all(t <= most for t in threads), name
        # Every length carries its own tails; the thread between them is the run's.
        assert abs(sum(threads) - tail * len(threads) - (thread - tail)) <= len(threads), name
