# Forma Maker Studio v1.4.1 — verification

## Executed

- Python syntax compilation of `backend/forma`.
- 83 pytest tests passed, process exit code 0 (37.84 s). This includes 6 new template tests and existing isolated geometry/domain/service tests. Command: `PYTHONPATH=/tmp/forma-v08-test:$PWD PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 OMP_NUM_THREADS=1 timeout 100 python -m pytest -q --ignore=tests/test_api.py` from `backend/`. A **test-only external shim** exposed Pydantic BaseModel as SQLModel for non-table models; it is not included in the release and is not equivalent to testing SQLModel persistence. OpenCascade/CadQuery, Shapely, PyMuPDF and the Python subprocess were real. The earlier pytest shutdown hang did not recur with this invocation; root cause not established.
- Compiled 44 Svelte components individually using the available Svelte compiler: 0 errors, 0 compiler warnings. This is not a TypeScript or complete SvelteKit build.
- Isolated FastAPI TestClient with injected TemplateService: define/instantiate succeeded, invalid negative width rejected with HTTP 400. Full production composition root and DB not exercised.
- Executed `examples/class-demo/create_instances.py` through `CadService.script` in a subprocess. Actual geometry measurements and valid STEP outputs in `examples/class-demo/geometry-report.json`. Original: 40 × 24 × 3, 3.2 mm holes; A: 55 × 24 × 3, 4 mm holes; B: 50 × 24 × 5, 4 mm holes. All three are valid B-rep solids. Definition defaults unchanged.
- Tested persisted JSON roundtrip, portable definition import, feature ID binding after reorder, multiple fields bound to one parameter, Python class identity and reloading, copy independence, invalid values and external dependency rejection, generator member snapshot, and exact parity with deterministic structured LLM patch engine. No real LLM provider was called.

## Blocked / pending

- SQLModel installation failed (no available distribution through configured package source); npm installation failed with DNS EAI_AGAIN. No complete SvelteKit typecheck/build, integrated browser, or actual SQLModel persistence test was performed.
- Added `test_template_endpoint_roundtrip_and_persistence` to the actual SQLModel API test suite; it is pending execution with installed dependencies. Local scripts and CI workflow run complete real dependency verification, without substitution. The CI workflow itself was not run in this environment.
- Local-only trusted Python execution; not safe for multiuser deployment. Classes cover independent solid snapshots, not whole assemblies with cross-body dependencies; no live inheritance or formula solver.
