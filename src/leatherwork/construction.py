"""Construction: the ordered steps and tool kit for making an Item, derived from its Design.

Steps follow the research's canonical order (docs/research/01 §3): cut, finish the edges a
pocket hides, glue, mark, punch, stitch, finish the edges. A step appears only when the Design
needs it, and its tools are the tool kit.
"""

from dataclasses import dataclass

from leatherwork.design import Design, Piece, Pocket
from leatherwork.rules import (
    THREAD_FOR_MEDIUM_STACK,
    THREAD_FOR_THICK_STACK,
    THREAD_FOR_THIN_STACK,
    THREAD_PER_SEAM_LENGTH,
    THREAD_TAIL_PER_RUN,
    Rule,
)
from leatherwork.stitching import SeamLayout, StitchRun, seam_layouts, stitch_runs

_ATKINSON = "https://www.ianatkinson.net/leather/learn/leatherguide.htm"
_WEAVER_SEWING = "https://weaverleathersupply.com/pages/hand-sewing-leather"
_WEAVER_GROOVER = "https://www.weaverleathersupply.com/pages/how-to-use-a-stitch-groover-a-leathercraft-essential-explained"
_WEAVER_BURNISHING = "https://www.weaverleathersupply.com/pages/burnishing-leather"
_TANDY_CEMENT = "https://tandyleather.com/blogs/tandy-blog/leathercraft-essentials-contact-cement-vs-rubber-cement"

_IDENTITY_CHROME = (
    "https://cdn.shopify.com/s/files/1/0577/8253/4343/files/"
    "Identity_Guides_Edge_Finishing_Chrome_Leaher.pdf"
)

_BURNISH_TOOLS = ("Edge beveler", "Sandpaper", "Slicker", "Tokonole or gum tragacanth")
_PAINT_TOOLS = ("Sandpaper", "Edge paint")


@dataclass(frozen=True)
class Step:
    title: str
    sources: tuple[str, ...]
    """URLs backing the step and its place in the order; none marks it provisional."""
    actions: tuple[str, ...]
    tools: tuple[str, ...]


def _chrome(design: Design, piece: Piece) -> bool:
    material = design.material_for(piece)
    return material is not None and material.tannage == "chrome"


def _edges(layout: SeamLayout) -> str:
    return ", ".join(f"{line.piece}:{line.edge}" for line in layout.lines)


def _thread_and_needles(layouts: list[SeamLayout], used: list[Rule]) -> tuple[str, str]:
    stacks = [layout.stack_mm for layout in layouts if layout.stack_mm is not None]
    if len(stacks) < len(layouts):
        return "Thread (set the material to size it)", "Harness needles x2"
    stack = max(stacks)
    if stack <= THREAD_FOR_THIN_STACK.value:
        used.append(THREAD_FOR_THIN_STACK)
        return "Thread, 0.4-0.6 mm", "Harness needles x2, size 2-4"
    if stack <= THREAD_FOR_MEDIUM_STACK.value:
        used.append(THREAD_FOR_MEDIUM_STACK)
        return "Thread, 0.6-0.8 mm", "Harness needles x2, size 0-2"
    used.append(THREAD_FOR_THICK_STACK)
    return "Thread, 1.0 mm or heavier", "Harness needles x2, to suit the thread"


def _print_step() -> Step:
    return Step(
        "Print the Pattern",
        (),
        (
            "Print pattern-a4.pdf or pattern-letter.pdf at 100% scale; the test square on "
            "every sheet must measure 25.00 mm.",
            "Tape the sheets together at the blue alignment crosses.",
        ),
        ("Printer", "Steel rule"),
    )


def _cut_step(design: Design) -> Step:
    pieces = ", ".join(f"{piece.name} x{piece.quantity}" for piece in design.pieces)
    return Step(
        "Cut",
        (_ATKINSON,),
        (
            "Trace each Piece on the grain side with a scratch awl and cut along a steel "
            f"rule: {pieces}.",
        ),
        ("Scratch awl", "Utility or round knife", "Steel rule", "Cutting mat"),
    )


def _edge_finish(chrome: bool) -> str:
    return "sand and paint" if chrome else "bevel, sand and burnish"


def _opening_edges(design: Design, pocket: Pocket) -> list[str]:
    """The opening edge plus the named, unstitched edges running on from it either way.

    A shaped mouth (a step or shoulder beside the opening) is as hard to reach once stitched.
    """
    piece = design.piece(pocket.opening.piece)
    stitched = {ref.edge for seam in design.seams for ref in seam.edges if ref.piece == piece.name}
    names = [segment.edge for segment in piece.outline.segments]
    n, at = len(names), names.index(pocket.opening.edge)
    run = [at]
    for direction in (-1, 1):
        i = (at + direction) % n
        while i not in run and (name := names[i]) is not None and name not in stitched:
            run.append(i)
            i = (i + direction) % n
    return [f"{piece.name}:{names[i]}" for i in sorted(run)]


