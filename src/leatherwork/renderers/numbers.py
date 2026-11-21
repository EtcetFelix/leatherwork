"""The one number formatter every renderer writes numbers with, so output is byte-stable."""


def number(value: float, places: int | None = None) -> str:
    """`value` to a fixed number of decimal `places` (never "-0.000"), or, with no `places`,
    in its shortest form for people to read ("3", "0.4", "53.98")."""
    if places is None:
        return f"{value:g}"
    return f"{round(value, places) + 0.0:.{places}f}"
