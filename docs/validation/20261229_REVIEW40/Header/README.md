# U55R39 coupling hinge input | M5 thesis model

**Hold dynamic dispatch.** The isolated engine maps 100 unplated M45 headers to unique openings with 600 mm width, 1,500 mm depth and 2,000 mm clear span. It selects Fe550 for this study. The dedicated elastic shear file was missing at inspection. The ordinary elastic MRSM, gravity and modal outputs do not provide that file.

## Dedicated demand

For an independently authorized future analysis, use `components.model.lintel_demand_opensees.run_lintel_demand` from the isolated Engine on the exact case. Its spectrum inputs are TBI_ULS.json. Use TBI, both axes, physical 32 supports, distributed source mass, seismic-source gravity profile and the same beam axial policy as the isolated model. Preserve the U55R39 assembly and damper-host omissions. A 96-mode request is a starting point. Verify at least 90% mass in both directions before use. The routine removes all gravity patterns and combines signed modal shears by CQC. Its dedicated elastic proxy excludes base-shear rescaling, gravity shear, accidental eccentricity and P-Delta.

Keep the solved receipt under the isolated case in `07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/Coupling_Beam_Demand/ULS_TBI_80165bc0a07c_2b8f7e36b877.json` for the inspected hashes only. The name changes when the model or config changes. Preserve the raw elastic result separately from any transformed scalar strength file. The receipt does not record every environment switch, so retain the isolated execution manifest and engine hashes.

## Solver-free checks

Run from the repository root using the thesis Python environment. These checks do not import OpenSees, dispatch work or write analysis files.

```
python -B ../outputs/Study40/Header/test_header.py ../outputs
python -B ../outputs/Study40/Header/header.py --engine ../outputs/Study39/U55/Engine --case ../outputs/Study39/U55/Cases/M5
```

The second command returns 2 for missing demand or design. With a matched 49-combination design, supply `--design PATH` and, if already available, `--strength PATH` for the exact native transformed receipt comparison. A missing or rejected scalar check keeps the case on hold. The optional `--archive` mode is restricted to historical Depth650_4000 data.

In a dedicated worker process, the callable `header.cached_only(case, limit_state, site)` can replace the isolated module's `damped_outrigger.coupling_demand` lookup. It only returns the validated existing path. The native lookup otherwise attempts a 40-mode solve if it misses the cache. Check the matched design separately before any future dispatch. The native U55R39 branch may automatically run design if no schedule exists. This adapter does not adjust design creation, frame assignments or wall boundaries.

## Scalar check and scope

The archived M5 Gorkha XY design recreated its existing transformed JSON for all 100 headers. Ten negative controls were rejected, including cross-model reuse, strength presented as demand, insufficient mass and a modified scalar. See Check.json.

The scalar input is 1.74 Asd fy sin θ / 1,000 kN with Asd in mm² for one diagonal. Runtime Vn equals that input divided by 0.87. The independent recalculation uses each assigned angle and bar area. The inspected baseline uses TBI stiffness, 20 times initial hinge stiffness relative to the elastic beam and TESTED pinching mapped to Pinching4. The historic Vn range was 1,475.357–5,100.571 kN. Neither these strengths nor the Fe500 trial geometries are assigned to U55R39 by this check.

The runtime's default 33° is used to back-calculate a nominal area and cancels in the scalar strength. Treat that angle and the check stress derived from strength as internal proxy quantities. They cannot replace the assigned bars or the earthquake-induced stress history. This verifies numerical consistency only.

## M5 dedicated execution gate

Run `python -B ../outputs/Study40/Header/proxy96.py` from the repository root for a read-only check. It requires the sibling outputs tree, an unchanged isolated U55R39 engine, the M5 case, two pause markers and the verified modal baseline. READY permits consideration of this proxy alone. A hold exits with code 2. A verified existing receipt is summarized without recomputation. Only the explicit `--run-m5-tbi96` switch can launch the dedicated proxy. It requires Windows, OpenSeesPy, psutil and threadpoolctl. Use no concurrent isolated elastic job during execution. It changes only its own process priority, affinity, thread settings and environment. Before a solve, three probes spaced 15 s apart require at least 4.25 GiB available RAM, 5 GiB free commit and 18 GiB available disk. A shared elastic lock protects its work. It verifies the candidate before creating the isolated cache entry exclusively. No time history, design or queue operation is included.

`test_proxy96.py` mocks the headless stage calls and checks the existing baseline. ModeRouting.json records 96 modes for the ULS modal and MRSM CLI calls and the ULS combinations command. The underlying stage functions have different defaults. Always inspect the actual result. The M5 modal result contains 96 modes. Summing the reported individual contributions gives 94.313% X and 93.673% Y. The first 90% crossings occur at modes 8 and 9. The highest frequency is 7.2244 Hz. Eight deliberately invalid inputs were rejected.

The baseline and dedicated proxy share the M5 model, physical support count, source mass and ULS site parameters. The elastic assembly uses the cracked-wall setting and equivalent concrete beside the plate plus distinct elastic plate elements. The generic shell label alone does not establish the wall section. The dedicated proxy still has to demonstrate its own modal mass coverage. It is an unloaded scalar input, with no ESM combinations and no §7.5 MRSM scaling. Use the independent case outputs for those demands. Neither a 96-mode request nor a valid dedicated file establishes design acceptance.
