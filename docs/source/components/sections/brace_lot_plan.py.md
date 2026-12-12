# brace_lot_plan.py — source documentation

**Python source:** [components/sections/brace_lot_plan.py](../../../../components/sections/brace_lot_plan.py)
**Tests:** [tests/test_brace_lot_plan_20261210.py](../../../../tests/test_brace_lot_plan_20261210.py)

## What it does
Classifies every brace of an exported `OpenSees_Element_Connectivity.json` and binds the three study lots to the override schema
(`OpenSees_Element_Overrides_V125.json`). [REF L042] [REF L116] [REF L158] [REF L012]

| Role | Rule | Storey 3/25 model | Lot 1 conventional | Lot 2 FVD | Lot 3 BRB |
|---|---|---:|---|---|---|
| CO conventional outrigger | one end on a core-wall joint | 20 | elastic brace | `FVD_MAXWELL` | `BRB_STEEL02` |
| BT belt truss | both ends on perimeter-column joints | 36 | elastic brace | elastic brace | elastic brace |
| CT cap truss | every brace of the topmost braced storey (owner designation) | 56 | elastic brace | elastic brace | elastic brace |

Checked against the saved V156 export (Storey 23/25 variant): 20 CO and 36 BT at the lower braced level, 56 CT at the roof. The
repo's Storey 3/25 ETABS review reports the same 20/36/56 split by exact shared joints; apply the same rule to the Storey 3
connectivity once its handoff files exist.

## Placement basis and rulings
- Devices replace only the CO diagonals (the outrigger-to-column load path). The belt and cap trusses stay elastic so they keep
  distributing the outrigger force to the columns. This is the implementable form of the damped-outrigger layout of L001/L116
  (the mechanism replaces existing two-node brace elements). Diagonal replacement follows L029; vertical dampers at the
  outrigger-column joint (L001) need new elements and are not bound here.
- `placement_check` compares eta = z/H with the optimum ranges of Malik 2023 (damped 0.6 to 0.9, conventional 0.65 to 1.0). The
  saved Storey 23 level sits at eta 0.90 (inside, upper edge). The Storey 3 level sits near eta 0.10, outside both ranges: report it
  as a study position, not a literature optimum.
- FVD values: `fvd_setup_from_literature` (L115 alpha bracket, L116 Tan Cd, L158 K = rho Cd). It needs native modal inputs
  (omega, device amplitude, brace stiffness, core and column properties); without them the lot carries no K, Cd or alpha.
- BRB values: L012 Steel02 shape constants (b, R0, cR1, cR2, a1 to a4) and Fy, E0 in kN/m2 as a single declared setup. `core_area`
  is a native sizing input and stays missing. L012 is a reference-only set, so the project must calibrate before activation.

## Why the saved V156 export shows Storeys 23 and 25
The converter does not choose the storey. It follows the ETABS file it is given. The V156 connectivity records
`source_edb = ...NEPAL - 23 - BELT TRUSS, OUTRIGGER CAP TRUSS - Copy.EDB`, a different variant whose braces sit at 85.5 m and 93.1 m.
The supplied Storey 3 workbook (`excel/source/Assignment ETABS Storey 3 ...xlsx`, table "Brace Object Connectivity") lists 56 braces on
Story3 and 56 on Story25 (IDs from 1308). `verify_brace_source` shows the V138 model matches that workbook exactly (56 + 56 IDs,
braces at 9.5 m and 93.1 m) and the V156 model does not (its Storey 23 IDs, from 1226, are not in the workbook).
Use the Worked_Example_V138 model data (or a fresh conversion of the Storey 3 EDB) for every lot; do not use Saved_Project_V156 for
braces. The V138 folder still lacks `OpenSees_Element_Connectivity.json` and the load-conversion audit, so a fresh Windows conversion of the
Storey 3 EDB is still needed before a native Stage 38 run. Verified scenarios: `engineering/lot_scenarios/storey3/`.

## Gates
All three scenarios are written inactive with `weight_reviewed: false`. `readiness` lists the inputs still missing; `validate_device`
rejects activation until a person reviews the physical weight and supplies them. A solver run of a lot is not engineering acceptance.

## Use
```python
roles = classify_brace_roles(json.load(open("OpenSees_Element_Connectivity.json")))
lots = build_lot_scenarios(roles, fvd_inputs=..., brb_inputs=dict(core_area=...))
write_lot_scenarios(lots, "lot_scenarios")   # copy one file to the run folder's OpenSees_Element_Overrides_V125.json
```

## Periphery FVD lot (lot 4, 2026-12-10)

`build_periphery_fvd_lot(roles)` returns an optional inactive lot that places FVD on the CO diagonals and the BT belt-truss
periphery braces, leaving the cap truss CT elastic. `write_lot_scenarios` writes it as `lot4_fvd_periphery.json` when the key
`FVD_PERIPHERY` is in the lots. It is a study variant beside lot 2 (L172 caution about fixed-below-damped outriggers). BT braces
carry no K, Cd or alpha until screened; `readiness` reports them missing. [REF L172; L116; L158]


