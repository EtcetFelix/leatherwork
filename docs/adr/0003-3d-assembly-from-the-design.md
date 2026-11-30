# The 3D assembly is derived from the Design, rendered by Blender

Every Item's 3D demonstration (Pattern laid out, cut, punched, assembled, stitched, filled) is computed by the engine from the same Design that produces the Pattern, as a scene description, and only *rendered* by Blender run headless. No Item gets a hand-written animation.

## Considered Options

- **Per-Item Blender scripts**: what the first card holder had; fast to make, but every Item needs new code and the render can disagree with the Pattern.
- **Blender MCP in the loop**: needs a running Blender GUI and an agent driving it step by step; not reproducible and not testable in `make check`.

## Consequences

The Design grows a small 3D vocabulary (how a Piece is placed or bent when assembled). The scene is plain data and is tested like the rest of the engine; the rendered video is not byte-stable, so it lives beside `out/`, not in the replay-tested outputs.

## The scene shows the Build Sheet's build

The scene's `steps` come from the Build Sheet's own construction steps (`leatherwork.construction`). Each step that adds leather or moves Pieces into place carries a typed act (`Step.shows`), and the scene turns every act into shapes under that step's number and title. So the animation cannot show a build the Build Sheet does not describe, and a new kind of step does not type-check until the scene can show it. Leather the Pattern does not draw (backing strips, a sweatband) reaches the scene the same way, as `supplies`.

Blender only plays the steps: it carries Pieces in from the hide, moves them through the moments the scene gives, shows supplies and draws thread. Motion is geometric, not simulated, but it is possible motion: a Wrapped Piece rolls round as two flat ends carrying on from a bent middle, and turns inside out along a crease that travels up it, keeping every length at every moment, held clear of the Piece it will stand in until it is stood there. A shape the scene has no geometry for is refused, not approximated: a wet-formed brim is drawn flat only because the Build Sheet forms it flat.

A flat Item is laid as drawn: every Piece keeps the Design frame and lies flat at its Layer Order height, so a lapped, turned or sandwiched join is drawn where it lies (ADR 0007). The one part of a flat Piece that moves on its own is a fold-over Allowance, a strip of the Piece beyond its fold given in the Piece's own frame, which turns under it as one rigid strip per ruling.

Cutting and punching stay fixed opening phases. A stacked Item is therefore punched on screen before it is glued, where its Build Sheet punches through the glued layers.
