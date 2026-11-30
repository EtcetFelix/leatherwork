"""Leather rules: every number the engine applies to leather, with where it came from.

To add a rule, define a `Rule` here with its value and unit, and either a source URL from
docs/research or a `Measure`, which marks it a Provisional Value and tells the maker how to
confirm it. Whatever applies a rule records it (see `renderers.build_sheet`), so the Build Sheet
can cite or flag it and the Mock-up Checklist can ask for it.
"""

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Measure:
    """How a Mock-up or first build confirms a Provisional Value."""

    how: str
    """One line telling the maker what to measure."""


@dataclass(frozen=True)
class Rule:
    name: str
    value: float
    unit: str
    basis: str | Measure
    """The URL backing the value, or, for a Provisional Value awaiting a Mock-up, how to
    measure it."""

    @property
    def source(self) -> str | None:
        return self.basis if isinstance(self.basis, str) else None

    @property
    def measure(self) -> str | None:
        return self.basis.how if isinstance(self.basis, Measure) else None

    @property
    def provisional(self) -> bool:
        return isinstance(self.basis, Measure)


OZ_TO_MM = Rule(
    "leather thickness per oz of weight (nominal)",
    0.4,
    "mm/oz",
    "https://weaverleathersupply.com/pages/leather-thickness",
)

CUTTING_WASTE = Rule(
    "leather cutting waste allowance on net Piece area",
    15,
    "%",
    Measure(
        "On the first leather build, measure the leather used against the Pieces' net area "
        "under Materials."
    ),
)

_WEAVER_GROOVER = (
    "https://www.weaverleathersupply.com/pages/"
    "how-to-use-a-stitch-groover-a-leathercraft-essential-explained"
)

STITCH_OFFSET_MIN = Rule("Stitch Line offset from the edge, minimum", 3.2, "mm", _WEAVER_GROOVER)

STITCH_OFFSET_MAX = Rule(
    "Stitch Line offset from the edge, maximum unless the stack is thicker",
    4.8,
    "mm",
    _WEAVER_GROOVER,
)

STITCH_OFFSET_PER_THICKNESS = Rule(
    "Stitch Line offset per mm of stacked leather thickness (Stohlman)",
    1,
    "mm/mm",
    "https://makezine.com/article/craft/yarncraft/handstitch-leather/",
)

HOLE_SPACING_TOLERANCE = Rule(
    "stitch hole spacing allowed off the Pitch, and between the sides of a Seam",
    3,
    "%",
    Measure(
        "Punch each stacked Seam through all its layers: do the holes line up, and does the "
        "spacing look even where the Build Sheet's Stitching table is off the Pitch?"
    ),
)

HOLE_PAIR_TOLERANCE = Rule(
    "how far apart two holes stitched through together may lie once assembled",
    0.2,
    "mm",
    Measure(
        "Fold a punched Mock-up's Allowance onto the Piece it lies on and push an awl through "
        "each hole pair: does it pass both without reaming either?"
    ),
)

SEAM_STRAIN_MAX = Rule(
    # docs/research/05 R8 and ADR 0004: the strain (2 pi e / P) a curved Seam's sides carry.
    "stitch hole spacing allowed off the Pitch on each side of a butt Seam",
    5,
    "%",
    Measure(
        "Pin the hole pairs across each butt Seam's join: does the join lie flat, or ripple on "
        "the side with the closer holes?"
    ),
)

_BEAVERSLAYER = "https://www.leatherworker.net/BeaverslayerHat.pdf"

BACKING_STRIP_WIDTH = Rule("backing strip width behind a butt Seam", 12.7, "mm", _BEAVERSLAYER)

BACKING_STRIP_THICKNESS = Rule(
    # docs/research/05 [H3] names a suede strip but not its thickness.
    "backing strip thickness",
    0.8,
    "mm",
    Measure("On the leather build, measure the suede backing strip with calipers."),
)

