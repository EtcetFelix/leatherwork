"""Construction: the ordered steps and tool kit for making an Item, derived from its Design.

Steps follow the research's canonical order (docs/research/01 §3): cut, finish the edges
assembly hides, glue, mark, punch, stitch, finish the edges. A step appears only when the Design
needs it, and its tools are the tool kit.
"""

import itertools
import math
from dataclasses import dataclass, field

from leatherwork.design import Arc, Design, Outline, Piece, Pocket, Tannage
from leatherwork.geometry import (
    ArcTo,
    Path,
    arc_center,
    corner_fillet,
    covers,
    direction_along,
    distance_to_path,
    edge_path,
    interior_side,
    inward_normal,
    path_length,
    point_along,
)
from leatherwork.pockets import RULES as POCKET_RULES
from leatherwork.pockets import pocket_closures, pocket_reaches
from leatherwork.renderers.pdf import PAPERS, layout_sheets
from leatherwork.renderers.svg import piece_drawings
from leatherwork.rules import (
    BACKING_STRIP_LENGTH,
    BACKING_STRIP_THICKNESS,
    BACKING_STRIP_WIDTH,
    BAND_DAMP_REST,
    BASEBALL_THREAD,
    BRIM_CURL,
    BRIM_DRYING_DAYS,
    HOLE_PER_THREAD,
    OZ_TO_MM,
    SEAM_STRAIN_MAX,
    SKIVE_FOLD_DEPTH,
    SKIVE_FOLD_WIDTH,
    SKIVE_WIDTH,
    STITCH_OFFSET_MIN,
    SWEATBAND_TRIM,
    SWEATBAND_WEIGHT,
    SWEATBAND_WIDTH,
    THREAD_FOR_MEDIUM_STACK,
    THREAD_FOR_THICK_STACK,
    THREAD_FOR_THIN_STACK,
    THREAD_PER_SEAM_LENGTH,
    THREAD_TAIL_PER_RUN,
    Rule,
)
from leatherwork.stitching import (
    SeamLayout,
    StitchLine,
    StitchRun,
    SweatbandRow,
    ThreadLength,
    allowance_depth,
    holes_by_piece,
    holes_shared_between_runs,
    seam_layouts,
    stitch_runs,
    sweatband_rows,
)
from leatherwork.tolerances import LENGTH_MM
from leatherwork.wrapping import BACK, FRONT, turning

_ATKINSON = "https://www.ianatkinson.net/leather/learn/leatherguide.htm"
_WEAVER_BURNISHING = "https://www.weaverleathersupply.com/pages/burnishing-leather"
_TANDY_CEMENT = "https://tandyleather.com/blogs/tandy-blog/leathercraft-essentials-contact-cement-vs-rubber-cement"
_LEATHER_LEARN_TOP_HAT = "https://sites.google.com/site/leatherlearn/Home/tophat"
_IDENTITY_CHROME = (
    "https://cdn.shopify.com/s/files/1/0577/8253/4343/files/"
    "Identity_Guides_Edge_Finishing_Chrome_Leaher.pdf"
)


@dataclass(frozen=True)
class Print:
    """The Pattern is printed on paper."""


@dataclass(frozen=True)
class Cut:
    """The printed Pattern is laid on the leather and traced, and every Piece is cut out."""


@dataclass(frozen=True)
class Work:
    """Pieces are worked where they lie (marked, skived, finished, oiled): the whole of each of
    `pieces`, and each of `edges`, written `piece:edge` as the Build Sheet writes them."""

    pieces: tuple[str, ...] = ()
    edges: tuple[str, ...] = ()


@dataclass(frozen=True)
class Stack:
    """Every Piece is laid in its Layer Order."""


@dataclass(frozen=True)
class Fold:
    """The Allowances along `edges` (written `piece:edge`) are skived, and every fold-over one
    is turned at its Stitch Line, under its own Piece."""

    edges: tuple[str, ...]


@dataclass(frozen=True)
class Punch:
    """Every stitch hole is punched where the Pieces lie. `holes`: how many, as the step states
    them and the maker counts them: for each Piece punched on its own, by name, or for each
    stitching run punched through the glued layers, unnamed."""

    holes: tuple[tuple[str | None, int], ...]


@dataclass(frozen=True)
class Sew:
    """Every stitching run is sewn through the stack."""


@dataclass(frozen=True)
class Close:
    """A Wrapped Piece is bent round until its ends meet on `seam`, which is backed with a
    strip `backing` mm wide and sewn."""

    piece: str
    seam: str
    backing: float


@dataclass(frozen=True)
class SewIn:
    """Flat `piece` is sewn by `seam` into Wrapped Piece `into`, turned inside out for it."""

    piece: str
    into: str
    seam: str


@dataclass(frozen=True)
class FoldOn:
    """Wrapped Piece `into`, standing grain side out, has the Allowance of its edge on
    fold-over `seam` folded in at its Stitch Line; flat `piece` is laid on it and the two are
    sewn through."""

    piece: str
    into: str
    seam: str


@dataclass(frozen=True)
class Turn:
    """A Wrapped Piece sewn inside out is turned right side out."""

    piece: str


@dataclass(frozen=True)
class Stand:
    """A Wrapped Piece is stood in the Cutout of Piece `on`; `seam` joins them, backed with a
    strip `backing` mm wide and sewn."""

    piece: str
    on: str
    seam: str
    backing: float


@dataclass(frozen=True)
class Form:
    """A Piece is wet-formed, its rim lifted `lift` mm (0: formed flat)."""

    piece: str
    lift: float


@dataclass(frozen=True)
class Fill:
    """Each of `pockets` is loaded with its contents, in turn."""

    pockets: tuple[str, ...]


@dataclass(frozen=True)
class Line:
    """A sweatband is sewn inside a Wrapped Piece."""

    band: "Sweatband"


Act = (
    Print | Cut | Work | Stack | Fold | Punch | Sew | Close | SewIn | FoldOn | Turn | Stand | Form
) | (Line | Fill)
"""What a step does to the leather. The scene shows each (`leatherwork.scene`), so the animation
is the build the Build Sheet describes, step for step, in its order."""


@dataclass(frozen=True)
class Step:
    title: str
    sources: tuple[str, ...]
    """URLs backing the step and its place in the order; none marks it provisional."""
    actions: tuple[str, ...]
    tools: tuple[str, ...]
    rules: tuple[Rule, ...] = ()
    """Rules the step applies, for the Build Sheet to cite or flag."""
    shows: Act = field(kw_only=True)
    """What the step does to the leather, for the animation to show."""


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
    material: str = "thread to suit the leather once its weight is set"
    """What thread it is, as Materials names it (docs/research/01 §2.4)."""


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
            "waxed linen (Fil au Chinois Lin Cable), 0.4-0.6 mm",
        )
    if stack <= THREAD_FOR_MEDIUM_STACK.value:
        return _Thread(
            "Thread, 0.6-0.8 mm",
            "Harness needles x2, size 0-2",
            (0.6, 0.8),
            (THREAD_FOR_MEDIUM_STACK,),
            "pre-waxed braided polyester (Ritza 25 'Tiger'), 0.6-0.8 mm",
        )
    return _Thread(
        "Thread, 1.0 mm or heavier",
        "Harness needles x2, to suit the thread",
        (1.0,),
        (THREAD_FOR_THICK_STACK,),
        "pre-waxed braided polyester (Ritza 25 'Tiger'), 1.0 mm or heavier",
    )


def _print_step(design: Design) -> Step:
    drawings = piece_drawings(design, {})
    tiled = [
        f"pattern-{paper.name.lower()}.pdf"
        for paper in PAPERS
        if any(view.tile for sheet in layout_sheets(drawings, paper) for view in sheet)
    ]
    on = "" if len(tiled) == len(PAPERS) else f"On {' and '.join(tiled)}, t"
    tape = f"{on or 'T'}ape the sheets of each tiled Piece together at the blue alignment crosses."
    return Step(
        "Print the Pattern",
        (),
        (
            "Print pattern-a4.pdf or pattern-letter.pdf at 100% scale; the test squares on "
            "every sheet must measure 25.00 mm and 1 in.",
            *([tape] if tiled else []),
        ),
        ("Printer", "Steel rule"),
        shows=Print(),
    )


