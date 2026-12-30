# Forma Maker Studio v1.4 — Verification

- Domain/CAD tests: pytest reported **77 passed in 33.38s** (API integration test excluded). The runner hung on teardown after emitting the summary; execution was terminated by the outer timeout, so this is not a clean process exit. SQLModel was replaced only in the isolated test environment with Pydantic BaseModel; no replacement ships in production.
- Focused mechanical tests: **10 passed in 23.67s**, including 28 independent iris solids, group regeneration, two PCB carriers on separate Z levels, automatic joints and split.
- Svelte: 43 components compiled individually with zero compiler errors or warnings. Full SvelteKit build and TypeScript application check not verified.
- CAD: actual CadQuery/OpenCascade generated all included STL examples, including 28 iris components. All are geometry examples, not motion/strength/electrical certification.
- Database/HTTP integration with SQLModel/SQLite, external LLM provider calls, browser end-to-end operation, physical print/assembly and kinematics are not verified.

The stacked example uses synthetic components and confirmed synthetic terminal metadata. It generated a 47.05 x 37.4 x 27.75 mm enclosure, two levels and a 55 mm geometric cable path with no unresolved link or layout error reported.

Iris: exact B-rep solids except sampled polygon curves. The drive slots follow a prescribed pin path; no kinematic or full assembly collision solver is implemented. Dimensions of moving parts, fit, hardware, printability and actual aperture travel must be verified.
