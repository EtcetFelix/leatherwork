# 03: Material, Rules and Build Sheet v1

**What to build:** An agent sets material (tannage, weight in oz, temper) on the Item with optional per-Piece overrides, and the engine converts weight to thickness. Leather rules live in one place, each recording its value and where it came from, or flagged as a Provisional Value. `render` writes a first Build Sheet listing materials with approximate leather area, flagging every Provisional Value used.

**Blocked by:** 01 (Skeleton and first end-to-end render)

**Status:** ready-for-agent

- [ ] Item-level material with per-Piece override; Pieces without an override inherit the Item's
- [ ] Weight in oz converts to thickness in mm per the research reference (1 oz ≈ 0.4 mm, nominal)
- [ ] Each rule carries its value and either a source or a Provisional Value flag
- [ ] Build Sheet lists leather by tannage, weight and approximate area
- [ ] Build Sheet flags every Provisional Value the Design used