def _inside_curve(piece: Piece, start: tuple[float, float], arc: ArcTo) -> bool:
    """The arc curves into the Piece: just inside its middle, towards its centre, is not leather."""
    path = Path(start, [arc])
    mx, my = point_along(path, path_length(path) / 2)
    cx, cy = arc_center(start, arc)
    step = min(1.0, arc.radius / 2) / math.dist((mx, my), (cx, cy))
    return not covers(piece, (mx + (cx - mx) * step, my + (cy - my) * step))


def _corner_name(piece: Piece, loop: Outline, index: int) -> str | None:
    """A rounded corner named by the edges it joins, when both are named."""
    before = loop.segments[index].edge
    after = loop.segments[(index + 1) % len(loop.segments)].edge
    if before and after:
        return f"{piece.name}, the corner between {before} and {after}"
    return None


def _inside_curves(design: Design) -> list[str]:
    """Every arc or rounded corner curving into a Piece (a window, a notch, a Cutout), as the Cut
    step names it, with its radius."""
    found: list[str] = []
    for piece in design.pieces:
        radii: dict[str, list[float]] = {}
        for loop in piece.loops:
            for i, segment in enumerate(loop.segments):
                corner = loop.rounded_corner(i)
                if isinstance(segment, Arc):
                    arc = ArcTo(segment.to, segment.radius, segment.clockwise)
                    start = loop.segment_start(i)
                    name = f"{piece.name}:{segment.edge}" if segment.edge else None
                elif corner is not None:
                    start, arc = corner_fillet(*corner)
                    name = _corner_name(piece, loop, i)
                else:
                    continue
                if name and _inside_curve(piece, start, arc):
                    radii.setdefault(name, []).append(arc.radius)
        for name, found_radii in radii.items():
            low, high = min(found_radii), max(found_radii)
            if high - low < 0.05:
                found.append(f"{name} ({low:g} mm radius: a round punch {2 * low:g} mm across)")
            else:
                found.append(f"{name} ({low:.1f} to {high:.1f} mm radius)")
    return found


