"""Leather rules: every number the engine applies to leather, with where it came from.

To add a rule, define a `Rule` here with its value and unit, and either a `source` URL from
docs/research or `source=None`, which marks it a Provisional Value. Whatever applies a rule
records it (see `renderers.build_sheet`), so the Build Sheet can cite or flag it.
"""

import math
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
    "stitch hole spacing allowed off the Pitch, and between the sides of a Seam",
    3,
    "%",
    None,
)

SEAM_STRAIN_MAX = Rule(
    # docs/research/05 R8 and ADR 0004: the strain (2 pi e / P) a curved Seam's sides carry.
    "stitch hole spacing allowed off the Pitch on each side of a butt Seam",
    5,
    "%",
    None,
)

BACKING_STRIP_WIDTH = Rule(
    "backing strip width behind a butt Seam",
    12.7,
    "mm",
    "https://www.leatherworker.net/BeaverslayerHat.pdf",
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
    BACKING_STRIP_WIDTH.source,
)

SWEATBAND_WIDTH = Rule("sweatband width", 44, "mm", None)

SWEATBAND_WEIGHT = Rule(
    # docs/research/05 §3.3 sizes a head opening for a 1.2 mm sweatband, 3 oz nominal.
    "sweatband leather weight",
    3,
    "oz",
    None,
)

HAT_SIZE = Rule(
    # docs/research/05 R1: US size = head circumference in cm / 8.
    "head circumference per US hat size",
    8,
    "cm",
    "https://en.wikipedia.org/wiki/Hat_size",
)

FIT_EASE = Rule("ease between the head and the sweatband", 0, "mm", None)

HEAD_OPENING_PER_INSET = Rule(
    # docs/research/05 R2: the opening is the head's outline moved out to the middle of the
    # band's thickness, and a loop moved out by e is 2 pi e longer.
    "head opening perimeter per mm from the head out to the middle of the band (2 pi)",
    2 * math.pi,
    "mm/mm",
    None,
)

HEAD_OPENING_TOLERANCE = Rule(
    "head opening allowed off the perimeter, length and width the head needs", 1, "mm", None
)

REGULAR_OVAL = Rule(
    # docs/research/05 R3, from secondhand hatters' grades: the head shape when none is stated.
    "head length over width for a regular oval",
    35,
    "mm",
    None,
)

# docs/research/05 R14, from secondhand retail listings: outside these a Check warns.
CROWN_HEIGHT_MIN = Rule("crown height, least usual", 95, "mm", None)
CROWN_HEIGHT_MAX = Rule("crown height, most usual", 127, "mm", None)
BRIM_WIDTH_MIN = Rule("brim width, least usual", 64, "mm", None)
BRIM_WIDTH_MAX = Rule("brim width, most usual", 100, "mm", None)

BRIM_CURL = Rule("brim rim lift when wet-formed (0: formed flat)", 0, "mm", None)

BRIM_DRYING_DAYS = Rule("brim drying time after wet-forming", 3, "days", None)

SWEATBAND_TRIM = Rule("sweatband extra length, trimmed off at fitting", 20, "mm", None)

BASEBALL_THREAD = Rule(
    "baseball-stitch thread per stitch, in lengths of 4 Stitch Line offsets + 1 Pitch "
    "(each of 2 threads crosses the join and passes through the leather to the next hole)",
    2,
    "x",
    None,
)

THREAD_TAIL_PER_RUN = Rule(
    "thread tail allowance per stitching run",
    200,
    "mm",
    None,
)

_ISO_7810 = "https://en.wikipedia.org/wiki/ISO/IEC_7810"

ID1_CARD_WIDTH = Rule("ID-1 bank card width", 85.60, "mm", _ISO_7810)
ID1_CARD_HEIGHT = Rule("ID-1 bank card height", 53.98, "mm", _ISO_7810)
ID1_CARD_THICKNESS = Rule("ID-1 bank card thickness", 0.76, "mm", _ISO_7810)

POCKET_CLEARANCE_WIDTH = Rule("Pocket Clearance across the opening", 3, "mm", None)
POCKET_CLEARANCE_DEPTH = Rule("Pocket Clearance below the contents", 2, "mm", None)

POCKET_STACK_WIDTH = Rule(
    # The two layers wrap round the stack's sides, so a stack t thick uses t more of the width.
    "Pocket width taken up per mm of content stack thickness",
    1,
    "mm/mm",
    None,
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

CUT_TIME_PER_PIECE = Rule("cutting time per Piece", 10, "min", None)
EDGE_FINISH_TIME = Rule("edge finishing time per mm of edge", 0.05, "min/mm", None)
GLUE_TIME_PER_SEAM = Rule("gluing time per Seam", 5, "min", None)
PUNCH_TIME_PER_HOLE = Rule("punching time per stitch hole", 0.1, "min", None)
STITCH_TIME_PER_HOLE = Rule("stitching time per stitch hole", 0.5, "min", None)
POCKET_TIME = Rule("fitting time per Pocket (finish its opening, try its contents)", 5, "min", None)
TIME_RULES = (
    CUT_TIME_PER_PIECE,
    EDGE_FINISH_TIME,
    GLUE_TIME_PER_SEAM,
    PUNCH_TIME_PER_HOLE,
    STITCH_TIME_PER_HOLE,
    POCKET_TIME,
)
"""Every per-task build time rate the estimate adds up."""

BEGINNER_MAX_LAYERS = Rule("most layers in one Seam for a Beginner", 2, "layers", None)
INTERMEDIATE_MAX_LAYERS = Rule("most layers in one Seam for an Intermediate", 3, "layers", None)

HOLE_PER_THREAD = Rule(
    # Thread about 2/3 of the hole (forum ratio), so the hole is 1.5x the thread.
    "hole size per thread diameter",
    1.5,
    "x",
    "https://leatherworker.net/forum/topic/94311-stitching-chisel-selection",
)