## Storey 3/25 screenshot and archived-object reconciliation (2026-12-10)

**Status: ARCHIVED_TOPOLOGY_CANDIDATE; native assignment and engineering acceptance pending.** The user supplied 3D and elevation views of the Storey 3/25 conventional system. Independently inspected the committed [V138 assembled data](../../../../Worked_Example_V138/XY_StartUp/isolated_model/OpenSees_Complete_Model_Data_V118.json) (Git blob `4f9e7c89d9e738e3a1e5ea705e29cf5fa51be09c`, inspected main `7c10b12ed839bf36ab5d489e2dac2f4df1d888b2`). The [previous workbook reconciliation](../../../validation/20261207_NLTHA_COMPONENTS_AND_THREE_LOTS.md#storey-3-v138-archive-recheck) reports exact 112 brace object identities and geometry. The new private Windows export must be rechecked; do not use archive solver tags as current tags.

| Role | Exact archived ETABS unique frame IDs | Count | All three comparison lots |
|---|---|---:|---|
| CO | 1370–1373; 1378–1381; 1384–1391; 1420–1423 | 20 | Lot 1 ordinary SHS; Lot 2 diagonal FVD; Lot 3 axial BRB |
| BT | 1368–1369; 1374–1377; 1382–1383; 1392–1419 | 36 | Retain identical conventional SHS and material law |
| CT | 1308–1363 | 56 | Retain identical conventional SHS and material law |

All CO/BT midpoints are z=9.5 m (between z=7.6 and 11.4 m); CT midpoints z=93.1 m. H=95 m. CO has ten crossed bays (four X-aligned bays and six Y-aligned bays). Each CO diagonal has exactly one core wall joint and one column joint; each BT diagonal has two column joints. Each CO is a 6.0 m horizontal span by 3.8 m rise, length 7.102112 m; all source braces use 350×350×16 SHS (source area 0.021376 m², E=210 GPa). These are archive geometry facts, not project calibration.

| CO bay coordinates in m (plan; two diagonals per bay) | IDs |
|---|---|
| X, y=6, x=0→6 | 1370,1371 |
| X, y=6, x=18→24 | 1372,1373 |
| X, y=12, x=0→6 | 1378,1379 |
| X, y=12, x=18→24 | 1380,1381 |
| Y, x=6, y=0→6 | 1384,1385 |
| Y, x=6, y=12→18 | 1386,1387 |
| Y, x=18, y=0→6 | 1388,1389 |
| Y, x=18, y=12→18 | 1390,1391 |
| Y, x=12, y=0→6 | 1420,1421 |
| Y, x=12, y=12→18 | 1422,1423 |

### Reference values for the first three-lot screen

Choose the same 20 replacement IDs for FVD and BRB; retain the same 92 ordinary braces. Ordinary brace law must remain the actual selected nonlinear baseline law, not a forced elastic material switch. This is a diagonal damper-outrigger comparison [REF L029 Naseri 2024, DOI 10.1007/s41062-024-01574-7]; a classical vertical end-connection damper [REF L001] would require a different connection topology and is deferred. The 50-storey result in L029 does not establish an optimum for the 25-storey case, and the low elevation eta=0.10 is a fixed study location, not an optimized height.

For the first source-specific candidate avoid mixing the analytical L115/L116/L158 chain into a claimed single-published-device card. Use the existing `devices.fvd_card_from_literature("ozkaya2026")` reference-only card: L011 Table 6 Taylor 17170, K=525378 kN/m, Cd=2639 kN/(m/s)^0.4, alpha=0.4, approximately 2000 kN published rating. K represents aggregate series compliance once, not a second parallel stiffness. Published force rating is a demand check, not a force cap. Verify actual installed length, end fittings, stroke, velocity, temperature and weight; do not remove reference_only to bypass validation.

Use `literature_parameter_sets.guerrero2025_brb_steel02()` for L012 Tables 4–5 numerical-frame reference: Fy=300 MPa, E0=200000 MPa, b=0.02, R0=25, cR1=0.925, cR2=0.15, a1=0.05, a2=1, a3=0.05, a4=1. The published lower-story numerical area 0.00886 m² (stories 1–5) is a proposed **reference effective axial area only** for a research screen; not an approved project core area. The corresponding nominal yield force is 2658 kN. Do not infer yielding-core strain from the full 7.102 m member span. The separate physical specimen is not the numerical-frame card. Determine actual yielding length, effective stiffness, connection compliance and weight before activation. Units in override schema: Fy=300000 kN/m², E0=200000000 kN/m², area m². Read numbers from canonical registry/accessors rather than hardcode in production.

### Local binding and activation gate

1. Run Module 31 check-only on the completed private Storey 3/25 transfer and registered Kobe pair. Verify the completion receipt and six required source files; keep the source EDB read-only, 32 physical supports and 44 connected wall mesh points, independent full gravity and NBC seismic mass.
2. Read current connectivity using `classify_brace_roles`. Independently reconcile **all 112 unique source IDs, ordered I/J coordinates, section, role, and storey** against the archived candidates and actual EDB/assignment workbook. Reject duplicates, segmented or unresolved members, unexpected endpoints or variant. Hash the actual model, connectivity, assembly report, EDB/workbook and review manifest. Do not copy archived node tags. Write a private reviewed role map only after approval; use the existing candidate CSV/review interfaces in Module 33. 
3. Use `build_lot_scenarios` for inactive candidate files and the existing override schema `FRAME:<source ID>` only for one-to-one segments. If a segment mapping is not unique, stop for explicit reviewed SOLVER-tag mapping. Use the canonical accessors for candidate cards above; preserve `reference_only=true` and `weight_reviewed=false` for unqualified devices. Strict device gate requires complete `source_provenance.groups`, covering every active parameter once, with actual reviewed setup and date; free-text citation alone is not enough. The existing readiness helper is not a substitute for validate_device.
4. Before activating the 20-FVD replacement case, check frozen gravity, tangent stability, independent sustained-load and lateral force paths, diaphragm and constraint compatibility, no rigid bypass, and device movement. A Maxwell damper does not supply sustained static axial stiffness. Replacing both X-brace legs can change the static mechanism; if unstable, do not fabricate stiffness, fix nodes or loosen tolerances. Reconsider the layout (e.g. an independent retained structural path) and document the changed comparison before running. Keep BRB stability, gusset, fatigue and strain-gauge qualification separate.
5. Execute Lot 1 full ULS Kobe XY/YX first; then qualified Lot 2 and Lot 3 in separate immutable source-bound run folders. Use Module 31 and Module 33 only. Keep identical non-device inputs and record both orientations to 40.940 s. Record source-specific devices, both axes, edge drift and rotation, floor acceleration, base reactions, core forces, device force/stroke/velocity/work; preserve actual device mass and report changes. Use complete component histories for exact member comparison when feasible. No full-record or engineering PASS is asserted here.

No new source module, solver, geometry or active override is introduced by this documentation update.


## P0 Storey 3 FVD reference (2026-12-10)

For the existing 20 diagonal CO candidates only, call
`build_lot_scenarios(roles, fvd_reference="ozkaya2026")`. The inactive
`engineering/lot_scenarios/storey3/lot2_fvd_l011_reference.json` is the corresponding generated
candidate. The named reference and analytical sizing inputs are mutually exclusive.
The accessor supplies the complete L011 Table 6 Maxwell tuple and its original
source-provenance declaration. Do not hardcode the values in the solver or remove
the reference-only flag. `readiness` now invokes the existing device validator and
reports errors per source object; it does not certify physical or solver readiness.

The original user-uploaded L011 PDF (31 pages, SHA-256
`461f330c7fb975c5328f032de1170eed022e72fd639fe0ee8279317b119ac0c0`) confirms
Table 6, printed p. 4388: K=525378 kN/m, Cd=2639 kN/(m/s)^0.4, alpha=0.4,
nominal force capacity approximately 2000 kN (440 kip). Use the aggregate stiffness
once. Reference rating is not a constitutive force cap. L011's FNA model keeps
primary members elastic; its direct-integration check spans only 6.29 s seismic
after 5 s gravity. Neither validates the Storey 3/25 RC model.

L001 Smith and Willford Figs. 3–6 shows a vertical structural discontinuity;
the existing diagonal replacement is a different research topology.
L125 Xue Eq. 33 provides a VDO/AVDO support-stiffness screening criterion;
do not apply the lever amplification to unmodified diagonal devices.
L058 Saxena Fig. 10 and L172 Morales-Beltran Fig. 1/energy Eq. 5 support
separate placement and energy diagnostics; neither supplies this device's constants.

Use the exact fresh Storey 3 handoff (not Saved_Project_V156), verify the six
source JSONs and transfer receipt, actual model and connectivity hashes,
20 CO IDs, both endpoints, actual one-to-one segment mapping, 32 supports,
44 connected wall mesh points, unchanged gravity/mass purposes, and Kobe pair.
Retain the same actual ordinary-brace material law for the 92 BT/CT members;
the older elastic wording in this guide describes a candidate, not a solver
requirement. All 20 replacements remain inactive, weight unreviewed and
reference-only. The actual gravity/tangent stability, independent static load
path, device geometry/weight/stroke/force/velocity capacity, qualified source
provenance and native cycle check are prerequisites for activation. No artificial
parallel stiffness, added restraints or bypass of source-purity gates.

Execute existing Module 31 with strict source checks and the selected nonlinear
wall model, first preflight and isolated native device verification, then gravity
and a short paired diagnostic, then full Kobe XY/YX to 40.940 s each with 0.005 s
nominal step and response package. Verify the active catalog contains exactly
20 expected FVDs and no BRBs, no Rayleigh double counting, and separate total
end work, recoverable spring energy and dashpot dissipation. Do not claim full
duration or code acceptance from a short run. BRB work is deferred.


The existing `lot2_fvd.json` linear analytical screening candidate and optional Lot 4 are retained unchanged. The L011 reference is an alternate inactive numerical card for the same 20 CO locations, not a new structural lot. Never activate or combine the two parameter sets. The actual Windows handoff is reported in the December 7 validation note; independently reverify its current receipt and hashes.