def _cut_step(design: Design) -> Step:
    pieces = ", ".join(f"{piece.name} x{piece.quantity}" for piece in design.pieces)
    other = {"right": "left", "left": "right"}
    order = design.layer_order
    flipped = (
        f"lay {order[0]}'s Pattern face up and every other Piece's face down"
        if order
        else "lay every Pattern Piece face down"
    )
    hands = (
        [
            f"The Pattern as drawn suits the {design.handed} hand. For the "
            f"{other[design.handed]} hand, {flipped} before tracing, so every Piece, and the "
            "Item, comes out mirrored; everything else is unchanged."
        ]
        if design.handed
        else []
    )
    faces = (
        [
            f"Lay the Pattern face down for {order[0]}, whose grain side faces the back, so "
            "the Piece still lies as the Pattern draws it; face up for the rest."
        ]
        if order
        else []
    )
    curves = _inside_curves(design)
    inside = (
        [
            f"Inside curves can't be cut along a rule: {', '.join(curves)}. Cut each with the "
            "round punch given where you have one, else freehand with the knife's point "
            f"in short strokes, turning the leather into the blade.{_UNSOURCED}"
        ]
        if curves
        else []
    )
    return Step(
        "Cut",
        (_ATKINSON,),
        (
            "Lay each Piece's Pattern with its grain arrow along the hide's backbone, head to "
            "tail: leather stretches least that way, so the Piece keeps its size along the "
            "arrow, as belts and straps are cut along the backbone; keep clear of the stretchy "
            f"belly and shoulder edges.{_UNSOURCED}",
            *faces,
            *hands,
            "Trace each Piece on the grain side with a scratch awl and cut along a steel "
            f"rule: {pieces}.",
            *inside,
        ),
        (
            "Scratch awl",
            "Utility or round knife",
            "Steel rule",
            "Cutting mat",
            *(("Round punches",) if curves else ()),
        ),
        shows=Cut(),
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


def _covered_edges(design: Design) -> dict[tuple[str, str], list[str]]:
    """The named, unstitched edges a neighbouring layer lies over once the stack is glued, by
    (Piece, that neighbour). Pieces lie as drawn, in the Layer Order; without one the stack is
    unknown and nothing is found. An edge flush with its neighbour's is not covered."""
    order = design.layer_order or []
    stitched = {(ref.piece, ref.edge) for seam in design.seams for ref in seam.edges}
    found: dict[tuple[str, str], list[str]] = {}
    for rank, name in enumerate(order):
        piece = design.piece(name)
        beside = [r for r in (rank - 1, rank + 1) if 0 <= r < len(order)]
        neighbours = [design.piece(order[r]) for r in beside]
        edges = dict.fromkeys(s.edge for loop in piece.loops for s in loop.segments if s.edge)
        for edge in edges:
            if (name, edge) in stitched:
                continue
            path = edge_path(piece.loop_of(edge), edge)
            length = path_length(path)
            steps = max(1, math.ceil(length))
            points = [point_along(path, length * k / steps) for k in range(steps + 1)]
            cover = next((n for n in neighbours if any(covers(n, p) for p in points)), None)
            if cover:
                found.setdefault((name, cover.name), []).append(f"{name}:{edge}")
    return found


@dataclass(frozen=True)
class _HiddenEdges:
    """Edges to finish before gluing: assembly leaves them hard to reach."""

    piece: str
    edges: tuple[str, ...]
    """As the Build Sheet names them, `piece:edge`."""
    why: str
    after: str
    """When they become hard to reach."""


def _hidden_edges(design: Design) -> list[_HiddenEdges]:
    """Each Pocket's opening, then whatever else a neighbouring layer covers."""
    hidden = [
        _HiddenEdges(
            pocket.opening.piece,
            tuple(_opening_edges(design, pocket)),
            f"opening of Pocket '{pocket.name}'",
            "its Seams are stitched",
        )
        for pocket in design.pockets
    ]
    listed = {edge for found in hidden for edge in found.edges}
    for (piece, cover), edges in _covered_edges(design).items():
        rest = tuple(edge for edge in edges if edge not in listed)
        if rest:
            hidden.append(
                _HiddenEdges(piece, rest, f"covered by {cover} once the layers are glued", "glued")
            )
    return hidden


def _hidden_edges_step(design: Design) -> Step | None:
    hidden = _hidden_edges(design)
    if not hidden:
        return None
    actions: list[str] = []
    tools: list[str] = []
    for found in hidden:
        finish = _edge_finish(design, design.piece(found.piece))
        many = len(found.edges) > 1
        actions.append(
            f"{', '.join(found.edges)} ({found.why}): {finish.how} "
            f"{'them' if many else 'it'} now; once {found.after} "
            f"{'they are' if many else 'it is'} hard to reach."
        )
        tools += finish.tools
    edges = tuple(edge for found in hidden for edge in found.edges)
    return Step(
        "Finish the hidden edges", (), tuple(actions), tuple(tools), shows=Work(edges=edges)
    )


def shared_holes_note(layouts: list[SeamLayout]) -> str | None:
    """Says which holes two stitching runs share, so the runs' counts add up to more than the
    holes punched; None when no run shares a hole with another."""
    shared = holes_shared_between_runs(layouts)
    if not shared:
        return None
    where = ", ".join(f"{n} holes on {piece}" for piece, n in shared.items())
    return (
        f"{where} are shared by two Seams, each at a corner where one Seam ends and the next "
        "begins: punch them once. Both Seams' counts include them."
    )


def _holes_per_piece(design: Design) -> list[tuple[str, int]]:
    holes = holes_by_piece(design)
    return [(piece.name, len(holes[piece.name])) for piece in design.pieces if piece.name in holes]


def _punch_totals(design: Design, layouts: list[SeamLayout]) -> list[str]:
    """Every hole to punch, by Piece: the count the scene and animation show."""
    each = _holes_per_piece(design)
    note = shared_holes_note(layouts)
    return [
        f"{sum(n for _, n in each)} holes in all: {', '.join(f'{name} {n}' for name, n in each)}.",
        *([note] if note else []),
    ]


def _punch_run(run: StitchRun) -> str:
    if len(run.layouts) == 1:
        return f"Seam '{run.name}': {run.holes} holes."
    counts = ", ".join(f"{m.seam.name} {len(m.lines[0].holes)}" for m in run.layouts)
    if any(gap == 0 for gap in run.junctions):
        counts += "; shared corner holes punched once"
    return f"Seams {run.name}: {run.holes} holes in one run ({counts})."


def _side(layout: SeamLayout, index: int) -> str:
    line = layout.lines[index]
    return f"{line.piece}:{line.edge}"


def _allowance_actions(layout: SeamLayout) -> tuple[str, ...]:
    """Skiving and turning one lap, fold-over or sandwich Seam's Allowance (ADR 0007)."""
    name, first, depth = layout.seam.name, _side(layout, 0), allowance_depth(layout)
    if layout.seam.kind == "lap":
        return (
            f"Seam '{name}': skive the end of {first} to half its thickness for {depth:.2f} mm, "
            "the overlap.",
        )
    skive = (
        f"Seam '{name}': skive {first}'s Allowance to half its thickness for "
        f"{depth * SKIVE_FOLD_WIDTH.value:.2f} mm, twice the fold."
    )
    if layout.seam.kind == "fold-over":
        return (
            skive,
            f"Seam '{name}': dampen {first}'s Allowance and fold it along the dashed line onto "
            f"{_side(layout, 1)}.",
        )
    layers = ", ".join(_side(layout, i) for i in range(1, len(layout.lines)))
    notch = (
        f"Seam '{name}': notch {first}'s flange, strained {layout.strain_pct:.2f}%, every few "
        f"holes so it lies flat{_UNSOURCED}"
    )
    return (
        skive,
        f"Seam '{name}': fold {first}'s flange out along the dashed line, between {layers}.",
        *([notch] if layout.strain_pct > 0 else []),
    )


def _allowance_step(layouts: list[SeamLayout]) -> Step | None:
    turning = [layout for layout in layouts if layout.has_allowance]
    if not turning:
        return None
    folds = any(layout.seam.kind != "lap" for layout in turning)
    rules = (SKIVE_FOLD_DEPTH, *((SKIVE_FOLD_WIDTH, SEAM_STRAIN_MAX) if folds else ()))
    return Step(
        "Skive the Allowances",
        (*_cited(*rules), *((_LEATHER_LEARN_TOP_HAT,) if folds else ())),
        tuple(action for layout in turning for action in _allowance_actions(layout)),
        ("Skiving knife or safety skiver", *(("Sponge",) if folds else ())),
        rules,
        shows=Fold(tuple(_side_names(turning))),
    )


def _glue_action(layout: SeamLayout, pocket_note: str) -> str:
    seam = f"Seam '{layout.seam.name}' ({_edges(layout)})"
    first, rest = _side(layout, 0), ", ".join(_side(layout, i) for i in range(1, len(layout.lines)))
    match layout.seam.kind:
        case "butt":
            return (
                f"{seam}: butt the edges together and glue a {BACKING_STRIP_WIDTH.value:g} mm "
                "backing strip behind the join."
            )
        case "lap":
            return (
                f"{seam}: lap {first} over {rest}, its edge on the dashed line "
                f"{allowance_depth(layout):.2f} mm in, so the Stitch Lines lie on each other; "
                f"glue the overlap{pocket_note}."
            )
        case "fold-over":
            return (
                f"{seam}: glue {first}'s folded Allowance onto {rest}, edge to edge{pocket_note}."
            )
        case "sandwich":
            return (
                f"{seam}: glue {first}'s flange between {rest}, its fold at their edges"
                f"{pocket_note}."
            )
        case "stacked":
            return (
                f"{seam}: lay the edges flush, one on another, and glue {layout.offset:.2f} mm "
                f"in from the edge{pocket_note}."
            )


def _quoted(names: list[str]) -> str:
    quoted = [f"'{name}'" for name in names]
    listed = quoted[0] if len(quoted) == 1 else f"{', '.join(quoted[:-1])} and {quoted[-1]}"
    return f"Seam{'s' if len(names) > 1 else ''} {listed}"


def _flush_edges(design: Design, layouts: list[SeamLayout]) -> str | None:
    """Which Pieces lie flush along which stacked Seams, the Pieces in their Layer Order."""
    order = design.layer_order or []
    groups: dict[tuple[str, ...], list[str]] = {}
    for layout in layouts:
        if layout.seam.kind != "stacked":
            continue
        pieces = {line.piece for line in layout.lines}
        groups.setdefault(tuple(p for p in order if p in pieces), []).append(layout.seam.name)
    if not groups:
        return None
    ranked = sorted(groups.items(), key=lambda group: -len(group[0]))
    parts = [
        f"{', '.join(pieces[:-1])} and {pieces[-1]} along {_quoted(names)}"
        for pieces, names in ranked
    ]
    return f"Edges stitched together lie flush: {'; '.join(parts)}."


def _neighbour(design: Design, line: StitchLine, first: bool) -> str | None:
    """The named edge beside the end of `line` nearest its first hole, or its last."""
    loop = design.piece(line.piece).loop_of(line.edge)
    start, end = loop.edge_span(line.edge) or (0, 0)
    beside = loop.segments[(start - 1 if first else end + 1) % len(loop.segments)].edge
    return f"{line.piece}:{beside}" if beside else None


def _run_ends(design: Design, run: StitchRun) -> tuple[str, str] | None:
    """Where a stitching run starts and ends: the end holes of its Seams that no other Seam of
    the run meets, each named by its Seam and the named edge beside it."""
    ends: list[str] = []
    for layout in run.layouts:
        others = [
            hole
            for other in run.layouts
            if other is not layout
            for line in other.lines
            for hole in line.holes
        ]
        line = layout.lines[0]
        if not line.holes:
            return None
        for hole in (line.holes[0], line.holes[-1]):
            if any(math.dist(hole, o) <= layout.reach for o in others):
                continue
            names = [
                name
                for side in layout.lines
                if side.holes
                and (
                    name := _neighbour(
                        design,
                        side,
                        math.dist(side.holes[0], hole) <= math.dist(side.holes[-1], hole),
                    )
                )
            ]
            ends.append(
                f"the end of Seam '{layout.seam.name}'" + (f" by {names[0]}" if names else "")
            )
    return (ends[0], ends[-1]) if len(ends) == 2 else None


def _run_line(design: Design, run: StitchRun) -> str:
    ends = _run_ends(design, run)
    where = f", starting at {ends[0]} and ending at {ends[1]}" if ends else ""
    if len(run.layouts) == 1:
        return f"Seam '{run.name}'{where}: {in_lengths(run.lengths, run.thread)}."
    return f"Seams {run.name}: one run{where}: {in_lengths(run.lengths, run.thread)}."


def _gap_stops(design: Design) -> list[str]:
    """Where the Stitch Lines either side of each Pocket's Gap stop, clear of its edge."""
    stops: list[str] = []
    for closure in pocket_closures(design):
        piece = design.piece(closure.pocket.opening.piece)
        for found in closure.breaks:
            for gap in found.gaps:
                edge = edge_path(piece.loop_of(gap), gap)
                clear = min(distance_to_path(edge, end) for end in (found.start, found.end))
                stops.append(
                    f"On {piece.name}, Seams '{found.before}' and '{found.after}' stop either "
                    f"side of {piece.name}:{gap}, the Gap of Pocket '{closure.pocket.name}': end "
                    f"their Stitch Lines {clear:.2f} mm clear of its edge, {found.length:.1f} mm "
                    f"apart, and leave {piece.name}:{gap} unstitched."
                )
    return stops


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
    order = design.layer_order or []
    front = order[-1] if order else None
    stacking = (
        [
            f"Stack the Pieces in their Layer Order, back to front: {', '.join(order)}. "
            f"{order[0]}'s grain side faces out at the back and every other Piece lies grain "
            f"side to the front, so {front} is the front face. Lay each on the one behind it "
            f"as the Pattern draws them in one frame.{_UNSOURCED}",
            *(
                [
                    "Glue one layer at a time, back to front: "
                    + ", then ".join(f"{b} onto {a}" for a, b in itertools.pairwise(order))
                    + f"; press each down before spreading cement for the next.{_UNSOURCED}"
                ]
                if len(order) > 1
                else []
            ),
            *([flush] if (flush := _flush_edges(design, layouts)) else []),
        ]
        if order
        else []
    )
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
            *stacking,
            *(_glue_action(layout, pocket_note(layout)) for layout in layouts),
        ),
        ("Contact cement", "Glue spreader", "Roller or hammer", "Binder clips"),
        (BACKING_STRIP_WIDTH,) if butts else (),
        shows=Stack(),
    )
    rank = {name: i for i, name in enumerate(order)}

    def top(layout: SeamLayout) -> str:
        """The Seam's front-most layer, whose front face it is grooved, punched and sewn from."""
        return max((line.piece for line in layout.lines), key=lambda piece: rank[piece])

    def face(piece: str) -> str:
        return f"{piece}'s {'flesh' if rank[piece] == 0 else 'grain'} side"

    def grooved(layout: SeamLayout) -> str:
        return f", on {face(top(layout))}" if order else ""

    short: dict[str, list[str]] = {}
    for layout in layouts if order else []:
        if top(layout) != front:
            short.setdefault(top(layout), []).append(layout.seam.name)
    elsewhere = "".join(
        f"; {_quoted(names)}, which {front} does not reach, from {face(piece)}"
        for piece, names in short.items()
    )

    mark = Step(
        "Mark the Stitch Lines",
        _cited(STITCH_OFFSET_MIN),
        (
            *(
                f"Seam '{layout.seam.name}': groove {layout.offset:.2f} mm in from the edge"
                f"{grooved(layout)}."
                for layout in layouts
            ),
            *_gap_stops(design),
        ),
        ("Stitch groover", "Wing dividers"),
        shows=Work(edges=tuple(_side_names(layouts))),
    )
    punch = Step(
        "Punch the stitch holes",
        _cited(THREAD_PER_SEAM_LENGTH),
        (
            "Punch through the glued layers with the iron held upright, starting at the "
            "corners and working outward; use the 2-prong on curves.",
            *(
                [
                    f"Punch from {front}'s grain side, the front face, so the iron's cleaner "
                    f"entry holes show there{elsewhere}.{_UNSOURCED}"
                ]
                if front
                else []
            ),
            holes,
            *(
                [
                    f"Butt Seams ({butts}): punch each side on its own at the holes marked on "
                    "the Pattern; the sides are spaced differently."
                ]
                if butts
                else []
            ),
            *(
                f"Seam '{layout.seam.name}' ({layout.seam.kind}): punch each side on its own at "
                "the holes marked on the Pattern, while the Pieces are flat."
                for layout in layouts
                if layout.seam.kind in ("fold-over", "sandwich")
            ),
            *(_punch_run(run) for run in runs),
        ),
        (iron, "Mallet", "Poundo board"),
        (HOLE_PER_THREAD,),
        shows=Punch(tuple((None, run.holes) for run in runs)),
    )
    stitch = Step(
        "Saddle stitch",
        _cited(THREAD_PER_SEAM_LENGTH, *((BACKING_STRIP_WIDTH,) if butts else ())),
        (
            "Thread a needle on each end, cross both through every hole, backstitch 3-4 "
            "holes to finish, then hammer the stitches flat.",
            *(
                [f"Sew from the front face ({front}), the side punched from.{_UNSOURCED}"]
                if front
                else []
            ),
            *(
                [
                    f"Butt Seams ({butts}): baseball stitch across the join, from a hole on "
                    "one side to its partner on the other, both threads through each hole."
                ]
                if butts
                else []
            ),
            *(_run_line(design, run) for run in runs),
            *([_JOIN] if any(len(run.lengths) > 1 for run in runs) else []),
        ),
        (thread.needles, thread.description, "Stitching pony or clamp", "Scissors"),
        (THREAD_PER_SEAM_LENGTH, THREAD_TAIL_PER_RUN, *thread.rules),
        shows=Sew(),
    )
    wraps = _wraps(design, layouts)
    if wraps:
        rows = sweatband_rows(design, layouts)
        sides = [
            *((f"{line.piece}:{line.edge}", line.spacing) for lay in layouts for line in lay.lines),
            *((f"the sweatband row on {row.line.piece}", row.line.spacing) for row in rows),
        ]
        off = [
            f"{name} {spacing:.2f} mm"
            for name, spacing in sides
            if spacing is not None and abs(spacing - pitch) > LENGTH_MM
        ]
        keeps = len(off) < len(sides)
        kit = (
            *((iron,) if keeps else ()),
            *((f"Stitching iron, 1-prong{hole}",) if off else ()),
            "Mallet",
            "Poundo board",
        )
        sewing = (thread.needles, thread.description, "Scissors")
        sewn = (BASEBALL_THREAD, THREAD_TAIL_PER_RUN, *thread.rules)
        punching = (
            "With every Piece still flat, punch each side of every Seam on its own at the "
            "holes pricked from the Pattern, the iron held upright"
            + ("; use the 2-prong on curves" if keeps else "")
            + ". The two sides of a butt Seam are spaced differently, so never punch them "
            "together.",
            *(
                [
                    f"Holes spaced off the {pitch:g} mm Pitch don't fall under a multi-prong "
                    f"iron's prongs: {', '.join(off)}. Punch each hole at its prick on its own "
                    f"with the 1-prong iron.{_UNSOURCED}"
                ]
                if off
                else []
            ),
            holes,
            *_punch_totals(design, layouts),
            *(_punch_run(run) for run in runs),
            *(f"Sweatband row on {row.line.piece}: {len(row.line.holes)} holes." for row in rows),
        )
        return _wrapped_steps(design, wraps, runs, mark, punching, kit, sewing, sewn)
    allowance = _allowance_step(layouts)
    return [*([allowance] if allowance else []), glue, mark, punch, stitch]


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
            if len({line.piece == piece.name for line in layout.lines}) == 2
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