BACKING_STRIP_LENGTH = Rule(
    "backing strip length, cut to follow a curved join in lengths laid end to end",
    25,
    "mm",
    Measure(
        "Glue the lengths round the card Mock-up's brim join: does each lie flat on both "
        "Pieces, without pleats or gaps between lengths?"
    ),
)

THREAD_PER_SEAM_LENGTH = Rule(
    "saddle-stitch thread length per length of Stitch Line",
    4,
    "x",
    "https://weaverleathersupply.com/pages/hand-sewing-leather",
)

SKIVE_WIDTH = Rule(
    "skive width on a Cutout edge butt-joined to a wrapped Piece, down to half its thickness",
    12.7,
    "mm",
    _BEAVERSLAYER,
)

_SKIVING = "https://leatherworker.net/forum/topic/58680-turned-edges-corners"

SKIVE_FOLD_DEPTH = Rule(
    # docs/research/01 §2.5 [S23]: a turned or folded edge, or an overlap, is skived to about
    # half its thickness.
    "skived thickness of a lapped or turned Allowance, per thickness of the leather",
    0.5,
    "x",
    _SKIVING,
)

SKIVE_FOLD_WIDTH = Rule(
    # docs/research/01 §2.5 [S23]: the skived zone is about twice the fold width.
    "skive width per width of the lapped or turned Allowance",
    2,
    "x",
    "https://chestofbooks.com/business/clothing/footwear/The-Manufacture-Of-Boots-And-Shoes/"
    "Skiving.html",
)

SWEATBAND_WIDTH = Rule(
    "sweatband width",
    44,
    "mm",
    Measure(
        "Tape a card strip this wide inside the Mock-up where the sweatband goes: does it sit "
        "comfortably on the forehead?"
    ),
)

SWEATBAND_WEIGHT = Rule(
    # docs/research/05 §3.3 sizes a head opening for a 1.2 mm sweatband, 3 oz nominal.
    "sweatband leather weight",
    3,
    "oz",
    Measure("On the leather build, record the weight and thickness of the sweatband fitted."),
)

HAT_SIZE = Rule(
    # docs/research/05 R1: US size = head circumference in cm / 8.
    "head circumference per US hat size",
    8,
    "cm",
    "https://en.wikipedia.org/wiki/Hat_size",
)

FIT_EASE = Rule(
    "ease between the head and the sweatband",
    0,
    "mm",
    Measure(
        "Wear the Mock-up with a strip as thick as the sweatband taped inside: is it snug "
        "without pressure on a head of the circumference under Fit?"
    ),
)

HEAD_OPENING_PER_INSET = Rule(
    # docs/research/05 R2: the opening is the head's outline moved out to the middle of the
    # band's thickness, and a loop moved out by e is 2 pi e longer.
    "head opening perimeter per mm from the head out to the middle of the band (2 pi)",
    2 * math.pi,
    "mm/mm",
    Measure(
        "Wear the card crown with a strip as thick as the sweatband taped inside: does the "
        "opening sit on the head without gaping or pinching?"
    ),
)

HEAD_OPENING_TOLERANCE = Rule(
    "head opening allowed off the perimeter, length and width the head needs",
    1,
    "mm",
    Measure("Measure the card opening's perimeter, length and width with a tape against Fit."),
)

REGULAR_OVAL = Rule(
    # docs/research/05 R3, from secondhand hatters' grades: the head shape when none is stated.
    "head length over width for a regular oval",
    35,
    "mm",
    Measure(
        "Measure the wearer's head length and width with calipers or a head conformer and "
        "compare their difference with this value."
    ),
)

# docs/research/05 R14, from secondhand retail listings: outside these a Check warns.
CROWN_HEIGHT_MIN = Rule(
    "crown height, least usual",
    95,
    "mm",
    Measure("Judge the card Mock-up's proportions on the wearer."),
)
CROWN_HEIGHT_MAX = Rule(
    "crown height, most usual",
    127,
    "mm",
    Measure("Judge the card Mock-up's proportions on the wearer."),
)
BRIM_WIDTH_MIN = Rule(
    "brim width, least usual",
    64,
    "mm",
    Measure("Judge the card Mock-up's proportions on the wearer."),
)
BRIM_WIDTH_MAX = Rule(
    "brim width, most usual",
    100,
    "mm",
    Measure("Judge the card Mock-up's proportions on the wearer."),
)

