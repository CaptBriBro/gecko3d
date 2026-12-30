# Forma Maker Studio v2.18.0-dev.5 — export integrity

Base: dev.4 recovered and ZIP verified. This increment is a targeted review and hardening, not the complete CAD/sketch roadmap.

## Changes
- Canonical `is_stale` shared by spatial preview and CAD export. Project-aware STL/STEP and low-level `export_step` check snapshot equality, dependency fingerprint and managed case hashes before constructing geometry. Stale state blocks all CAD export when project context is supplied, even independent parts (conservative choice).
- Newly regenerated managed case objects carry `spatial_managed_case`; no-context export or missing plan rejected. Existing projects are not automatically rewritten. The old object-only API remains compatible, but cannot detect stale unmarked legacy geometry. Not an authentication boundary; direct CadQuery exports and deliberately stripped metadata are outside the guard.
- GUI sends full project with export request; typed client/DTO updated. Rejected exports do not regenerate or modify the project. Manual edits to managed cases remain protected against regeneration.

## Verified
`PYTHONPATH=/tmp/forma218shim:. pytest -q tests/test_spatial_export.py tests/test_spatial_dependencies.py tests/test_cad.py tests/test_enclosure.py tests/test_sketch_update.py tests/test_sketch_constraints.py tests/test_advanced_cad.py` — **78 passed in 17.58s** (7 new test cases). Real CadQuery 2.8/OpenCascade, SQLModel replaced by external Pydantic shim only in test environment. Includes old v2.17 JSON, both formats, stale and fresh snapshots, regenerated case, invalid context, manual edits, corrupted hashes. No complete API/database/browser tests. TypeScript check attempted but did not complete within execution limit; dev.4 check does not certify dev.5. No full regression or physical tests.

## Remaining risks
Full solver for arcs/tangency, independent entity constraints and persistent topology, general patterns, safe Python execution, actual SQLModel persistence, reproducible install, SvelteKit build and E2E tests remain open. Do not expose local Python console publicly. Next: finish CAD sketch entities and then OOP engine, subject to regression. No new SAL percentages inferred.