def _inside_sides(wrap: _Wrap) -> list[StitchLine]:
    """The sides of the Seams on a wrapped Piece's far edge that end up inside it: both sides
    of a Seam sewn inside out, only the turned Allowance of a fold-over Seam (the Piece laid on
    it keeps its edge outside)."""
    return [
        line
        for layout in wrap.carried
        for line in (layout.lines[:1] if layout.seam.kind == "fold-over" else layout.lines)
    ]


def _side_names(layouts: list[SeamLayout]) -> list[str]:
    return [f"{line.piece}:{line.edge}" for layout in layouts for line in layout.lines]


def _them(edges: list[str]) -> str:
    return "them" if len(edges) > 1 else "it"


def _wrapped_edges_step(design: Design, wraps: list[_Wrap]) -> Step:
    """Round a wrapped Piece every named edge has one fate: finished flat before its Seam is
    sewn inside out, left raw under a glued butt join, or free, and finished here."""
    before = [f"{line.piece}:{line.edge}" for wrap in wraps for line in _inside_sides(wrap)]
    raw = _side_names(
        [layout for wrap in wraps for layout in (wrap.ends, wrap.base) if layout is not None]
    )
    finishes: dict[_EdgeFinish, list[str]] = {}
    for piece in design.pieces:
        free = [
            f"{piece.name}:{edge}"
            for edge in piece.edge_names()
            if f"{piece.name}:{edge}" not in before + raw
        ]
        if free:
            finishes.setdefault(_edge_finish(design, piece), []).extend(free)
    ordered = [(f, finishes[f]) for f in dict.fromkeys(_EDGE_FINISH.values()) if f in finishes]
    return Step(
        "Finish the edges",
        tuple(finish.source for finish, _ in ordered),
        (
            *(f"{', '.join(edges)}: {finish.how} {_them(edges)}." for finish, edges in ordered),
            *([f"Already finished: {', '.join(before)}."] if before else []),
            *(
                [
                    f"Left raw: {', '.join(raw)} are glued edge to edge, and cement grips a "
                    f"raw edge better than a burnished one.{_UNSOURCED}"
                ]
                if raw
                else []
            ),
        ),
        tuple(tool for finish, _ in ordered for tool in finish.tools),
        shows=Work(edges=tuple(edge for _, edges in ordered for edge in edges)),
    )


