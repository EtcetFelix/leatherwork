# The agent writes Designs; one shared engine renders and checks them

The agent's creative output is a declarative Design file, not code. A single shared engine turns any Design into a Pattern and Build Sheet and enforces the leather rules (stitch offsets, hole counts on Seams, clearances).

## Considered Options

- **Bespoke code per Item** (Design2GarmentCode-style): most freedom, but nothing is reused, leather rules get re-derived each time, and "same output" between a session and the packaged skill has no stable definition.
- **Fixed per-Item-type generators with parameters**: easy to check, but the agent stops being the designer and every new Item type needs hand-written code.

## Consequences

A new Item type should need a new Design, not new engine code. When a Design can't be expressed, the engine's vocabulary grows deliberately, never through per-Item special cases.
