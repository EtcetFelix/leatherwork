"""Checks: rules a Pattern is tested against. Blocking Checks stop rendering; warnings only report.

To add a Check, write a function `Design -> list[CheckResult]` and append it to CHECKS.
"""

from collections.abc import Callable
from dataclasses import dataclass

from leatherwork.design import Design
from leatherwork.geometry import is_closed


@dataclass(frozen=True)
class CheckResult:
    check: str
    blocking: bool
    passed: bool
    message: str


def closed_outline(design: Design) -> list[CheckResult]:
    results: list[CheckResult] = []
    for piece in design.pieces:
        outline = piece.outline
        if is_closed(outline):
            message = f"Piece '{piece.name}' outline is closed"
        else:
            message = (
                f"Piece '{piece.name}' outline ends at {outline.segments[-1].to}, "
                f"not at its start {outline.start}; add a final segment back to the start"
            )
        results.append(CheckResult("closed-outline", True, is_closed(outline), message))
    return results


CHECKS: tuple[Callable[[Design], list[CheckResult]], ...] = (closed_outline,)


def run_checks(design: Design) -> list[CheckResult]:
    return [result for check in CHECKS for result in check(design)]


def blocking_failures(results: list[CheckResult]) -> list[CheckResult]:
    return [r for r in results if r.blocking and not r.passed]