def _edges_step(design: Design, wraps: list[_Wrap]) -> Step:
    if wraps:
        return _wrapped_edges_step(design, wraps)
    done = [edge for found in _hidden_edges(design) for edge in found.edges]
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
        shows=Work(pieces=tuple(piece.name for piece in design.pieces)),
    )


@dataclass(frozen=True)
class Sweatband:
    """The strip sewn inside a wrapped Piece that stands in a head opening, sized from the
    Design: it lies on the wrapped Piece's inner face, its ends butting where that Piece's do."""

    wrap: _Wrap
    base: SeamLayout
    """The Seam joining the wrapped Piece to the head opening."""
    opening_mm: float
    """Round the head opening, where the middle of the wrapped Piece's thickness stands."""
    band_mm: float
    """The wrapped Piece's thickness."""
    tannage: Tannage
    weight_oz: float
    rules: tuple[Rule, ...]
    """The rules its leather comes from: SWEATBAND_WEIGHT unless the Design states it."""
    stitches: SweatbandRow
    """Its own row of holes on the wrapped Piece, which it is sewn in by."""
    taper: float
    """How much shorter round the inside its upper edge is than its lower: the wrapped Piece
    leans in, its circumference falling by its bottom edge's turning per mm up it."""
    blank: tuple[float, float]
    """The leather it is traced from: the wrapped Piece's Pattern up to its width above the
    bottom edge, as drawn (mm across, mm down)."""

    @property
    def bottom(self) -> StitchLine:
        """The wrapped Piece's side of `base`: its bottom edge."""
        return _own_side(self.base, self.wrap.piece)

    @property
    def row(self) -> StitchLine:
        return self.stitches.line

    @property
    def opening(self) -> StitchLine:
        """The head opening's side of `base`."""
        return _far_side(self.base, self.wrap.piece)

    @property
    def thickness(self) -> float:
        return self.weight_oz * OZ_TO_MM.value

    @property
    def strip(self) -> float:
        """The backing strip behind `base`, between the wrapped Piece and the sweatband's lower
        edge: the head meets the sweatband there, so it counts towards the fit."""
        return BACKING_STRIP_THICKNESS.value

    @property
    def middle(self) -> float:
        """From the middle of the wrapped Piece's thickness in to the sweatband's middle."""
        return self.band_mm / 2 + self.strip + self.thickness / 2

    @property
    def length(self) -> float:
        """Round the middle of its own thickness: a loop moved in by e is 2 pi e shorter
        (docs/research/05 §3.3)."""
        return self.opening_mm - 2 * math.pi * self.middle

    @property
    def cut_length(self) -> float:
        return self.length + SWEATBAND_TRIM.value

    @property
    def inset(self) -> float:
        """From the middle of the wrapped Piece's thickness in to the sweatband's inner face."""
        return self.middle + self.thickness / 2

    @property
    def thread(self) -> float:
        return self.stitches.thread


def sweatbands(design: Design) -> list[Sweatband]:
    """One for each wrapped Piece standing in a Cutout."""
    found: list[Sweatband] = []
    layouts = seam_layouts(design)
    rows = {row.line.piece: row for row in sweatband_rows(design, layouts)}
    for wrap in _wraps(design, layouts):
        material = design.material_for(design.piece(wrap.piece))
        if wrap.base is None or material is None:
            continue
        opening = _far_side(wrap.base, wrap.piece)
        loop = design.piece(opening.piece).loop_of(opening.edge)
        stated = design.sweatband
        bottom = _own_side(wrap.base, wrap.piece)
        piece = design.piece(wrap.piece)
        edge = edge_path(piece.loop_of(bottom.edge), bottom.edge)
        side = interior_side(piece, bottom.edge)
        length = path_length(edge)
        # The band's rulings are square to its bottom edge (each arc a frustum's development).
        strip = [
            (x + nx * up, y + ny * up)
            for k in range(math.ceil(length) + 1)
            for x, y in [point_along(edge, length * k / math.ceil(length))]
            for nx, ny in [
                inward_normal(side, direction_along(edge, length * k / math.ceil(length)))
            ]
            for up in (0.0, SWEATBAND_WIDTH.value)
        ]
        xs, ys = [x for x, _ in strip], [y for _, y in strip]
        found.append(
            Sweatband(
                wrap,
                wrap.base,
                path_length(edge_path(loop, opening.edge)),
                material.weight_oz * OZ_TO_MM.value,
                stated.tannage if stated else "vegetable",
                stated.weight_oz if stated else SWEATBAND_WEIGHT.value,
                () if stated else (SWEATBAND_WEIGHT,),
                rows[wrap.piece],
                SWEATBAND_WIDTH.value * turning(edge, side),
                (max(xs) - min(xs), max(ys) - min(ys)),
            )
        )
    return found


_FIEBINGS = "https://www.buckleguy.com/buckleguy-blog/guide-to-fiebings-leather-care-products/"
_FINISHES = {"oil": "neatsfoot oil", "topcoat": "Resolene topcoat"}
"""What each `Design.finish` entry is, as Materials lists it."""


def thread_line(design: Design) -> str | None:
    """Materials' line for the thread: what it is, and that its colour is the maker's to
    choose, since a Design states none."""
    layouts = seam_layouts(design)
    if not layouts:
        return None
    return (
        f"- Thread: {_thread(layouts).material} ({_ATKINSON}); colour is the maker's choice; "
        "the Design states none"
    )


def tee_seams(design: Design) -> list[tuple[str, str, str]]:
    """The Seams a Wrapped Piece stands in a Cutout by (ADR 0008), each with the Cutout's edge
    and the Wrapped Piece, whose grain face that edge meets."""
    found: list[tuple[str, str, str]] = []
    for wrap in _wraps(design, seam_layouts(design)):
        if wrap.base:
            cut = _far_side(wrap.base, wrap.piece)
            found.append((wrap.base.seam.name, f"{cut.piece}:{cut.edge}", wrap.piece))
    return found


def finish_line(design: Design) -> str:
    """Materials' line for the finish, saying so when the Design states none."""
    if not design.finish:
        return (
            "- Finish: none stated in the Design; the leather is left natural (no dye, oil or "
            "topcoat)."
        )
    return f"- Finish: {', then '.join(_FINISHES[f] for f in design.finish)}"


def _finish_step(design: Design) -> Step | None:
    """Oil once assembled (research 05 [H6]), topcoat last (research 01 §3, [S27])."""
    if not design.finish:
        return None
    actions = {
        "oil": "Wipe a light coat of neatsfoot oil over the grain side of the assembled Item "
        f"with a sponge and let it soak in overnight.{_UNSOURCED}",
        "topcoat": "Last, apply Resolene, a flexible, water resistant acrylic topcoat, in thin "
        "coats with a dauber, letting each dry.",
    }
    sources = {"oil": _TOP_HAT, "topcoat": _FIEBINGS}
    return Step(
        " and ".join(f for f in design.finish).capitalize(),
        tuple(sources[f] for f in design.finish),
        tuple(actions[f] for f in design.finish),
        tuple(
            {"oil": "Neatsfoot oil and sponge", "topcoat": "Resolene and dauber"}[f]
            for f in design.finish
        ),
        shows=Work(pieces=tuple(piece.name for piece in design.pieces)),
    )


_HAT_ORDER = "https://americanhatmakers.com/blogs/how-to/make-a-leather-hat"
_BEAVERSLAYER = BACKING_STRIP_WIDTH.source or ""
_TOP_HAT = "https://sites.google.com/site/leatherlearn/Home/tophat"
_HATS_AND_VISORS = "https://leatherworker.net/forum/topic/7713-hats-and-visors"
_SWEATBAND = "https://hatalk.com/project/preparing-a-leather-sweatband"
_HAT_SHAPING = "https://americanhatmakers.com/pages/hat-shaping"
_HAT_BAND = "https://leatherworker.net/forum/topic/122463-cowboy-hat-can-it-be-sewn-on-my-cobra-class-26/page/2"


