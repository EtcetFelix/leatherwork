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
