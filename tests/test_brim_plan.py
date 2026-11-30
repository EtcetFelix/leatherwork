"""Seen from above, a hat's brim reads as the Design draws it: the head opening's outline, and
how wide the brim is at BACK, FRONT and the sides half-way between."""

import math
from pathlib import Path

import pytest

from tests.hat import REGULAR_OVAL, hat
from tests.test_wrap import hat_scene

ITEMS = Path(__file__).parent.parent / "items"


@pytest.mark.parametrize(
    ("text", "back", "side", "front"),
    [
        # The neck-shade hat's rim is the opening grown 85 mm and slid 15 mm back.
        # Slid along x, it is a little under 85 mm square out at the sides.
        ((ITEMS / "wide-brim-hat" / "design.yaml").read_text(), 100, 84.4, 70),
        # The ear-shade hat is 72 mm at the front and back, 100 at the sides.
        ((ITEMS / "wide-brim-hat-fresh" / "design.yaml").read_text(), 72, 100, 72),
        (hat(brim_width=90), 90, 90, 90),
    ],
    ids=["neck-shade", "ear-shade", "even"],
)
def test_the_scene_gives_the_brims_opening_and_its_width_at_back_sides_and_front(
    text: str, back: float, side: float, front: float
) -> None:
    [brim] = hat_scene(text)["brims"]

    assert brim["piece"] == "brim"
    # Round each brim the Designs draw, its widest and narrowest are among these four.
    widths = [(width["label"], width["mm"]) for width in brim["widths"]]
    assert [label for label, _ in widths] == ["BACK", "SIDE", "FRONT", "SIDE"]
    assert [mm for _, mm in widths] == pytest.approx([back, side, front, side], abs=0.5)
    for width in brim["widths"]:
        assert math.dist(width["inner"], width["outer"]) == pytest.approx(width["mm"], abs=1e-3)


def test_the_brims_opening_is_its_head_opening() -> None:
    [brim] = hat_scene(hat())["brims"]

    xs = [x for x, _ in brim["opening"]]
    ys = [y for _, y in brim["opening"]]
    assert max(xs) - min(xs) == pytest.approx(2 * REGULAR_OVAL.a, abs=0.01)
    assert max(ys) - min(ys) == pytest.approx(2 * REGULAR_OVAL.b, abs=0.01)


def test_a_flat_item_has_no_brim() -> None:
    assert hat_scene((ITEMS / "card-holder" / "design.yaml").read_text())["brims"] == []
