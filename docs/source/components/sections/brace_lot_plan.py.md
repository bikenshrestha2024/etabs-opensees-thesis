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
