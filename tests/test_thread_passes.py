"""A stitch hole is cut for one saddle or baseball stitch: two needles through it. A hole two
stitching runs share carries twice that, and Check `thread-passes` blocks it."""

import re
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from tests.hat import hat, regular_opening
from tests.helpers import run_cli, write_design


def _square(name: str, x: float, y: float) -> str:
    return f"""\
  - name: {name}
    outline:
      start: [{x}, {y}]
      segments:
        - {{type: line, to: [{x + 40}, {y}], edge: top}}
        - {{type: line, to: [{x + 40}, {y + 40}], edge: right}}
        - {{type: line, to: [{x}, {y + 40}], edge: bottom}}
        - {{type: line, to: [{x}, {y}], edge: left}}
"""


CORNER_SHARED = f"""\
name: corner
material: {{tannage: vegetable, weight_oz: 3, temper: firm}}
pieces:
{_square("middle", 0, 0)}{_square("beside", 40, 0)}{_square("below", 0, 40)}stitching:
  pitch: 3.2
  seams:
    - name: side
      kind: butt
      edges: [{{piece: middle, edge: right}}, {{piece: beside, edge: left}}]
    - name: foot
      kind: butt
      edges: [{{piece: middle, edge: bottom}}, {{piece: below, edge: top}}]
"""


def passes_line(design: str, tmp_path: Path) -> str:
    out = run_cli("check", write_design(tmp_path, design)).out
    found = re.search(r"^(PASS|FAIL) \[blocking\] thread-passes: .*$", out, re.M)
    assert found, out
    return found[0]


def test_a_hole_two_runs_share_carries_four_passes_and_blocks(tmp_path: Path) -> None:
    line = passes_line(CORNER_SHARED, tmp_path)

    # Seams 'side' and 'foot' are each a run of their own and both end at middle's corner hole.
    assert line.startswith("FAIL")
    assert "1 hole on middle carries 4 thread passes" in line
    assert "Seams 'side' and 'foot'" in line
    assert "a hole cut 1.5x the thread takes 2" in line
    assert "stop one Seam's Stitch Line a stitch short of the other's" in line


def test_a_hat_has_no_hole_over_its_thread(tmp_path: Path) -> None:
    line = passes_line(hat(), tmp_path)

    assert line.startswith("PASS")
    assert "no hole carries more than 2 thread passes" in line


@settings(max_examples=8, deadline=None)
@given(
    head=st.floats(min_value=520, max_value=620),
    height=st.floats(min_value=95, max_value=127),
    inset=st.floats(min_value=6, max_value=14),
)
def test_no_generated_hat_has_a_hole_over_its_thread(
    head: float, height: float, inset: float
) -> None:
    import tempfile

    with tempfile.TemporaryDirectory() as directory:
        line = passes_line(hat(regular_opening(head), height, inset), Path(directory))

    assert line.startswith("PASS"), line