def _pocket_openings_step(design: Design) -> Step | None:
    if not design.pockets:
        return None
    actions: list[str] = []
    tools: list[str] = []
    for pocket in design.pockets:
        chrome = _chrome(design, design.piece(pocket.opening.piece))
        edges = _opening_edges(design, pocket)
        actions.append(
            f"{', '.join(edges)} (opening of pocket '{pocket.name}'): {_edge_finish(chrome)} "
            f"{'them' if len(edges) > 1 else 'it'} now; once its Seams are stitched "
            f"{'they are' if len(edges) > 1 else 'it is'} hard to reach."
        )
        tools += _PAINT_TOOLS if chrome else _BURNISH_TOOLS
    return Step("Finish the pocket openings", (), tuple(actions), tuple(tools))


def _punch_run(run: StitchRun) -> str:
    if len(run.layouts) == 1:
        return f"Seam '{run.name}': {run.holes} holes."
    counts = ", ".join(f"{m.seam.name} {len(m.lines[0].holes)}" for m in run.layouts)
    if any(gap == 0 for gap in run.junctions):
        counts += "; shared corner holes punched once"
    return f"Seams {run.name}: {run.holes} holes in one run ({counts})."


def _seam_steps(design: Design, layouts: list[SeamLayout], used: list[Rule]) -> list[Step]:
    if not layouts:
        return []
    closes = {
        name: [pocket.name for pocket in design.pockets if name in pocket.seams]
        for name in (layout.seam.name for layout in layouts)
    }

    def pocket_note(layout: SeamLayout) -> str:
        names = closes[layout.seam.name]
        if not names:
            return ""
        return f"; it closes pocket {', '.join(repr(n) for n in names)}, so keep glue out of it"

    used += [THREAD_PER_SEAM_LENGTH, THREAD_TAIL_PER_RUN]
    runs = stitch_runs(layouts)
    thread, needles = _thread_and_needles(layouts, used)
    pitch = layouts[0].pitch
    spi = 25.4 / pitch
    iron = f"Stitching irons, {pitch:g} mm pitch ({spi:.1f} SPI): a 2-prong and a 4- or 6-prong"
    glue = Step(
        "Glue the Seams",
        (_TANDY_CEMENT,),
        (
            "Rough up any grain to be glued. Spread a thin coat of contact cement on both "
            "surfaces, only between the edge and the Stitch Line; wait until tacky, then "
            "press together.",
            *(
                f"Seam '{layout.seam.name}' ({_edges(layout)}): glue {layout.offset:.2f} mm "
                f"in from the edge{pocket_note(layout)}."
                for layout in layouts
            ),
        ),
        ("Contact cement", "Glue spreader", "Roller or hammer", "Binder clips"),
    )
    mark = Step(
        "Mark the Stitch Lines",
        (_WEAVER_GROOVER,),
        tuple(
            f"Seam '{layout.seam.name}': groove {layout.offset:.2f} mm in from the edge."
            for layout in layouts
        ),
        ("Stitch groover", "Wing dividers"),
    )
    punch = Step(
        "Punch the stitch holes",
        (_WEAVER_SEWING,),
        (
            "Punch through the glued layers with the iron held upright, starting at the "
            "corners and working outward; use the 2-prong on curves.",
            *(_punch_run(run) for run in runs),
        ),
        (iron, "Mallet", "Poundo board"),
    )
    stitch = Step(
        "Saddle stitch",
        (_WEAVER_SEWING,),
        (
            "Thread a needle on each end, cross both through every hole, backstitch 3-4 "
            "holes to finish, then hammer the stitches flat.",
            *(
                f"Seam '{run.name}': {run.thread:.0f} mm of thread."
                if len(run.layouts) == 1
                else f"Seams {run.name}: {run.thread:.0f} mm of thread for one run."
                for run in runs
            ),
        ),
        (needles, thread, "Stitching pony or clamp", "Scissors"),
    )
    return [glue, mark, punch, stitch]


def _edges_step(design: Design) -> Step:
    done = [edge for pocket in design.pockets for edge in _opening_edges(design, pocket)]
    actions: list[str] = []
    tools: list[str] = []
    sources: list[str] = []
    for chrome in (False, True):
        names = [piece.name for piece in design.pieces if _chrome(design, piece) == chrome]
        if names:
            actions.append(
                f"{', '.join(names)}: trim the edges flush, then {_edge_finish(chrome)} them."
            )
            tools += _PAINT_TOOLS if chrome else _BURNISH_TOOLS
            sources.append(_IDENTITY_CHROME if chrome else _WEAVER_BURNISHING)
    if done:
        actions.append(f"Already finished: {', '.join(done)}.")
    return Step("Finish the edges", tuple(sources), tuple(actions), tuple(tools))


def construction_steps(design: Design, used: list[Rule]) -> list[Step]:
    """The ordered steps for this Design; rules they apply are appended to `used`."""
    openings = _pocket_openings_step(design)
    return [
        _print_step(),
        _cut_step(design),
        *([openings] if openings else []),
        *_seam_steps(design, seam_layouts(design), used),
        _edges_step(design),
    ]
