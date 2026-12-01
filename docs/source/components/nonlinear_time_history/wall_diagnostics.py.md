# wall_diagnostics.py — audited E-SFI 3D wall geometry

**Implementation:** [wall_diagnostics.py](../../../../components/nonlinear_time_history/wall_diagnostics.py) → `inspect_wall_geometry`, `write_wall_audit`.

New physical input check: 3D quadrilateral is not sufficient. For OpenSees `E_SFI_MVLEM_3D`, the **i–j bottom edge is wall fiber width** (m) and the **i–l edge rises vertically** (m). The preflight blocks reversed/inclined/misoriented edges before they can be used by `build_complete_model` to allocate macrofiber width. Checks: 4 distinct nodes, finite 3D coordinates, quadrilateral parallelogram closure, positive area, vertical normal, positive thickness, correct i–j / i–l orientation. Actual source tags 110280/112778 are *suspects only*; solver tag mapping is dependent on current frame/shell assembly.

**Test:** [verify_wall_geometry_preflight.py](../../../../tests/verify_wall_geometry_preflight.py) includes valid, duplicate node, NaN thickness, vertical-edge-as-width and upside-down panel cases.

**Scientific basis:** OpenSees [E-SFI-MVLEM-3D](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/E_SFI_MVLEM_3D.html) (Kolozvari, Lopez & Massone, 2023, https://doi.org/10.1016/j.engstruct.2023.116700). The official command uses 4 counterclockwise nodes and per-fiber thicknesses/widths/nDMaterial tags. The added horizontal/vertical screening is an **implementation-specific geometric constraint** for the current strict vertical-panel mesher, not a claim that the published element cannot model other orientations.

[Complete P0 audit and native follow-up](../../../review/01_WALL_GEOMETRY_MATERIALS_FIRST_STEP.md).

## 2026-11-29 — numeric geometry boundary

Require a finite positive geometric tolerance (not a boolean), leaving the default 1e-7 m unchanged. The shared norm helper rejects nonfinite derived lengths, area and closure before publishing a successful panel row. This covers overflow even when coordinates themselves are finite. An invalid panel remains in the strict-JSON diagnostic and blocks the caller; the normal 2 m by 3 m panel retains 6 m². Actual local Linux Python 3.13.5 execution of the complete Git-blob-matched source (7ffc9d479c3d4717dcfa7ccff54077aa01d77580): three new test methods, six red failures before, zero after, 0.002 s each, compilation passed. Existing assembly-dependent tests and full suite require CI; no physical geometry, material, support, load, or solver tolerance was changed. No native solver or GUI acceptance. This is not proof of the cause of X-only wall failure.

## 2026-12-01 — operation-local shared-coordinate conversion

Reuse the exact converted coordinate tuples by string node tag within one immutable assembled mesh audit. Preserve every original per-panel finite/shape check, error message, tolerance, source tag and geometry formula; remove an unused duplicate wall-list allocation. No persistent cache or solver changes. A separate call observes geometry changes.

Executed synthetic benchmark of manually transcribed per-panel processing bodies (including validation and record creation; excluding final report wrapper), CPython 3.13.5, 10,000 quads sharing 10,201 nodes, seven alternating pairs. Median 169.259 ms → 152.680 ms (1.109x); exact panel records on every timed call. Two optimized runs were slower than the original median; timings are variable. Separately measured traced Python peak allocation 8,001,502 → 9,968,568 bytes, excluding prebuilt input and RSS. 120 additional malformed/valid fixture comparisons matched. This modest speed improvement costs memory and is not a native full-workflow benchmark. Added production regression; see agent-edit JSON for raw data. Native first-step failure remains unresolved.
