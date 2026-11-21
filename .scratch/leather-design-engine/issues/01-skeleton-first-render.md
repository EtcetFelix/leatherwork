# 01: Skeleton and first end-to-end render

**What to build:** A strict Python project where an agent can write a minimal Design (one rectangular Piece) and run `leatherwork check` and `leatherwork render` on it, getting a true-scale SVG in millimetres with the outline on the CUT layer. `leatherwork schema` prints the Design JSON Schema. This is the tracer bullet every later ticket extends.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] uv-managed project with ruff, pyright strict, pytest + hypothesis; one `make check` runs all of them
- [ ] Pre-commit hook runs `make check`
- [ ] A YAML Design with one rectangular Piece loads; invalid Designs fail with errors naming the field
- [ ] `leatherwork schema` emits the JSON Schema for the Design format
- [ ] `leatherwork check` runs the closed-outline Check and reports results as text and machine-readable output
- [ ] `leatherwork render` writes an SVG whose Piece dimensions, parsed back, equal the Design's in mm
- [ ] `render` refuses to write a Pattern when a blocking Check fails
- [ ] Rendering the same Design twice produces byte-identical output (property test)
- [ ] All tests go through the CLI seam
