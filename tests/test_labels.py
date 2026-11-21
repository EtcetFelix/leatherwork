import xml.etree.ElementTree as ET
from pathlib import Path

from tests.helpers import SVG_NS, layer_path_extents, rectangle_design, run_cli, write_design


def layer_texts(svg_path: Path, layer: str) -> list[str]:
    root = ET.parse(svg_path).getroot()
    group = next(g for g in root.iter(f"{SVG_NS}g") if g.attrib.get("id") == layer)
    return ["".join(text.itertext()) for text in group.iter(f"{SVG_NS}text")]


def render(tmp_path: Path, design: str) -> Path:
    tmp_path.mkdir(exist_ok=True)
    out_dir = tmp_path / "out"
    result = run_cli("render", write_design(tmp_path, design), "-o", out_dir)
    assert result.code == 0, result.err
    return out_dir / "pattern.svg"


def with_piece_fields(design: str, fields: str) -> str:
    return design.replace("    outline:\n", f"{fields}    outline:\n", 1)


def test_each_piece_is_labelled_with_name_and_quantity_on_guide(tmp_path: Path) -> None:
    design = with_piece_fields(rectangle_design(100, 60, name="pocket"), "    quantity: 2\n")

    svg = render(tmp_path, design)

    assert layer_texts(svg, "GUIDE") == ["pocket", "Cut 2"]
    assert layer_texts(svg, "CUT") == []


def test_quantity_defaults_to_one(tmp_path: Path) -> None:
    assert layer_texts(render(tmp_path, rectangle_design(100, 60)), "GUIDE") == ["front", "Cut 1"]


def test_grain_arrow_follows_the_declared_direction(tmp_path: Path) -> None:
    vertical = render(tmp_path / "v", rectangle_design(100, 60))
    horizontal = render(
        tmp_path / "h", with_piece_fields(rectangle_design(100, 60), "    grain: horizontal\n")
    )

    [(vw, vh)] = layer_path_extents(vertical, "GUIDE")
    [(hw, hh)] = layer_path_extents(horizontal, "GUIDE")
    assert vh > 3 * vw
    assert hw > 3 * hh
    assert layer_path_extents(vertical, "CUT") == layer_path_extents(horizontal, "CUT")


def test_piece_names_are_escaped_in_the_svg(tmp_path: Path) -> None:
    svg = render(tmp_path, rectangle_design(100, 60, name='"a<b & c>"'))

    assert layer_texts(svg, "GUIDE")[0] == "a<b & c>"
