# The 3D assembly is derived from the Design, rendered by Blender

Every Item's 3D demonstration (Pattern laid out, cut, punched, assembled, stitched, filled) is computed by the engine from the same Design that produces the Pattern, as a scene description, and only *rendered* by Blender run headless. No Item gets a hand-written animation.

## Considered Options

- **Per-Item Blender scripts**: what the first card holder had; fast to make, but every Item needs new code and the render can disagree with the Pattern.
- **Blender MCP in the loop**: needs a running Blender GUI and an agent driving it step by step; not reproducible and not testable in `make check`.

## Consequences

The Design grows a small 3D vocabulary (how a Piece is placed or bent when assembled). The scene is plain data and is tested like the rest of the engine; the rendered video is not byte-stable, so it lives beside `out/`, not in the replay-tested outputs.
