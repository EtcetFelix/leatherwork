"""The Build Sheet names edges (front:mouth, band:top); the Pattern prints each named edge's
name on its Piece, so the maker can find it."""

import math
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from leatherwork.design import load_design
from tests.helpers import SVG_NS, pattern_sheets, run_cli

ITEMS = Path(__file__).parent.parent / "items"
ALL_ITEMS = sorted(item.name for item in ITEMS.iterdir())


def rendered(tmp_path: Path, item: str) -> Path:
    out = tmp_path / "out"
    assert run_cli("render", ITEMS / item / "design.yaml", "-o", out).code == 0
    return out


@pytest.mark.parametrize("item", ALL_ITEMS)
def test_every_named_edge_is_named_on_the_patterns_guide_layer(tmp_path: Path, item: str) -> None:
    design = load_design(ITEMS / item / "design.yaml")
    svg = ET.parse(rendered(tmp_path, item) / "pattern.svg").getroot()

    [guide] = [g for g in svg.iter(f"{SVG_NS}g") if g.get("id") == "GUIDE"]
    texts = [text.text for text in guide.iter(f"{SVG_NS}text")]
    for piece in design.pieces:
        for edge in piece.edge_names():
            assert edge in texts, (piece.name, edge)


@pytest.mark.parametrize("item", ALL_ITEMS)
def test_edge_names_are_printed_clear_of_the_stitch_holes(tmp_path: Path, item: str) -> None:
    design = load_design(ITEMS / item / "design.yaml")
    names = {edge for piece in design.pieces for edge in piece.edge_names()}
    sheets = pattern_sheets(rendered(tmp_path, item) / "pattern-a4.pdf")

    printed = 0
    for sheet in sheets:
        # Hole marks and start rings: the small closed circles on the sheet.
        rings = [
            points
            for _, points in sheet.paths
            if points and max(math.dist(points[0], p) for p in points) < 3
        ]
        centres = [
            (sum(x for x, _ in ring) / len(ring), sum(y for _, y in ring) / len(ring), ring)
            for ring in rings
        ]
        for (text, (x0, y0)), x1 in zip(sheet.text_origins, sheet.text_ends, strict=True):
            if text not in names:
                continue
            printed += 1
            for cx, cy, ring in centres:
                r = max(math.dist((cx, cy), p) for p in ring)
                # Page y runs up: a capital rises above the baseline, a descender drops below.
                inside_x = x0 - r < cx < x1 + r
                inside_y = y0 - 0.6 - r < cy < y0 + 2.5 + r
                assert not (inside_x and inside_y), (text, (cx, cy))
    assert printed >= len(names)