BRIM_CURL = Rule(
    "brim rim lift when wet-formed (0: formed flat)",
    0,
    "mm",
    Measure(
        "On the leather build, lay a steel rule across the dried brim and measure how far the "
        "rim lifts off the board."
    ),
)

BRIM_DRYING_DAYS = Rule(
    "brim drying time after wet-forming",
    3,
    "days",
    Measure("On the leather build, record the days until the brim is dry and firm through."),
)

SWEATBAND_TRIM = Rule(
    "sweatband extra length, trimmed off at fitting",
    20,
    "mm",
    Measure("On the leather build, record the length trimmed off when the sweatband's ends butt."),
)

BASEBALL_THREAD = Rule(
    "baseball-stitch thread per stitch, in lengths of 4 Stitch Line offsets + 1 Pitch "
    "(each of 2 threads crosses the join and passes through the leather to the next hole)",
    2,
    "x",
    Measure(
        "On the leather build, measure the thread left over from each butt Seam's run and "
        "divide the thread used by its stitches."
    ),
)

THREAD_TAIL_PER_RUN = Rule(
    "thread tail allowance per stitching run",
    200,
    "mm",
    Measure("On the leather build, measure the thread left over at the end of each run."),
)

_ISO_7810 = "https://en.wikipedia.org/wiki/ISO/IEC_7810"

ID1_CARD_WIDTH = Rule("ID-1 bank card width", 85.60, "mm", _ISO_7810)
ID1_CARD_HEIGHT = Rule("ID-1 bank card height", 53.98, "mm", _ISO_7810)
ID1_CARD_THICKNESS = Rule("ID-1 bank card thickness", 0.76, "mm", _ISO_7810)

POCKET_CLEARANCE_WIDTH = Rule(
    "Pocket Clearance across the opening",
    3,
    "mm",
    Measure(
        "Load each Pocket fully and measure the gaps between the stack's sides and the Stitch "
        "Lines, left plus right."
    ),
)
POCKET_CLEARANCE_DEPTH = Rule(
    "Pocket Clearance below the contents",
    2,
    "mm",
    Measure(
        "Load each Pocket and measure from the contents' bottom edge to the bottom Stitch Line."
    ),
)

POCKET_STACK_WIDTH = Rule(
    # The two layers wrap round the stack's sides, so a stack t thick uses t more of the width.
    "Pocket width taken up per mm of content stack thickness",
    1,
    "mm/mm",
    Measure(
        "Measure each Pocket's inside width at the Stitch Lines empty and fully loaded; divide "
        "the difference by the stack's thickness."
    ),
)

_TANDY_THREAD = (
    "https://tandyleather.com/blogs/tandy-blog/"
    "how-to-choose-the-right-thread-and-needle-size-for-hand-sewing-leather"
)

THREAD_FOR_THIN_STACK = Rule(
    "stitched thickness up to which 0.4-0.6 mm thread and size 2-4 harness needles suit",
    2,
    "mm",
    _TANDY_THREAD,
)
THREAD_FOR_MEDIUM_STACK = Rule(
    "stitched thickness up to which 0.6-0.8 mm thread and size 0-2 harness needles suit",
    4,
    "mm",
    _TANDY_THREAD,
)
THREAD_FOR_THICK_STACK = Rule(
    "stitched thickness above which 1.0 mm or heavier thread suits", 4, "mm", _TANDY_THREAD
)

