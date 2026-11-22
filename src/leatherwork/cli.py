"""CLI: `leatherwork check|render|scene|schema`. The one seam tests and skill/MCP wrappers use.

Exit codes: 0 success, 1 a blocking Check failed, 2 the Design is invalid (or bad usage).
"""

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from leatherwork.checks import CheckResult, blocking_failures, run_checks
from leatherwork.design import DesignError, design_json_schema, load_design
from leatherwork.renderers.build_sheet import render_build_sheet
from leatherwork.renderers.pattern import render_pattern
from leatherwork.scene import SceneError, build_scene, scene_json_schema

EXIT_CHECK_FAILED = 1
EXIT_INVALID_DESIGN = 2


def _format_report(results: list[CheckResult]) -> str:
    lines: list[str] = []
    for r in results:
        status = "PASS" if r.passed else ("FAIL" if r.blocking else "WARN")
        kind = "blocking" if r.blocking else "warning"
        lines.append(f"{status} [{kind}] {r.check}: {r.message}")
    return "\n".join(lines)


def _report_json(results: list[CheckResult]) -> str:
    report = {
        "passed": not blocking_failures(results),
        "results": [asdict(r) for r in results],
    }
    return json.dumps(report, indent=2)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="leatherwork")
    commands = parser.add_subparsers(dest="command", required=True)

    check = commands.add_parser("check", help="run every Check on a Design")
    check.add_argument("design", type=Path)
    check.add_argument("--json", action="store_true", help="machine-readable report")

    render = commands.add_parser("render", help="render a Design's Pattern and Build Sheet")
    render.add_argument("design", type=Path)
    render.add_argument("-o", "--output", type=Path, required=True, help="output directory")

    scene = commands.add_parser(
        "scene",
        help="write a Design's 3D assembly as JSON (pieces, poses, threads, contents)",
        description="Write the Item's assembly, derived from its Design, as JSON. "
        "Run with --schema for the JSON Schema of the output.",
    )
    scene.add_argument("design", type=Path, nargs="?")
    scene.add_argument("-o", "--output", type=Path, help="scene JSON file to write")
    scene.add_argument("--schema", action="store_true", help="print the scene JSON Schema")

    commands.add_parser("schema", help="print the Design JSON Schema")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)

    if args.command == "schema":
        print(json.dumps(design_json_schema(), indent=2))
        return 0
    if args.command == "scene":
        if args.schema:
            print(json.dumps(scene_json_schema(), indent=2))
            return 0
        if args.design is None or args.output is None:
            parser.error("scene needs a Design and -o OUTPUT, or --schema")

    try:
        design = load_design(args.design)
    except DesignError as exc:
        print(f"Invalid Design {args.design}:", file=sys.stderr)
        for error in exc.errors:
            print(f"  {error}", file=sys.stderr)
        return EXIT_INVALID_DESIGN

    if args.command == "scene":
        try:
            scene = build_scene(design)
        except SceneError as exc:
            print(f"Cannot build the scene for {args.design}: {exc}", file=sys.stderr)
            return EXIT_INVALID_DESIGN
        output_file: Path = args.output
        output_file.write_text(scene.model_dump_json(indent=2) + "\n")
        return 0

    pattern = render_pattern(design)
    results = run_checks(pattern)
    failed = bool(blocking_failures(results))

    if args.command == "check":
        print(_report_json(results) if args.json else _format_report(results))
        return EXIT_CHECK_FAILED if failed else 0

    if failed:
        print("Refusing to render: blocking Checks failed.", file=sys.stderr)
        print(_format_report(results), file=sys.stderr)
        return EXIT_CHECK_FAILED
    output: Path = args.output
    output.mkdir(parents=True, exist_ok=True)
    (output / "pattern.svg").write_text(pattern.svg)
    for paper, pdf in pattern.pdfs.items():
        (output / f"pattern-{paper.name.lower()}.pdf").write_bytes(pdf.data)
    (output / "build-sheet.md").write_text(render_build_sheet(design))
    return 0


if __name__ == "__main__":
    sys.exit(main())
