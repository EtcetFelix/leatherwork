import json
from pathlib import Path

import pytest

from tests.helpers import rectangle_design, run_cli, write_design


def test_schema_describes_the_design_format() -> None:
    result = run_cli("schema")

    assert result.code == 0
    schema = json.loads(result.out)
    assert schema["title"] == "Design"
    assert set(schema["required"]) == {"name", "pieces"}


def test_comments_are_allowed_in_a_design(tmp_path: Path) -> None:
    text = "# design intent: slim front pocket carry\n" + rectangle_design(100, 60)

    assert run_cli("check", write_design(tmp_path, text)).code == 0


@pytest.mark.parametrize(
    ("text", "field"),
    [
        ("name: x\npieces: []\n", "pieces"),
        (
            "name: x\npieces:\n"
            "  - outline: {start: [0, 0], segments: [{type: line, to: [1, 1]}]}\n",
            "pieces.0.name",
        ),
        (
            "name: x\npieces:\n  - name: a\n    outline:\n      start: [0, 0]\n"
            "      segments: [{type: line, to: [1, oops]}]\n",
            "pieces.0.outline.segments.0.line.to.1",
        ),
        (
            "name: x\ncolour: red\npieces:\n  - name: a\n    outline:\n"
            "      start: [0, 0]\n      segments: [{type: line, to: [1, 1]}]\n",
            "colour",
        ),
    ],
)
def test_invalid_design_errors_name_the_field(tmp_path: Path, text: str, field: str) -> None:
    result = run_cli("check", write_design(tmp_path, text))

    assert result.code == 2
    assert f"  {field}: " in result.err


def test_unparseable_yaml_is_reported_not_raised(tmp_path: Path) -> None:
    result = run_cli("check", write_design(tmp_path, "name: [unclosed\n"))

    assert result.code == 2
    assert "Invalid Design" in result.err


@pytest.mark.parametrize(
    ("order", "reason"),
    [
        ("[front, front]", "layer_order.1: lists Piece 'front' twice"),
        ("[front, bak]", "layer_order.1: no Piece named 'bak'"),
        ("[front]", "layer_order: leaves out Piece 'back'; list every Piece, back to front"),
    ],
)
def test_layer_order_must_list_every_piece_once(tmp_path: Path, order: str, reason: str) -> None:
    second = rectangle_design(10, 10, name="back").split("pieces:\n", 1)[1]
    text = f"layer_order: {order}\n" + rectangle_design(10, 10) + second

    result = run_cli("check", write_design(tmp_path, text))

    assert result.code == 2
    assert reason in result.err
