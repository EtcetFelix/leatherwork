"""Check `assembly`: `check` says whether `scene` and `animate` will take the Design."""

import tempfile
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from tests.hat import allowance_hat, fold_hat, hat
from tests.helpers import run_cli, write_design
from tests.test_allowance_seams import laid, sandwiched
from tests.test_scene import stacks
from tests.test_wrap import hats

ITEMS = Path(__file__).parent.parent / "items"


def test_a_stacked_item_with_no_layer_order_is_warned_about_but_still_renders(
    tmp_path: Path,
) -> None:
    text = (ITEMS / "card-holder" / "design.yaml").read_text()
    design = write_design(tmp_path, text.replace("layer_order: [quick, spine, front]\n", ""))

    checked = run_cli("check", design)

    assert checked.code == 0, checked.out
    [line] = [x for x in checked.out.splitlines() if " assembly: " in x]
    assert line.startswith("WARN [warning] assembly: ")
    assert "`leatherwork scene`" in line
    assert "add layer_order" in line
    assert run_cli("render", design, "-o", tmp_path / "out").code == 0


def test_a_piece_with_no_material_is_named_by_the_assembly_check(tmp_path: Path) -> None:
    text = (ITEMS / "card-holder" / "design.yaml").read_text()
    lines = [x for x in text.splitlines(keepends=True) if "material:" not in x]

    checked = run_cli("check", write_design(tmp_path, "".join(lines)))

    [line] = [x for x in checked.out.splitlines() if " assembly: " in x]
    assert line.startswith("WARN [warning] assembly: ")
    assert "Piece 'quick' has no material; set its material" in line


def test_a_wrapped_item_that_cannot_assemble_is_blocked(tmp_path: Path) -> None:
    # The Pattern's BACK and FRONT ticks come from the scene, so a hat needs it to render.
    checked = run_cli("check", write_design(tmp_path, hat(kind="stacked")))

    assert checked.code == 1
    assert "FAIL [blocking] assembly: " in checked.out


@st.composite
def designs(draw: st.DrawFn) -> str:
    """Stacked Items and hats, some missing what the scene needs: a layer_order, a Piece's
    material, or the Seam kind the scene can lay; and Items lapping or turning an Allowance (a
    hat's crown folded on among them), some not drawn or ordered as it lies."""
    kind = draw(st.sampled_from(["lap", "fold-over", "sandwich", None]))
    if kind == "sandwich":
        order = draw(st.permutations(["under", "tab", "upper"]))
        return sandwiched(f"[{', '.join(order)}]", draw(st.sampled_from([92.8, 95.0])))
    if kind:
        order = draw(st.sampled_from(["[back, front]", "[front, back]"]))
        return laid(kind, order, draw(st.sampled_from([6.4, 0.0])))
    if draw(st.booleans()):
        return allowance_hat()
    if draw(st.booleans()):
        # A crown folded on, drawn for its fold or for a butt join (too small to lie on it).
        fold = fold_hat(offset=draw(st.sampled_from([3.2, 4.0])))
        butt = hat().replace("name: crown\n      kind: butt", "name: crown\n      kind: fold-over")
        return draw(st.sampled_from([fold, butt]))
    if draw(st.booleans()):
        return draw(st.just(hat()) | hats()).replace(
            "kind: butt", f"kind: {draw(st.sampled_from(['butt', 'stacked']))}"
        )
    text = draw(stacks())
    if draw(st.booleans()):
        text = "\n".join(x for x in text.splitlines() if not x.startswith("layer_order")) + "\n"
    if draw(st.booleans()):
        text = text.replace("    material:", "    # material:", 1)
    if draw(st.booleans()):
        text = text.replace("    - name: bottom\n", "    - name: bottom\n      kind: butt\n")
    return text


@settings(max_examples=20, deadline=None)
@given(text=designs())
def test_the_assembly_check_passes_exactly_when_scene_takes_the_design(text: str) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        design = write_design(Path(tmp), text)
        checked = run_cli("check", design)
        built = run_cli("scene", design, "-o", Path(tmp) / "scene.json")

    assert checked.code in (0, 1), checked.err
    [line] = [x for x in checked.out.splitlines() if " assembly: " in x]
    assert line.startswith("PASS") == (built.code == 0), (line, built.err)
