"""Tolerances for comparing derived geometry, in one place so every comparison agrees."""

LENGTH_MM = 0.001
"""Patterns are written to 0.001 mm, so lengths closer than this are the same on paper."""

ANGLE_RAD = 1e-9
"""Directions closer than this are treated as parallel."""

PRINTED_SQUARE_MM = 0.005
"""A printed test square passes when it measures 25.00 mm to two decimals."""
