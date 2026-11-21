"""Leather rules: every number the engine applies to leather, with where it came from.

To add a rule, define a `Rule` here with its value and unit, and either a `source` URL from
docs/research or `source=None`, which marks it a Provisional Value. Whatever applies a rule
records it (see `renderers.build_sheet`), so the Build Sheet can cite or flag it.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    name: str
    value: float
    unit: str
    source: str | None
    """URL backing the value; None marks a Provisional Value awaiting a Mock-up."""

    @property
    def provisional(self) -> bool:
        return self.source is None


OZ_TO_MM = Rule(
    "leather thickness per oz of weight (nominal)",
    0.4,
    "mm/oz",
    "https://weaverleathersupply.com/pages/leather-thickness",
)

CUTTING_WASTE = Rule("leather cutting waste allowance on net Piece area", 15, "%", None)

STITCH_OFFSET_MIN = Rule(
    "Stitch Line offset from the edge, minimum",
    3.2,
    "mm",
    "https://www.weaverleathersupply.com/pages/how-to-use-a-stitch-groover-a-leathercraft-essential-explained",
)

STITCH_OFFSET_MAX = Rule(
    "Stitch Line offset from the edge, maximum unless the stack is thicker",
    4.8,
    "mm",
    STITCH_OFFSET_MIN.source,
)

STITCH_OFFSET_PER_THICKNESS = Rule(
    "Stitch Line offset per mm of stacked leather thickness (Stohlman)",
    1,
    "mm/mm",
    "https://makezine.com/article/craft/yarncraft/handstitch-leather/",
)

HOLE_SPACING_TOLERANCE = Rule(
    "hole spacing allowed off Pitch so every side of a Seam gets the same hole count",
    10,
    "%",
    None,
)

THREAD_PER_SEAM_LENGTH = Rule(
    "saddle-stitch thread length per length of Stitch Line",
    4,
    "x",
    "https://weaverleathersupply.com/pages/hand-sewing-leather",
)