CUT_TIME_PER_PIECE = Rule(
    "cutting time per Piece",
    10,
    "min",
    Measure("Time cutting every Piece and divide by how many there are."),
)
EDGE_FINISH_TIME = Rule(
    "edge finishing time per mm of edge",
    0.05,
    "min/mm",
    Measure("On the leather build, time every edge-finishing step and divide by the edge length."),
)
GLUE_TIME_PER_SEAM = Rule(
    "gluing time per Seam",
    5,
    "min",
    Measure("On the leather build, time the gluing and divide by the number of Seams."),
)
PUNCH_TIME_PER_HOLE = Rule(
    "punching time per stitch hole",
    0.1,
    "min",
    Measure("On the leather build, time the punching and divide by the holes punched."),
)
STITCH_TIME_PER_HOLE = Rule(
    "stitching time per stitch hole",
    0.5,
    "min",
    Measure("On the leather build, time the stitching and divide by the holes stitched."),
)
POCKET_TIME = Rule(
    "fitting time per Pocket (finish its opening, try its contents)",
    5,
    "min",
    Measure("Time finishing each Pocket's opening and trying its contents in it."),
)
TIME_RULES = (
    CUT_TIME_PER_PIECE,
    EDGE_FINISH_TIME,
    GLUE_TIME_PER_SEAM,
    PUNCH_TIME_PER_HOLE,
    STITCH_TIME_PER_HOLE,
    POCKET_TIME,
)
"""Every per-task build time rate the estimate adds up."""

BEGINNER_MAX_LAYERS = Rule(
    "most layers in one Seam for a Beginner",
    2,
    "layers",
    Measure(
        "After the leather build, note the most layers one Seam stitched and whether a first "
        "build could have punched and stitched it."
    ),
)
INTERMEDIATE_MAX_LAYERS = Rule(
    "most layers in one Seam for an Intermediate",
    3,
    "layers",
    Measure(
        "After the leather build, note the most layers one Seam stitched and whether it took "
        "more than a few builds' practice."
    ),
)

HOLE_PER_THREAD = Rule(
    # Thread about 2/3 of the hole (forum ratio), so the hole is 1.5x the thread.
    "hole size per thread diameter",
    1.5,
    "x",
    "https://leatherworker.net/forum/topic/94311-stitching-chisel-selection",
)

THREAD_PASSES_PER_HOLE = Rule(
    # docs/research/01 §3 step 8 [S5]: a saddle stitch crosses two needles through each hole;
    # HOLE_PER_THREAD sizes the hole for that one stitch.
    "thread passes a stitch hole cut for the thread takes (one stitch's two needles)",
    2,
    "passes",
    "https://weaverleathersupply.com/pages/hand-sewing-leather",
)

THREAD_LENGTH_MAX = Rule(
    "longest thread sewn as one length",
    2000,
    "mm",
    Measure(
        "On the leather build, note the longest thread you could draw through every hole of a "
        "run without it fraying, tangling or losing its wax."
    ),
)

BEGINNER_MAX_HOLES = Rule(
    "most holes to stitch for a Beginner",
    150,
    "holes",
    Measure(
        "After the leather build, note the holes stitched and whether a first build could "
        "have kept the stitching even over them."
    ),
)
INTERMEDIATE_MAX_HOLES = Rule(
    "most holes to stitch for an Intermediate",
    400,
    "holes",
    Measure(
        "After the leather build, note the holes stitched and whether it took more than a "
        "few builds' practice to keep them even."
    ),
)
BEGINNER_MAX_MINUTES = Rule(
    "most build time for a Beginner",
    240,
    "min",
    Measure(
        "After the leather build, compare the time it took with the estimate and note "
        "whether a first build could have kept at it."
    ),
)
INTERMEDIATE_MAX_MINUTES = Rule(
    "most build time for an Intermediate",
    480,
    "min",
    Measure(
        "After the leather build, compare the time it took with the estimate and note "
        "whether it needed more than a few builds' practice."
    ),
)
SHAPING_LEVEL = Rule(
    "least level for an Item turned inside out or wet-formed",
    2,
    "(1 Beginner, 2 Intermediate, 3 Advanced)",
    Measure(
        "After the leather build, note whether the turn and the wet-forming went right first time."
    ),
)

BAND_DAMP_REST = Rule(
    "rest after dampening a band before it is sewn and turned",
    20,
    "min",
    Measure(
        "On the leather build, time the rest until the grain is back near its dry colour, and "
        "note whether the band then turned without creasing."
    ),
)
