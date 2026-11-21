"""The Pattern: a Design's Pieces drawn at true scale, as the master SVG and printable PDFs."""

from dataclasses import dataclass

from leatherwork.design import Design
from leatherwork.renderers.pdf import PAPERS, Paper, Pdf, render_pdf
from leatherwork.renderers.svg import render_svg


@dataclass(frozen=True)
class Pattern:
    design: Design
    svg: str
    pdfs: dict[Paper, Pdf]


def render_pattern(design: Design) -> Pattern:
    return Pattern(
        design, render_svg(design), {paper: render_pdf(design, paper) for paper in PAPERS}
    )