_UNSOURCED = " (**Provisional**: method not sourced; verify on a Mock-up)"
"""Flags one action the research gives no source for, inside a step that is otherwise cited."""


def unsourced_methods(step: Step) -> list[str]:
    """The step's actions flagged as having no source, without the flag."""
    return [a.removesuffix(_UNSOURCED) for a in step.actions if a.endswith(_UNSOURCED)]


def in_lengths(lengths: list[ThreadLength], thread: float) -> str:
    """The thread a run needs, and the lengths it is cut in when one would be unworkable."""
    if len(lengths) == 1:
        return f"{thread:.0f} mm of thread"
    holes = ", ".join(str(n.holes) for n in lengths)
    return (
        f"{thread:.0f} mm of thread in {len(lengths)} lengths of at most "
        f"{max(n.thread for n in lengths):.0f} mm, each sewing in turn {holes} holes"
    )


_JOIN = (
    "When a length runs out, backstitch it through the 3-4 holes before its last, then start "
    "the next length 3-4 holes back, sewing over those holes, and carry on; trim both old ends "
    f"close.{_UNSOURCED}"
)


def _baseball(run: StitchRun) -> str:
    [layout] = run.layouts
    a, b = layout.lines
    return (
        "Baseball stitch across the join: a needle on each end of the thread, each passing from "
        f"a hole on one side to its partner on the other, through all {run.holes} holes "
        f"({len(a.holes)} on {a.piece}:{a.edge}, {len(b.holes)} on {b.piece}:{b.edge}); "
        f"{in_lengths(run.lengths, run.thread)}. Start at the two ringed holes, which are "
        "partners, and pair each next hole with the next one on the other side."
    )


def _joins(lengths: list[ThreadLength]) -> list[str]:
    return [_JOIN] if len(lengths) > 1 else []


_TIE_OFF = (
    "At the run's last hole, tie off: take each needle back through the 3-4 holes before it, "
    f"pull the threads snug and trim them close.{_UNSOURCED}"
)


def _inside_edges_step(design: Design, wrap: _Wrap) -> Step | None:
    """The edges that end up inside the wrapped Piece, finished while the Pieces are flat."""
    if not wrap.carried:
        return None
    finishes: dict[_EdgeFinish, list[str]] = {}
    for line in _inside_sides(wrap):
        finish = _edge_finish(design, design.piece(line.piece))
        finishes.setdefault(finish, []).append(f"{line.piece}:{line.edge}")
    edges = [edge for found in finishes.values() for edge in found]
    why = " ".join(
        f"Seam '{layout.seam.name}' folds {_side(layout, 0)}'s Allowance in under "
        f"{layout.lines[1].piece},"
        if layout.seam.kind == "fold-over"
        else f"Seam '{layout.seam.name}' is sewn inside out and turned,"
        for layout in wrap.carried
    )
    return Step(
        f"Finish {' and '.join(edges)}",
        (),
        tuple(
            f"{', '.join(found)}: {finish.how} {_them(found)} now, while the Pieces are flat. "
            f"{why} so these edges end up inside {wrap.piece} where no tool reaches."
            for finish, found in finishes.items()
        ),
        tuple(tool for finish in finishes for tool in finish.tools),
        shows=Work(edges=tuple(edges)),
    )


def _curved_strip(layout: SeamLayout) -> str:
    """A straight strip can't lie flat round a curved join, so it goes on in short lengths."""
    longest = max(line.length for line in layout.lines)
    most = BACKING_STRIP_LENGTH.value
    return (
        f"Seam '{layout.seam.name}' curves, so cut its backing strip into "
        f"{math.ceil(longest / most)} lengths of at most {most:g} mm and lay them end to end "
        f"round the join, butted, as each is glued.{_UNSOURCED}"
    )


def _rim_skive_step(layout: SeamLayout) -> Step:
    """A fold-over Seam's Allowance on a wrapped Piece is skived flat, as on a flat Item."""
    side, depth = _side(layout, 0), allowance_depth(layout)
    return Step(
        f"Skive {side}'s Allowance",
        (*_cited(SKIVE_FOLD_DEPTH, SKIVE_FOLD_WIDTH), _TOP_HAT),
        (
            f"On the flesh side, skive {side}'s Allowance down to half its thickness for "
            f"{depth * SKIVE_FOLD_WIDTH.value:.2f} mm in from the edge, twice the fold, so it "
            f"turns onto {layout.lines[1].piece} without a ridge.",
        ),
        ("Skiving knife or safety skiver",),
        (SKIVE_FOLD_DEPTH, SKIVE_FOLD_WIDTH, SEAM_STRAIN_MAX),
        shows=Work(edges=(side,)),
    )


def _fold_on_step(
    wrap: _Wrap, layout: SeamLayout, run: StitchRun, sewing: tuple[str, ...], sewn: tuple[Rule, ...]
) -> Step:
    """A flat Piece sewn onto a wrapped Piece's far edge by a fold-over Seam: the edge's damp
    Allowance folds in at its Stitch Line and the flat Piece lies on it (docs/research/05 §2
    [H6]). Sewn right side out (ADR 0007): the flat Piece's edge stands the offset outside the
    wrapped Piece, so it can't go inside the wrapped Piece turned inside out."""
    rim, top = layout.lines
    side, seam = f"{rim.piece}:{rim.edge}", layout.seam.name
    return Step(
        f"Sew {top.piece} onto {wrap.piece}'s folded Allowance",
        (_HAT_ORDER, _TOP_HAT),
        (
            f"Dampen {side}'s Allowance so it folds without creasing; keep {top.piece} dry and "
            "stiff.",
            f"Stand {wrap.piece} on its bottom edge, grain side out, and fold {side}'s Allowance "
            f"in along the dashed line, {allowance_depth(layout):.2f} mm from its edge, until it "
            f"lies level, square to {wrap.piece}: the fold is its Stitch Line.",
            f"Lay {top.piece} on the folded Allowance, grain side up, {top.piece}'s {BACK} tick "
            f"on Seam '{wrap.ends.seam.name}' and its {FRONT} tick on {rim.piece}'s {FRONT} tick: "
            f"{top.piece}'s Stitch Line on the fold, its edge {layout.offset:.2f} mm outside "
            f"{wrap.piece}. It goes on right side out: its edge stands outside {wrap.piece}, so "
            f"it would not go in with {wrap.piece} turned inside out.{_UNSOURCED}",
            f"Seam '{seam}' is not glued: hold {top.piece} on the Allowance with binder clips "
            "every few holes, ticks matched, and move them along as the stitching reaches "
            f"them.{_UNSOURCED}",
            f"Saddle stitch from {top.piece}'s grain side through {top.piece} and the folded "
            f"Allowance: a needle on each end of the thread, both through every hole, each of the "
            f"{len(rim.holes)} holes on {side} under its partner of the {len(top.holes)} on "
            f"{top.piece}:{top.edge}; {run.thread:.0f} mm of thread. Start at the two ringed "
            "holes, which are partners.",
            _TIE_OFF,
        ),
        ("Binder clips", *sewing),
        (THREAD_PER_SEAM_LENGTH, *(rule for rule in sewn if rule is not BASEBALL_THREAD)),
        shows=FoldOn(top.piece, wrap.piece, seam),
    )


