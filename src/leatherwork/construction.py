"""Construction: the ordered steps and tool kit for making an Item, derived from its Design.

Steps follow the research's canonical order (docs/research/01 §3): cut, finish the edges a
Pocket hides, glue, mark, punch, stitch, finish the edges. A step appears only when the Design
needs it, and its tools are the tool kit.
"""

from dataclasses import dataclass

from leatherwork.design import Design, Piece, Pocket, Tannage
from leatherwork.rules import (
    BACKING_STRIP_WIDTH,
    BASEBALL_THREAD,
    HOLE_PER_THREAD,
    SKIVE_WIDTH,
    STITCH_OFFSET_MIN,
    SWEATBAND_WEIGHT,
    SWEATBAND_WIDTH,
    THREAD_FOR_MEDIUM_STACK,
    THREAD_FOR_THICK_STACK,
    THREAD_FOR_THIN_STACK,
    THREAD_PER_SEAM_LENGTH,
    THREAD_TAIL_PER_RUN,
    Rule,
)
from leatherwork.stitching import SeamLayout, StitchLine, StitchRun, seam_layouts, stitch_runs

_ATKINSON = "https://www.ianatkinson.net/leather/learn/leatherguide.htm"
_WEAVER_BURNISHING = "https://www.weaverleathersupply.com/pages/burnishing-leather"
_TANDY_CEMENT = "https://tandyleather.com/blogs/tandy-blog/leathercraft-essentials-contact-cement-vs-rubber-cement"
_IDENTITY_CHROME = (
    "https://cdn.shopify.com/s/files/1/0577/8253/4343/files/"
    "Identity_Guides_Edge_Finishing_Chrome_Leaher.pdf"
)


@dataclass(frozen=True)
class Step:
    title: str
    sources: tuple[str, ...]
    """URLs backing the step and its place in the order; none marks it provisional."""
    actions: tuple[str, ...]
    tools: tuple[str, ...]
    rules: tuple[Rule, ...] = ()
    """Rules the step applies, for the Build Sheet to cite or flag."""


def _cited(*rules: Rule) -> tuple[str, ...]:
    """The sources behind rules a step's method comes from."""
    return tuple(dict.fromkeys(rule.source for rule in rules if rule.source))


@dataclass(frozen=True)
class _EdgeFinish:
    how: str
    tools: tuple[str, ...]
    source: str


_BURNISH = _EdgeFinish(
    "bevel, sand and burnish",
    ("Edge beveler", "Sandpaper", "Slicker", "Tokonole or gum tragacanth"),
    _WEAVER_BURNISHING,
)
_PAINT = _EdgeFinish("sand and paint", ("Sandpaper", "Edge paint"), _IDENTITY_CHROME)

_EDGE_FINISH: dict[Tannage | None, _EdgeFinish] = {
    "vegetable": _BURNISH,
    "combination": _BURNISH,
    None: _BURNISH,
    "chrome": _PAINT,
}
"""How a Piece's edges are finished, by its leather's tannage (None: unspecified)."""


def _edge_finish(design: Design, piece: Piece) -> _EdgeFinish:
    material = design.material_for(piece)
    return _EDGE_FINISH[material.tannage if material else None]


def _edges(layout: SeamLayout) -> str:
    return ", ".join(f"{line.piece}:{line.edge}" for line in layout.lines)


@dataclass(frozen=True)
class _Thread:
    description: str
    """The thread as the tool kit lists it."""
    needles: str
    diameters: tuple[float, ...]
    """The band's thread diameters in mm, thinnest first; empty when the material is unknown."""
    rules: tuple[Rule, ...]


def _thread(layouts: list[SeamLayout]) -> _Thread:
    stacks = [layout.stack_mm for layout in layouts if layout.stack_mm is not None]
    if len(stacks) < len(layouts):
        return _Thread("Thread (set the material to size it)", "Harness needles x2", (), ())
    stack = max(stacks)
    if stack <= THREAD_FOR_THIN_STACK.value:
        return _Thread(
            "Thread, 0.4-0.6 mm",
            "Harness needles x2, size 2-4",
            (0.4, 0.6),
            (THREAD_FOR_THIN_STACK,),
        )
    if stack <= THREAD_FOR_MEDIUM_STACK.value:
        return _Thread(
            "Thread, 0.6-0.8 mm",
            "Harness needles x2, size 0-2",
            (0.6, 0.8),
            (THREAD_FOR_MEDIUM_STACK,),
        )
    return _Thread(
        "Thread, 1.0 mm or heavier",
        "Harness needles x2, to suit the thread",
        (1.0,),
        (THREAD_FOR_THICK_STACK,),
    )


