"""Tolerances for comparing derived geometry, in one place so every comparison agrees."""

LENGTH_MM = 0.001
"""Patterns are written to 0.001 mm, so lengths closer than this are the same on paper."""

ANGLE_RAD = 1e-9
"""Directions closer than this are treated as parallel."""

PRINTED_SQUARE_MM = 0.005
"""A printed test square passes when it measures 25.00 mm to two decimals."""

SMOOTH_RAD = 1e-4
"""Segments of one edge meet smoothly when their directions differ by less than this: a tangent
join written to 0.001 mm on a 10 mm radius is still within it."""

MEET_MM = 0.01
"""Edges meet when they are closer than this: ten times the printing resolution, so coordinates
rounded to 0.001 mm still meet, and well above the error of edges bent from 1 mm samples."""