def _wrapped_steps(
    design: Design,
    wraps: list[_Wrap],
    runs: list[StitchRun],
    mark: Step,
    punching: tuple[str, ...],
    kit: tuple[str, ...],
    sewing: tuple[str, ...],
    sewn: tuple[Rule, ...],
) -> list[Step]:
    """A hat's order (docs/research/05 R16): punch flat, close the band, sew the top in inside
    out, turn, join the brim."""
    run_of = {run.layouts[0].seam.name: run for run in runs}
    strip = BACKING_STRIP_WIDTH.value
    glue_tools = ("Contact cement", "Glue spreader", "Roller or hammer")

    def backed_join(
        layout: SeamLayout, placing: str, cement: str, path: tuple[str, ...] = ()
    ) -> tuple[str, ...]:
        return (
            placing,
            f"Seam '{layout.seam.name}' ({_edges(layout)}): {cement}",
            f"Work from the grain side: the stitches cross the join there.{_UNSOURCED}",
            *path,
            _baseball(run_of[layout.seam.name]),
            *_joins(run_of[layout.seam.name].lengths),
            _TIE_OFF,
            "The backing strip has no holes: open each one through it with the scratch awl as "
            f"the stitching reaches it.{_UNSOURCED}",
        )

    def meeting(piece: str, wrap: _Wrap, edge: StitchLine) -> str:
        """Where a Piece joined to the wrapped Piece's `edge` goes: tick on tick."""
        return (
            f"{piece}'s {BACK} tick on Seam '{wrap.ends.seam.name}' and its {FRONT} tick on the "
            f"{FRONT} tick of {edge.piece}:{edge.edge}"
        )

    steps: list[Step] = [
        Step(
            "Transfer the Pattern's marks",
            (),
            (
                *(
                    f"The Pattern's blue ticks show where the Pieces meet: {BACK} is where "
                    f"{wrap.piece}'s two ends land (Seam '{wrap.ends.seam.name}'), {FRONT} is "
                    "half-way round from it."
                    for wrap in wraps
                ),
                "Tape its Pattern to each Piece, grain side up, edges aligned. With the scratch "
                "awl prick through the paper at every stitch hole and into the Piece's edge at "
                f"every {BACK} and {FRONT} tick, then lift the Pattern; the punch step punches "
                f"at these pricks.{_UNSOURCED}",
                "Note the holes ringed in blue: a Seam's stitching starts at its two ringed "
                "holes, one on each side.",
            ),
            ("Scratch awl", "Masking tape"),
            shows=Work(pieces=tuple(piece.name for piece in design.pieces)),
        )
    ]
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
                    shows=Work(edges=(f"{brim.piece}:{brim.edge}",)),
                )
            )
        for layout in wrap.carried:
            if layout.seam.kind == "fold-over":
                steps.append(_rim_skive_step(layout))
    steps += [
        mark,
        Step(
            "Punch the stitch holes",
            (_BEAVERSLAYER, *_cited(HOLE_PER_THREAD)),
            punching,
            kit,
            (HOLE_PER_THREAD,),
            shows=Punch(tuple(_holes_per_piece(design))),
        ),
    ]
    steps += [step for wrap in wraps if (step := _inside_edges_step(design, wrap))]
    for wrap in wraps:
        steps.append(
            Step(
                f"Close {wrap.piece} into a ring",
                (_HAT_ORDER, _BEAVERSLAYER, _TANDY_CEMENT),
                backed_join(
                    wrap.ends,
                    f"Bend {wrap.piece} round, grain side out. The two ends marked {BACK} meet.",
                    f"spread contact cement on the edges and on the {strip:g} mm backing strip; "
                    "butt the edges together and glue the backing strip behind the join, flesh "
                    "side to flesh side, centred on it.",
                ),
                (*glue_tools, *sewing),
                (BACKING_STRIP_WIDTH, *sewn),
                shows=Close(wrap.piece, wrap.ends.seam.name, strip),
            )
        )
        for layout in wrap.carried:
            top = _far_side(layout, wrap.piece)
            rim = _own_side(layout, wrap.piece)
            if layout.seam.kind == "fold-over":
                steps.append(_fold_on_step(wrap, layout, run_of[layout.seam.name], sewing, sewn))
                continue
            steps.append(
                Step(
                    f"Sew {top.piece} into {wrap.piece} inside out",
                    (_HAT_ORDER, _TOP_HAT),
                    (
                        f"Dampen {wrap.piece}: wipe its flesh side with a wet sponge until the "
                        "grain side darkens evenly all over, then leave it "
                        f"{BAND_DAMP_REST.value:g} min in a plastic bag, until the grain is back "
                        "nearly to its dry colour but still cool to the touch: then "
                        f"{rim.piece}:{rim.edge} bends without creasing. Keep {top.piece} dry "
                        f"and stiff. If {wrap.piece} dries pale before it is turned, wipe it "
                        f"damp again.{_UNSOURCED}",
                        f"Turn {wrap.piece} inside out, grain side in, before {top.piece} goes "
                        f"in: the backing strip of Seam '{wrap.ends.seam.name}' is then outside.",
                        f"Set {top.piece} into the top of {wrap.piece}, grain to grain, "
                        f"{meeting(top.piece, wrap, rim)}: {rim.piece}:{rim.edge} and "
                        f"{top.piece}:{top.edge} meet edge to edge at a right angle, "
                        f"{top.piece} lying across {wrap.piece}'s top.",
                        f"Seam '{layout.seam.name}' is not glued and has no backing strip: hold "
                        "its edges together with binder clips, each clip's jaws over the corner "
                        f"where they meet. Clip the {BACK} ticks together first, then the "
                        f"{FRONT} ticks, then each side {round(len(rim.holes) / 4)} holes on "
                        f"from {BACK}, a quarter of the way round, then one between each pair; "
                        f"move each along as the stitching reaches it.{_UNSOURCED}",
                        "Work from the flesh side, now facing you: the stitches cross the join "
                        f"there and end up inside once it is turned.{_UNSOURCED}",
                        _baseball(run_of[layout.seam.name]),
                        *_joins(run_of[layout.seam.name].lengths),
                        _TIE_OFF,
                    ),
                    ("Binder clips", "Sponge", "Plastic bag", *sewing),
                    (BAND_DAMP_REST, *sewn),
                    shows=SewIn(top.piece, wrap.piece, layout.seam.name),
                )
            )
        if any(layout.seam.kind != "fold-over" for layout in wrap.carried):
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
                    shows=Turn(wrap.piece),
                )
            )
        if wrap.base:
            brim = _far_side(wrap.base, wrap.piece)
            steps.append(
                Step(
                    f"Join {wrap.piece} to {brim.piece}",
                    (_HAT_ORDER, _BEAVERSLAYER, _HATS_AND_VISORS, _TANDY_CEMENT),
                    (
                        _curved_strip(wrap.base),
                        *backed_join(
                            wrap.base,
                            f"Lay {brim.piece} grain side up and stand {wrap.piece} in "
                            f"{brim.piece}:{brim.edge}, "
                            f"{meeting(brim.piece, wrap, _own_side(wrap.base, wrap.piece))}. "
                            "It is a Tee Seam, not edge to edge: "
                            f"{brim.piece}:{brim.edge}'s cut edge touches {wrap.piece}'s grain "
                            f"face all round, {wrap.piece}'s bottom edge level with "
                            f"{brim.piece}'s skived flesh side.",
                            f"spread contact cement on {brim.piece}:{brim.edge}'s cut edge and on "
                            f"the {wrap.piece}'s grain face it meets (roughed up first), on "
                            f"{wrap.piece}'s flesh side and {brim.piece}'s skived flesh side for "
                            f"{strip / 2:g} mm from the join, and on the {strip:g} mm backing "
                            "strip. Fold each length of backing strip lengthwise into an L, "
                            f"{strip / 2:g} mm each way, and glue one half up {wrap.piece}'s "
                            f"flesh side inside the crown and the other out under {brim.piece}'s "
                            f"flesh side, the fold under {wrap.piece}'s bottom edge.{_UNSOURCED}",
                            (
                                "Each stitch circles the join: on the grain side it crosses the "
                                f"corner from a hole in {wrap.piece} (through {wrap.piece} and "
                                "the strip's upright half) to its partner in "
                                f"{brim.piece} (through {brim.piece} and the strip's flat half); "
                                f"underneath it runs round the strip's fold.{_UNSOURCED}",
                            ),
                        ),
                    ),
                    (*glue_tools, *sewing),
                    (BACKING_STRIP_WIDTH, BACKING_STRIP_LENGTH, *sewn),
                    shows=Stand(wrap.piece, brim.piece, wrap.base.seam.name, strip),
                )
            )
    return steps


