# Forma Maker Studio v1.5.0 — Verification

## Executed
- Domain/service/native geometry regression: **97 passed** in 52.16 s, exit 0. `tests/test_api.py` excluded because SQLModel is unavailable. Test-only `/tmp/forma-v08-test/sqlmodel.py` aliases SQLModel to Pydantic BaseModel; not included in production archive.
- Final targeted rerun after typed sweep response, backward-compatible history normalization and documentation edits: **28 passed** in 19.06 s, exit 0 (interference/formula/slider, assembly classes, single-body templates, assistant).
- 48 Svelte components compiled individually using the installed Svelte compiler: 0 compiler errors and 0 Svelte warnings. Not a complete SvelteKit build or TypeScript check.
- Python compileall passed. Native CadQuery/OpenCascade tests verified contact vs overlap, exact interference volume, hidden cutters and valid pins in boolean-cut holes. Formula dependency chains and invalid expressions tested. Bounded slider motion, parent translation, independent copies, scene round-trip and LLM structured-operation parity tested. Example sweep returns 0, 0, 0, 500, 1000 mm³ at travel 0, 5, 10, 15, 20 mm. Preview PNG rendered from actual CAD tessellation, not a live web screenshot.

## Not executed / limitations
- SQLModel is not installed and frontend node_modules is unavailable. Full API/database tests (including new `test_template_formula_interference_and_motion`), npm build/check and end-to-end UI are unverified. Use `verify.sh` / `verify-windows.bat` after installing real dependencies. No real LLM provider was connected.
- Static CAD interference is restricted to visible non-reference solid bodies, with bounded exact calculations and explicit incomplete status. Not a minimum-gap, electronic/mechanical cross-domain, structural or manufacturing check. Intentional overlap generates advisory warnings; no export blockade was added.
- Slider sweep uses discrete samples, not continuous collision detection. Relative translation only, no rotation/gear/iris dynamics. Derived formulas target already exposed numeric parameters; no general constraint solver, nested class inheritance or cross-instance expressions.
