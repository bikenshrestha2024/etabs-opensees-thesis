# story_mass_operator.py — optional story-master dynamic mass

**Active source:** [components/model/story_mass_operator.py](../../../../components/model/story_mass_operator.py); **physical-model owner:** [components/model/assembly.py](../../../../components/model/assembly.py); **tests:** [floor mass contract tests](../../../../tests/test_story_mass_operator_and_module_node_cases.py).

## Why this module exists

NBC 105:2025 §5.2 Table 5-1 defines directional seismic weight by floor tributaries (DL plus applicable participating live-load fractions); §5.1.1 Rayleigh uses the floor-level Wi, Fi and elastic COM displacement. A 25-row story-weight ledger is NOT evidence that the separate OpenSees solver operator is actually story-master lumped. The previous solver called `ops.mass(n,m,m,m,0,0,0)` for all source nodes, including intermediate walls. The uploaded 2026-11-22 model has 1571 active nodes and 13841.212 kN of source seismic weight between the diaphragm elevations (4.862% of the 284691.556-kN horizontal active seismic mass).

## Policies (shared model-builder switch)

- `SOURCE_DISTRIBUTED` — default, preserves distributed seismic node mass (except suppressing newly exposed artificial horizontal mass on mesh-only base points originally source-XY-restrained). Original vertical mass is preserved.
- `STORY_LUMPED_NBC` — explicit opt-in changing the solver's dynamic mass. `story_lumped_mass_plan` distributes each **source-active, non-XY-restraint** nodal mass between floor midpoint tributaries according to §5.2, checks each source floor's mass centroid aligns within 1 mm of the diaphragm master, and computes its polar `Jz=Σm((x−xmaster)^2+(y−ymaster)^2)`. It then assigns `Mx=My=sum m` and `Rz=Jz` at the respective rigid floor master. Source vertical mass remains at its original nodes. This changes the kinetic energy and modal frequencies compared with distributed walls; independent ETABS/OpenSees modal and mode-shape validation is REQUIRED.
- All mass policies retain full gravity-comparison load vs seismic preload/weight isolation. Source floor weights are required to match the assembled `NBC105_ESM_Story_Weights_Assembled_V118.csv` story-by-story within 0.01 kN for condensed cases; no missing data or mismatch may be silently accepted.

**Caution:** Translational centroid agreement and conserved polar inertia in a lumped diaphragm are necessary bookkeeping, not sufficient evidence of unchanged dynamic response, vertical mode shapes, physical wall constraints, seismic drift or natural periods. In particular, the intended 32 foundations + 44 shear-wall mesh points require correct native wall auto-edge/MPC load transfer, and full building ETABS equivalence remains NOT_VERIFIED. Do not report Rayleigh periods of the previous 76-restraint gross-shell model for a new mass policy without actual reanalysis.


### ETABS assembled mass reference comparison

`compare_etabs_story_mass` uses the canonical input story mass plan and verified Assembled Joint Masses rows in kg, ton-m² and metres. The current one-horizontal-mass-record-per-StoryN export convention is required. Base is excluded; matching master coordinates, complete floor coverage, and finite nonnegative values are checked. UX/UY and polar inertia residuals are separately reported. No solver mass is overwritten and native mass-matrix equivalence remains unverified.


### Original-object mass reference reconstruction

`compare_etabs_object_lumped_mass` is diagnostic only. Replays the refined nodal mass ledger using the existing NBC gravity constant and configured pattern factors. Validates original point identities, coordinates and frame/quad connectivity. Reallocates each original object's weighted source load equally among its original endpoints/corners, separates base mass and uses the existing ETABS linear-split reference convention. An explicitly chosen reference gravity is separate from the project constant. Reports floor UX/UY mass, polar inertia and the reconstructed 3x3 in-plane reference matrix including translation-rotation coupling. Equal sharing is an inferred source convention, not a replacement for solver mass or first-moment-preserving load transfer. No native mass-matrix equivalence, EDB identity or code approval is implied.

## 2026-11-30 — finite, unique and conserved floor-mass plan
The existing mass operator and both input reference comparisons share a detached validated diaphragm view. Distinct positive integer master/storey identities and finite master coordinates are required before aggregation. The optional condensed plan also rejects boolean/nonfinite source quantities, overflowed mass moments/inertia and nonconserved horizontal totals. This prevents a duplicate master dictionary key from silently losing a floor's mass. No source-distributed default, allocation formula, geometry, restraint, load factor or native solver physics has been changed. Native floor-matrix equivalence remains unverified.

## 2026-12-01 — exact elevation lookup

The optional story-lumped plan and original-object reference reconstruction use fresh bounded [canonical lookups](../modal/storey_mass_convention.py.md). Reuse only the index or fractional shares at identical elevations. Keep each source mass, first moment, polar inertia and check in its original order. Default distributed mass and native acceptance status are unchanged.

## 2026-12-04 — original-object mass coordinate reuse and identity guard

The existing detached floor view contains finite Python float XYZ tuples. Reuse these in the ETABS reference-coordinate test and source-object first-moment/polar-inertia loop instead of repeatedly converting and validating the same coordinates. Each source mass, fractional allocation, accumulation order, reference gravity and tolerance is unchanged. Distinct raw dictionary keys that collapse to the same text identity (for example integer 1 and string "1") are rejected separately for coordinates and nodal masses instead of silently overwriting input rows. Integer-only and text-only identities retain their prior behavior. No change to the source-distributed default or actual solver mass matrix.

Isolated synthetic benchmark, Linux Python 3.13.5, 25 already-validated floor coordinates and 11,072 generated incidence records (seed 1204), nine alternating batches of ten calls. The benchmark transcribed the existing coordinate converter and the three coupling/inertia accumulation operations, not the entire reconstruction or native solver. Old median 8.359903 ms, new 2.097305 ms (3.986x); exact nested-list equality. Raw timings and scope in the agent edit record. New regression checks the ambiguous aliases and integer/text identity parity in the existing object reconstruction fixture. Full CI and source-matched native matrix verification remain outstanding.
