# Brace-sensitivity test provenance, 2026-12-11

- Editor: OpenAI Codex desktop. Exact model identifier unknown.
- Base: `712475f49c3daf25e9f63312a87bcc11f2220d13` on `main`.
- The test now checks the nominal 345 MPa implied by the ETABS Fe345 assignment, the absence of a verified yield value, and the distinction between the nominal grade and the expected-strength convention. The saved section-assignment audit is the source for the designation.
- Reproduced the old assertion on the base commit. All 10 material-sensitivity tests passed with both pytest and the direct unittest entry point after the change.
- Scope: assertion only. The project's 32 supports, 44 wall mesh points, 1D + 1L gravity benchmark and NBC 105:2025 Table 5-1 seismic weight retain their existing definitions. Native structural analysis was outside this edit.
