# 01: Skeleton and first end-to-end render

**What to build:** A strict Python project where an agent can write a minimal Design (one rectangular Piece) and run `leatherwork check` and `leatherwork render` on it, getting a true-scale SVG in millimetres with the outline on the CUT layer. `leatherwork schema` prints the Design JSON Schema. This is the tracer bullet every later ticket extends.

**Blocked by:** None (can start immediately)

**Status:** resolved

- [x] uv-managed project with ruff, pyright strict, pytest + hypothesis; one `make check` runs all of them
- [x] Pre-commit hook runs `make check`
- [x] A YAML Design with one rectangular Piece loads; invalid Designs fail with errors naming the field
- [x] `leatherwork schema` emits the JSON Schema for the Design format
- [x] `leatherwork check` runs the closed-outline Check and reports results as text and machine-readable output
- [x] `leatherwork render` writes an SVG whose Piece dimensions, parsed back, equal the Design's in mm
- [x] `render` refuses to write a Pattern when a blocking Check fails
- [x] Rendering the same Design twice produces byte-identical output (property test)
- [x] All tests go through the CLI seam
