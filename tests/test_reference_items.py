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
