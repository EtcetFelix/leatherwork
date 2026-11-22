# 01: Scene export for flat Items

**What to build:** `leatherwork scene <design.yaml> -o scene.json` describes the Item's assembly as data, derived only from the Design: each Piece's outline, holes, thickness and colour; its place on the hide (same layout as the Pattern); its assembled pose at its Layer Order height with room for Pocket contents; each stitching run as a 3D thread path; contents (cards) with their final pose. Flat, stacked Items only (both card holders).

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] JSON schema documented in the command's help or a `--schema` flag
- [ ] Property tests through the CLI: no two layers' height ranges overlap; every hole maps to a point on its Piece's top/bottom surface; hide positions match the Pattern SVG piece positions
- [ ] Thread path visits each run's holes in run order, shared holes once
- [ ] Both card holders export; output deterministic
