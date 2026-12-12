# 0033. Per-domain tool modules

- Status: Accepted
- Date: 2026-12-08
- Implemented: Yes
- Commits: [2ca4e23](https://github.com/vanessadp17/blender-lab-mcp/commit/2ca4e23a9ee5e7189259e1871d708bb6428b9221), [73b298a](https://github.com/vanessadp17/blender-lab-mcp/commit/73b298a14be26d628533383fe349c9f65455040e), [ba66ac3](https://github.com/vanessadp17/blender-lab-mcp/commit/ba66ac3c81b14ace94909fbe56a87863aa758fbf), [3056753](https://github.com/vanessadp17/blender-lab-mcp/commit/3056753e817f337a504795567bda11ccaf4cef50), [81f2062](https://github.com/vanessadp17/blender-lab-mcp/commit/81f2062eee6bc4ee86e80d19a44cd53a2f3fda8f), [55aed9f](https://github.com/vanessadp17/blender-lab-mcp/commit/55aed9f8f886dbfb5c798b684fd6507a856005d1), [a7f6b1a](https://github.com/vanessadp17/blender-lab-mcp/commit/a7f6b1a6fe815666d706908a904dd00285751995)

## Context

Every MCP tool, its helpers and the whole server instructions text lived in `src/blender_lab/mcp_server.py`, and every tool test in `tests/unit/test_mcp_server.py`. Any two features that add or change a tool edited the same two files, so parallel work ended in conflicts.

## Decision

Each domain has its own module under `src/blender_lab/tools/`: basic, objects, camera, profiles and render. A module owns its tools in a `register` function that takes only what those tools need, and its paragraph of the instructions in an `INSTRUCTIONS` constant. Validation shared by several domains, the millimetre and pixel field types and the readback check, lives in `tools/__init__.py`, so domain modules do not import each other. `create_server` in `mcp_server.py` only builds the server, joins the instruction paragraphs in a fixed order and calls each `register` in a fixed order. Unit tests mirror the modules as `tests/unit/test_tools_<domain>.py`. The Ruff argument-count exemption from 0029 applies to `tools/**`, where the arguments are the tool contract. Tool names, order, schemas and the instructions text did not change in the move.

## Consequences

A feature touches its own domain module and test file; a new domain is one module plus two lines in `create_server`. The order of the instruction paragraphs is set in one place, apart from the registration order.
