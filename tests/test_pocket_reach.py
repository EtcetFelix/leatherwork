"""A Pocket's Reveal is left bare so its contents can be gripped: Check `pocket-reach` fails a
stack whose other Pocket's contents lie over that bare face."""

from pathlib import Path

from tests.helpers import run_cli, write_design


def nested(order: str) -> str:
    """Two Pockets, main between back and middle, quick between middle and quick, every card
    resting on the shared bottom Seam."""
    three = "{piece: back, edge: %s}, {piece: middle, edge: %s}, {piece: quick, edge: %s}"
    two = "{piece: back, edge: %s}, {piece: middle, edge: %s}"
    return f"""\
name: nested slots
material: {{tannage: vegetable, weight_oz: 2, temper: medium}}
layer_order: {order}
pieces:
  - name: back
    outline:
      start: [0, 0]
      segments:
        - {{type: line, to: [100, 0]}}
        - {{type: line, to: [100, 16.8]}}
        - {{type: line, to: [100, 28.8], edge: right upper}}
        - {{type: line, to: [100, 62], edge: right lower}}
        - {{type: line, to: [0, 62], edge: bottom}}
        - {{type: line, to: [0, 28.8], edge: left lower}}
        - {{type: line, to: [0, 16.8], edge: left upper}}
        - {{type: line, to: [0, 0]}}
  - name: middle
    outline:
      start: [0, 13.6]
      segments:
        - {{type: line, to: [100, 13.6], edge: mouth}}
        - {{type: line, to: [100, 28.8], edge: right upper}}
        - {{type: line, to: [100, 62], edge: right lower}}
        - {{type: line, to: [0, 62], edge: bottom}}
        - {{type: line, to: [0, 28.8], edge: left lower}}
        - {{type: line, to: [0, 13.6], edge: left upper}}
  - name: quick
    outline:
      start: [0, 25.6]
      segments:
        - {{type: line, to: [100, 25.6], edge: mouth}}
        - {{type: line, to: [100, 62], edge: right}}
        - {{type: line, to: [0, 62], edge: bottom}}
        - {{type: line, to: [0, 25.6], edge: left}}
stitching:
  pitch: 3.0
  seams:
    - name: left upper
      edges: [{two % ("left upper", "left upper")}]
    - name: left lower
      edges: [{three % ("left lower", "left lower", "left")}]
    - name: bottom
      edges: [{three % ("bottom", "bottom", "bottom")}]
    - name: right lower
      edges: [{three % ("right lower", "right lower", "right")}]
    - name: right upper
      edges: [{two % ("right upper", "right upper")}]
pockets:
  - name: main
    opening: {{piece: middle, edge: mouth}}
    seams: [left upper, left lower, bottom, right lower, right upper]
    contents: {{type: id-1-card, count: 4}}
    reveal: 11
  - name: quick slot
    opening: {{piece: quick, edge: mouth}}
    seams: [left lower, bottom, right lower]
    contents: {{type: id-1-card, count: 2}}
    reveal: 23
"""


def reach_lines(tmp_path: Path, order: str) -> list[str]:
    out = run_cli("check", write_design(tmp_path, nested(order))).out
    return [line for line in out.splitlines() if "pocket-reach" in line]


def test_cards_lying_over_another_pockets_reveal_fail_the_check(tmp_path: Path) -> None:
    main, quick = reach_lines(tmp_path, "[back, middle, quick]")

    # Both stacks rest on the bottom Seam's Stitch Line, 3.2 mm up from y = 62, so their tops
    # are level at 62 - 3.2 - 53.98 = 4.82: 8.78 mm above middle:mouth, 20.78 above quick:mouth.
    assert main.startswith("FAIL [blocking] pocket-reach: Pocket 'main'")
    assert "stand 8.8 mm out of middle:mouth, bare on the front" in main
    assert "Pocket 'quick slot''s cards lie over that face, 8.8 mm above middle:mouth" in main
    assert quick.startswith("PASS [blocking] pocket-reach: Pocket 'quick slot'")
    assert "stand 20.8 mm out of quick:mouth, bare on the front" in quick


def test_pockets_on_opposite_faces_leave_both_reveals_bare(tmp_path: Path) -> None:
    main, quick = reach_lines(tmp_path, "[quick, back, middle]")

    assert main.startswith("PASS [blocking] pocket-reach: Pocket 'main'")
    assert "bare on the front; no other Pocket's cards lie over it" in main
    assert quick.startswith("PASS [blocking] pocket-reach: Pocket 'quick slot'")
    assert "bare on the back" in quick