def _sweatband_step(band: Sweatband, thread: _Thread) -> Step:
    """Fitted last (R16). The research sources only that it goes in last, at the join to the
    brim, and is trimmed to fit; the rest is flagged."""
    wrap = band.wrap
    back, row = wrap.ends.seam.name, f"{band.bottom.piece}:{band.bottom.edge}"
    return Step(
        "Fit the sweatband",
        (_SWEATBAND,),
        (
            f"Cut the sweatband on {wrap.piece}'s curve: {wrap.piece} leans in, so for a "
            f"sweatband lying {SWEATBAND_WIDTH.value:g} mm up its inside, its upper edge is "
            f"{band.taper:.1f} mm shorter than its lower, and a straight strip would stand that "
            "much too long along it.",
            f"Lay {wrap.piece}'s Pattern on the sweatband leather, trace {row}, then mark "
            f"{SWEATBAND_WIDTH.value:g} mm up from it, square to it, every few cm and join the "
            f"marks. Carry both lines on past the Pattern's end by sliding it along its own "
            f"curve, until the lower one is {band.cut_length:.0f} mm long: {band.length:.0f} mm "
            f"round the inside of {wrap.piece} plus {SWEATBAND_TRIM.value:g} mm to trim. Cut "
            f"along both lines.{_UNSOURCED}",
            f"Last, stand it inside {wrap.piece}, grain side towards the head, one long edge "
            f"level with {row} and one end on Seam '{back}'. Work it round the inside and trim "
            f"the other end so the two ends butt on Seam '{back}'; they are not joined to each "
            f"other.{_UNSOURCED}",
            f"Hold it there with binder clips over its upper edge and {wrap.piece} every few "
            "holes, a scrap of leather under each jaw so it doesn't mark the grain; move them "
            f"round ahead of the stitching.{_UNSOURCED}",
            f"Saddle stitch it to {wrap.piece} by its own row of {len(band.row.holes)} holes "
            f"({band.row.spacing or 0:.2f} mm apart), punched flat with the rest "
            f"{band.stitches.above:.2f} mm up from {band.bottom.piece}:{band.bottom.edge}: "
            f"through two layers: {wrap.piece} and the sweatband, clear of the backing strip and "
            f"of Seam '{band.base.seam.name}'; its stitches show on {wrap.piece}'s grain side, a "
            "ring round the outside of the crown just above the brim. Starting at the row's "
            f"end beside Seam '{back}', "
            "push the scratch awl from outside through each hole and on through the sweatband, "
            "pass one needle through from each side and work round to the row's other end; "
            f"backstitch 3-4 holes to finish; {in_lengths(band.stitches.lengths, band.thread)}."
            f"{_UNSOURCED}",
            *_joins(band.stitches.lengths),
        ),
        ("Scratch awl", thread.needles, thread.description, "Scissors"),
        (
            SWEATBAND_WIDTH,
            *band.rules,
            SWEATBAND_TRIM,
            THREAD_PER_SEAM_LENGTH,
            THREAD_TAIL_PER_RUN,
            *thread.rules,
        ),
        shows=Line(band),
    )


def _forming_steps(wraps: list[_Wrap]) -> list[Step]:
    """Shape a hat's brim once it is joined on. The Design draws the brim flat and has no way
    to say otherwise, so flat is the shape; soaking comes before the rim is burnished."""
    steps: list[Step] = []
    for wrap in wraps:
        if wrap.base is None:
            continue
        brim = _far_side(wrap.base, wrap.piece).piece
        dry = " and ".join([wrap.piece, *(_far_side(c, wrap.piece).piece for c in wrap.carried)])
        steps.append(
            Step(
                f"Wet-form {brim}",
                (_BEAVERSLAYER, _HATS_AND_VISORS, _HAT_SHAPING),
                (
                    f"Holding the Item by {wrap.piece}, soak only {brim} in hot water; keep "
                    f"{dry} out of the water, since soaking a finished hat can stain it.",
                    f"Once it bends easily, shape it flat, as the Pattern draws it, with "
                    f"{BRIM_CURL.value:g} mm of lift at its rim: stand the Item on a flat board "
                    f"with {brim} down, lay a cloth over {brim} and weight {brim} flat all "
                    f"round.{_UNSOURCED}",
                    f"Let it dry naturally, away from heat, for {BRIM_DRYING_DAYS.value:g} days "
                    "(the source says a few days) before lifting the weights; never in a "
                    "microwave.",
                ),
                ("Basin of hot water", "Flat board", "Cloth and weights"),
                (BRIM_CURL, BRIM_DRYING_DAYS),
                shows=Form(brim, BRIM_CURL.value),
            )
        )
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
        lines.append(
            f"- Backing strip, suede, {BACKING_STRIP_THICKNESS.value:g} mm thick, "
            f"{BACKING_STRIP_WIDTH.value:g} mm wide: {strips}"
        )
        rules += (BACKING_STRIP_THICKNESS, BACKING_STRIP_WIDTH)
        lines.append(
            "- Hat band: none; it is optional trim round the crown's base, covering the join to "
            f"the brim ({_HAT_BAND}), and this Design has none."
        )
    for band in sweatbands(design):
        lines.append(
            f"- Sweatband, {band.tannage} {band.weight_oz:g} oz, "
            f"{SWEATBAND_WIDTH.value:g} mm wide, {band.cut_length:.0f} mm long, cut on "
            f"{band.wrap.piece}'s curve from a piece at least {band.blank[0]:.0f} x "
            f"{band.blank[1]:.0f} mm "
            f"({band.length:.0f} mm round the inside of {band.wrap.piece} plus "
            f"{SWEATBAND_TRIM.value:g} mm to trim)"
        )
        rules += (*band.rules, SWEATBAND_WIDTH, SWEATBAND_TRIM)
    return lines, rules


def _load_step(design: Design) -> Step | None:
    """Each Pocket tried with its contents once the Item is finished, lowest layer first, as
    the stack fills: what the pocket-fit and pocket-reach Checks hold it to is what to look
    for."""
    if not design.pockets:
        return None
    reaches = {reach.pocket.name: reach for reach in pocket_reaches(design)}
    pockets = sorted(
        design.pockets, key=lambda p: reaches[p.name].layer if p.name in reaches else 0
    )
    actions: list[str] = []
    for pocket in pockets:
        opening = f"{pocket.opening.piece}:{pocket.opening.edge}"
        reach = reaches.get(pocket.name)
        face = f", on the {reach.face} face" if reach else ""
        many = pocket.contents.count > 1
        stands = (
            f"; resting on the bottom Stitch Line {'they stand' if many else 'it stands'} "
            f"{reach.stands:.1f} mm out of {opening}"
            if reach
            else ""
        )
        gaps = "".join(
            f" With a thumb in the Gap, push the cards up through {pocket.opening.piece}:{gap} "
            f"and out of {opening}."
            for gap in pocket.gaps
        )
        actions.append(
            f"Pocket '{pocket.name}' ({opening}{face}): slide in its "
            f"{pocket.contents.describe()}, one at a time. "
            f"Look for: each goes in without forcing and comes out with a steady pull{stands}; "
            f"the layers either side lie flat over the stack, not bowed.{gaps}"
        )
    actions.append(
        "If a card binds, or stands out more or less than this, note it in the Mock-up notes "
        "against the Pocket Clearance values."
    )
    return Step(
        "Load the Pockets",
        (),
        tuple(actions),
        (),
        POCKET_RULES,
        shows=Fill(tuple(pocket.name for pocket in pockets)),
    )


def construction_steps(design: Design) -> list[Step]:
    """The ordered steps for this Design."""
    hidden = _hidden_edges_step(design)
    layouts = seam_layouts(design)
    wraps = _wraps(design, layouts)
    return [
        _print_step(design),
        _cut_step(design),
        *([hidden] if hidden else []),
        *_seam_steps(design, layouts),
        *_forming_steps(wraps),
        _edges_step(design, wraps),
        *([finish] if (finish := _finish_step(design)) else []),
        *(_sweatband_step(band, _thread(layouts)) for band in sweatbands(design)),
        *([load] if (load := _load_step(design)) else []),
    ]