def _print_step() -> Step:
    return Step(
        "Print the Pattern",
        (),
        (
            "Print pattern-a4.pdf or pattern-letter.pdf at 100% scale; the test squares on "
            "every sheet must measure 25.00 mm and 1 in.",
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


def _opening_edges(design: Design, pocket: Pocket) -> list[str]:
    """The opening edge plus the named, unstitched edges running on from it either way.

    A shaped mouth (a step or shoulder beside the opening) is as hard to reach once stitched.
    """
    piece = design.piece(pocket.opening.piece)
    stitched = {ref.edge for seam in design.seams for ref in seam.edges if ref.piece == piece.name}
    names = [segment.edge for segment in piece.loop_of(pocket.opening.edge).segments]
    n, at = len(names), names.index(pocket.opening.edge)
    run = [at]
    for direction in (-1, 1):
        i = (at + direction) % n
        while i not in run and (name := names[i]) is not None and name not in stitched:
            run.append(i)
            i = (i + direction) % n
    return list(dict.fromkeys(f"{piece.name}:{names[i]}" for i in sorted(run)))


def _pocket_openings_step(design: Design) -> Step | None:
    if not design.pockets:
        return None
    actions: list[str] = []
    tools: list[str] = []
    for pocket in design.pockets:
        finish = _edge_finish(design, design.piece(pocket.opening.piece))
        edges = _opening_edges(design, pocket)
        actions.append(
            f"{', '.join(edges)} (opening of Pocket '{pocket.name}'): {finish.how} "
            f"{'them' if len(edges) > 1 else 'it'} now; once its Seams are stitched "
            f"{'they are' if len(edges) > 1 else 'it is'} hard to reach."
        )
        tools += finish.tools
    return Step("Finish the Pocket openings", (), tuple(actions), tuple(tools))


def _punch_run(run: StitchRun) -> str:
    if len(run.layouts) == 1:
        return f"Seam '{run.name}': {run.holes} holes."
    counts = ", ".join(f"{m.seam.name} {len(m.lines[0].holes)}" for m in run.layouts)
    if any(gap == 0 for gap in run.junctions):
        counts += "; shared corner holes punched once"
    return f"Seams {run.name}: {run.holes} holes in one run ({counts})."


def _seam_steps(design: Design, layouts: list[SeamLayout]) -> list[Step]:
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
        pockets = f"Pocket{'s' if len(names) > 1 else ''} {', '.join(repr(n) for n in names)}"
        return f"; it closes {pockets}, so keep glue out of it"

    runs = stitch_runs(layouts)
    thread = _thread(layouts)
    butts = ", ".join(layout.seam.name for layout in layouts if layout.seam.kind == "butt")
    pitch = layouts[0].pitch
    spi = 25.4 / pitch
    sizes = {d: f"{d * HOLE_PER_THREAD.value:.1f}" for d in thread.diameters}
    holes = f"Holes are {HOLE_PER_THREAD.value:g}x the thread's diameter"
    if sizes:
        values = list(sizes.values())
        span = values[0] if len(values) == 1 else f"{values[0]}-{values[-1]}"
        hole = f", cutting {span} mm holes"
        each = ", ".join(f"{size} mm for {d:g} mm thread" for d, size in sizes.items())
        holes += f": {each}; with a round punch or another iron, use the size for your thread."
    else:
        hole = ""
        holes += "."
    iron = (
        f"Stitching irons, {pitch:g} mm Pitch ({spi:.1f} SPI){hole}: a 2-prong and a 4- or 6-prong"
    )
    glue = Step(
        "Glue the Seams",
        (_TANDY_CEMENT, *_cited(*((BACKING_STRIP_WIDTH,) if butts else ()))),
        (
            "Rough up any grain to be glued. Spread a thin coat of contact cement on both "
            "surfaces, only between the edge and the Stitch Line; wait until tacky, then "
            "press together.",
            *(
                f"Seam '{layout.seam.name}' ({_edges(layout)}): butt the edges together and "
                f"glue a {BACKING_STRIP_WIDTH.value:g} mm backing strip behind the join."
                if layout.seam.kind == "butt"
                else f"Seam '{layout.seam.name}' ({_edges(layout)}): glue "
                f"{layout.offset:.2f} mm in from the edge{pocket_note(layout)}."
                for layout in layouts
            ),
        ),
        ("Contact cement", "Glue spreader", "Roller or hammer", "Binder clips"),
        (BACKING_STRIP_WIDTH,) if butts else (),
    )
    mark = Step(
        "Mark the Stitch Lines",
        _cited(STITCH_OFFSET_MIN),
        tuple(
            f"Seam '{layout.seam.name}': groove {layout.offset:.2f} mm in from the edge."
            for layout in layouts
        ),
        ("Stitch groover", "Wing dividers"),
    )
    punch = Step(
        "Punch the stitch holes",
        _cited(THREAD_PER_SEAM_LENGTH),
        (
            "Punch through the glued layers with the iron held upright, starting at the "
            "corners and working outward; use the 2-prong on curves.",
            holes,
            *(
                [
                    f"Butt Seams ({butts}): punch each side on its own at the holes marked on "
                    "the Pattern; the sides are spaced differently."
                ]
                if butts
                else []
            ),
            *(_punch_run(run) for run in runs),
        ),
        (iron, "Mallet", "Poundo board"),
        (HOLE_PER_THREAD,),
    )
    stitch = Step(
        "Saddle stitch",
        _cited(THREAD_PER_SEAM_LENGTH, *((BACKING_STRIP_WIDTH,) if butts else ())),
        (
            "Thread a needle on each end, cross both through every hole, backstitch 3-4 "
            "holes to finish, then hammer the stitches flat.",
            *(
                [
                    f"Butt Seams ({butts}): baseball stitch across the join, from a hole on "
                    "one side to its partner on the other, both threads through each hole."
                ]
                if butts
                else []
            ),
            *(
                f"Seam '{run.name}': {run.thread:.0f} mm of thread."
                if len(run.layouts) == 1
                else f"Seams {run.name}: {run.thread:.0f} mm of thread for one run."
                for run in runs
            ),
        ),
        (thread.needles, thread.description, "Stitching pony or clamp", "Scissors"),
        (THREAD_PER_SEAM_LENGTH, THREAD_TAIL_PER_RUN, *thread.rules),
    )
    wraps = _wraps(design, layouts)
    if wraps:
        kit = (iron, "Mallet", "Poundo board")
        sewing = (thread.needles, thread.description, "Scissors")
        sewn = (BASEBALL_THREAD, THREAD_TAIL_PER_RUN, *thread.rules)
        return _wrapped_steps(wraps, runs, mark, holes, kit, sewing, sewn)
    return [glue, mark, punch, stitch]


def _edges_step(design: Design) -> Step:
    done = [edge for pocket in design.pockets for edge in _opening_edges(design, pocket)]
    finishes: dict[_EdgeFinish, list[str]] = {}
    for piece in design.pieces:
        finishes.setdefault(_edge_finish(design, piece), []).append(piece.name)
    # Burnished Pieces first, then painted, whatever order the Design lists them in.
    ordered = [(f, finishes[f]) for f in dict.fromkeys(_EDGE_FINISH.values()) if f in finishes]
    actions = [
        f"{', '.join(names)}: trim the edges flush, then {finish.how} them."
        for finish, names in ordered
    ]
    if done:
        actions.append(f"Already finished: {', '.join(done)}.")
    return Step(
        "Finish the edges",
        tuple(finish.source for finish, _ in ordered),
        tuple(actions),
        tuple(tool for finish, _ in ordered for tool in finish.tools),
    )


@dataclass(frozen=True)
class _Wrap:
    """A Wrapped Piece and the butt Seams that build the Item round it."""

    piece: str
    ends: SeamLayout
    """Joins its own two ends, closing it into a ring."""
    base: SeamLayout | None
    """Joins it to a Cutout it stands in (a brim's head opening)."""
    carried: tuple[SeamLayout, ...]
    """Join flat Pieces to its other edges (a crown top)."""


def _wraps(design: Design, layouts: list[SeamLayout]) -> list[_Wrap]:
    wraps: list[_Wrap] = []
    for piece in design.pieces:
        ends_seam = design.wrap_seam(piece.name)
        if ends_seam is None:
            continue
        ends = next(layout for layout in layouts if layout.seam is ends_seam)
        joined = [
            layout
            for layout in layouts
            if layout is not ends and any(line.piece == piece.name for line in layout.lines)
        ]
        on_cutout = [
            layout for layout in joined if _on_cutout(design, _far_side(layout, piece.name))
        ]
        wraps.append(
            _Wrap(
                piece.name,
                ends,
                on_cutout[0] if on_cutout else None,
                tuple(layout for layout in joined if layout not in on_cutout),
            )
        )
    return wraps


def _far_side(layout: SeamLayout, piece: str) -> StitchLine:
    return next(line for line in layout.lines if line.piece != piece)


def _own_side(layout: SeamLayout, piece: str) -> StitchLine:
    return next(line for line in layout.lines if line.piece == piece)


def _on_cutout(design: Design, line: StitchLine) -> bool:
    other = design.piece(line.piece)
    return other.loop_of(line.edge) is not other.outline


_HAT_ORDER = "https://americanhatmakers.com/blogs/how-to/make-a-leather-hat"
_BEAVERSLAYER = BACKING_STRIP_WIDTH.source or ""
_TOP_HAT = "https://sites.google.com/site/leatherlearn/Home/tophat"
_HATS_AND_VISORS = "https://leatherworker.net/forum/topic/7713-hats-and-visors"
_SWEATBAND = "https://hatalk.com/project/preparing-a-leather-sweatband"


def _baseball(run: StitchRun) -> str:
    [layout] = run.layouts
    a, b = layout.lines
    return (
        "Baseball stitch across the join: a needle on each end of the thread, each passing from "
        f"a hole on one side to its partner on the other, through all {run.holes} holes "
        f"({len(a.holes)} on {a.piece}:{a.edge}, {len(b.holes)} on {b.piece}:{b.edge}); "
        f"{run.thread:.0f} mm of thread."
    )


def _wrapped_steps(
    wraps: list[_Wrap],
    runs: list[StitchRun],
    mark: Step,
    holes: str,
    kit: tuple[str, ...],
    sewing: tuple[str, ...],
    sewn: tuple[Rule, ...],
) -> list[Step]:
    """A hat's order (docs/research/05 R16): punch flat, close the band, sew the top in inside
    out, turn, join the brim."""
    run_of = {run.layouts[0].seam.name: run for run in runs}
    strip = BACKING_STRIP_WIDTH.value
    glue_tools = ("Contact cement", "Glue spreader", "Roller or hammer")

    def backed_join(layout: SeamLayout) -> tuple[str, ...]:
        edges = _edges(layout)
        return (
            f"Seam '{layout.seam.name}' ({edges}): spread contact cement on the edges and on a "
            f"{strip:g} mm backing strip; butt the edges together and glue the backing strip "
            "behind the join, flesh side to flesh side, centred on it.",
            _baseball(run_of[layout.seam.name]),
        )

    steps: list[Step] = []
    for wrap in wraps:
        if wrap.base:
            brim = _far_side(wrap.base, wrap.piece)
            steps.append(
                Step(
                    f"Skive {brim.piece}:{brim.edge}",
                    _cited(SKIVE_WIDTH),
                    (
                        f"On the flesh side, skive {brim.piece}:{brim.edge} down to half its "
                        f"thickness for {SKIVE_WIDTH.value:g} mm in from the edge, so the join "
                        f"to {wrap.piece} and its backing strip sit flush.",
                    ),
                    ("Skiving knife or safety skiver",),
                    (SKIVE_WIDTH,),
                )
            )
    steps += [
        mark,
        Step(
            "Punch the stitch holes",
            (_BEAVERSLAYER, *_cited(HOLE_PER_THREAD)),
            (
                "With every Piece still flat, punch each side of every Seam on its own at the "
                "holes marked on the Pattern, the iron held upright; use the 2-prong on curves. "
                "The two sides of a butt Seam are spaced differently, so never punch them "
                "together.",
                holes,
                *(_punch_run(run) for run in runs),
            ),
            kit,
            (HOLE_PER_THREAD,),
        ),
    ]
    for wrap in wraps:
        steps.append(
            Step(
                f"Close {wrap.piece} into a ring",
                (_HAT_ORDER, _BEAVERSLAYER, _TANDY_CEMENT),
                backed_join(wrap.ends),
                (*glue_tools, *sewing),
                (BACKING_STRIP_WIDTH, *sewn),
            )
        )
        for layout in wrap.carried:
            top = _far_side(layout, wrap.piece)
            rim = _own_side(layout, wrap.piece)
            steps.append(
                Step(
                    f"Sew {top.piece} into {wrap.piece} inside out",
                    (_HAT_ORDER, _TOP_HAT),
                    (
                        f"Dampen {rim.piece}:{rim.edge} so it bends without creasing; keep "
                        f"{top.piece} dry and stiff.",
                        f"With {wrap.piece} inside out (grain side in), set {top.piece} into it "
                        f"grain to grain and sew Seam '{layout.seam.name}' edge to edge.",
                        _baseball(run_of[layout.seam.name]),
                    ),
                    sewing,
                    sewn,
                )
            )
        if wrap.carried:
            opening = _own_side(wrap.base, wrap.piece) if wrap.base else None
            through = f" through {opening.piece}:{opening.edge}" if opening else ""
            steps.append(
                Step(
                    f"Turn {wrap.piece} right side out",
                    (_HAT_ORDER, _TOP_HAT),
                    (
                        f"While the leather is still damp, turn {wrap.piece} right side out"
                        f"{through}, working it round evenly so no creases set; the stitching "
                        "is now inside.",
                    ),
                    (),
                )
            )
        if wrap.base:
            brim = _far_side(wrap.base, wrap.piece)
            steps.append(
                Step(
                    f"Join {wrap.piece} to {brim.piece}",
                    (_HAT_ORDER, _BEAVERSLAYER, _HATS_AND_VISORS, _TANDY_CEMENT),
                    backed_join(wrap.base),
                    (*glue_tools, *sewing),
                    (BACKING_STRIP_WIDTH, *sewn),
                )
            )
    return steps


def _finishing_steps(design: Design, wraps: list[_Wrap]) -> list[Step]:
    """After the edges: shape a hat's brim, then fit its sweatband last (R16)."""
    steps: list[Step] = []
    for wrap in wraps:
        if wrap.base is None:
            continue
        brim = _far_side(wrap.base, wrap.piece).piece
        steps += [
            Step(
                f"Wet-form {brim}",
                (_BEAVERSLAYER, _HATS_AND_VISORS),
                (
                    f"Soak {brim} in hot water, curl it to shape, tie it loosely so the cord "
                    "leaves no marks, and let it dry naturally; never in a microwave.",
                ),
                ("Basin of hot water", "Soft cord"),
            ),
            Step(
                "Fit the sweatband",
                (_SWEATBAND,),
                (
                    "Cut the sweatband from the strip under Materials.",
                    f"Last, sew it inside {wrap.piece} at the join to {brim}, trimming it to fit "
                    "the wearer's head as it goes in.",
                ),
                (),
                (SWEATBAND_WIDTH, SWEATBAND_WEIGHT),
            ),
        ]
    return steps


def supplies(design: Design) -> tuple[list[str], tuple[Rule, ...]]:
    """What the Item needs besides its Pieces, as Materials lists it, and the rules sizing it."""
    lines: list[str] = []
    rules: tuple[Rule, ...] = ()
    for wrap in _wraps(design, seam_layouts(design)):
        backed = [wrap.ends, *([wrap.base] if wrap.base else [])]
        strips = ", ".join(
            f"{layout.seam.name} {max(line.length for line in layout.lines):.1f} mm"
            for layout in backed
        )
        lines.append(f"- Backing strip, suede, {BACKING_STRIP_WIDTH.value:g} mm wide: {strips}")
        rules += (BACKING_STRIP_WIDTH,)
        if wrap.base:
            round_head = _own_side(wrap.base, wrap.piece).length
            lines.append(
                f"- Sweatband, vegetable {SWEATBAND_WEIGHT.value:g} oz, "
                f"{SWEATBAND_WIDTH.value:g} mm wide, {round_head:.0f} mm long (round the head "
                "opening) plus overlap"
            )
            rules += (SWEATBAND_WEIGHT, SWEATBAND_WIDTH)
    return lines, rules


def construction_steps(design: Design) -> list[Step]:
    """The ordered steps for this Design."""
    openings = _pocket_openings_step(design)
    layouts = seam_layouts(design)
    return [
        _print_step(),
        _cut_step(design),
        *([openings] if openings else []),
        *_seam_steps(design, layouts),
        _edges_step(design),
        *_finishing_steps(design, _wraps(design, layouts)),
    ]
