# Nonlinear modelling criteria for fiber sections, shear walls, FVDs, BRBs and steel braces (2026-12-02)

**Status:** `MODELLING_CRITERIA_NOT_ACCEPTANCE`. These criteria say how a nonlinear value enters the model and how it is labelled. They do not show that the building model is verified, calibrated or accepted. Parameter values and their evidence are in two generated registers:

- Concrete: [`LITERATURE/Concrete/NONLINEAR_CONCRETE_PARAMETER_REGISTER.md`](../../LITERATURE/Concrete/NONLINEAR_CONCRETE_PARAMETER_REGISTER.md) (C01 to C16).
- Reinforcing steel, walls, FVD, BRB, steel brace: [`LITERATURE/Components/NONLINEAR_COMPONENT_PARAMETER_REGISTER.md`](../../LITERATURE/Components/NONLINEAR_COMPONENT_PARAMETER_REGISTER.md) (F, W, D, B, S rows).

Sources resolve in [`LITERATURE/MASTER_LITERATURE_INDEX.csv`](../../LITERATURE/MASTER_LITERATURE_INDEX.csv). Read first: [`READ_FIRST_PHYSICAL_MODEL_CONTRACT.md`](../../engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md) (32 physical supports plus 44 wall mesh points; full gravity 1.0 D + 1.0 L; the NBC 105:2025 Table 5-1 seismic weight is a separate case).

## 1. Rules that apply to every nonlinear value

1. **Source ladder.** Use, in this order: (a) project test or supplier data; (b) the project drawings and ETABS model; (c) a published parameter set for the same kind of member, with its page or equation; (d) the OpenSees documentation default; (e) a stated assumption. A value from (c) to (e) never carries the word calibrated.
2. **One row per value.** A value used by a model has a row in a register with its code location, source IDs, what was read, status and limit. A value without a row is not used.
3. **Status words describe evidence, not acceptance.** Allowed bases are `LITERATURE_PARAMETER_SET`, `LITERATURE_FORM_ONLY`, `PUBLISHED_SPECIMEN_INPUT`, `OPENSEES_DOCUMENTATION_DEFAULT`, `NOMINAL_DESIGN_VALUE`, `MODELLING_ASSUMPTION` and `UNSUPPORTED_BY_LITERATURE`. No row is `EXPERIMENT_VALIDATED` or `CODE_ACCEPTED`.
4. **Specimen values stay specimen values.** A published specimen's input (the PEER 2015/12 wall web, the L012 BRB frame study) is not the building. Using it needs a project decision recorded in `docs/validation/`.
5. **Do not transfer across models.** ETABS link parameters (L050) do not go into Steel02. A Menegotto-Pinto set belongs to the discretisation it was fitted with (L090 versus L089).
6. **Label every result with the basis switches.** The run report records `OPENSEES_RESEARCH_MATERIAL_BASIS`, `OPENSEES_CONCRETE_GRADE`, `OPENSEES_CYLINDER_FACTOR`, the confinement mode, the hoop strain and the transition profile.
7. **One-at-a-time sensitivity before a conclusion.** For each value whose status is not a project test, vary it over the range in its register row and report whether the demand quantity that supports the conclusion changes.
8. **Native evidence gates are unchanged.** A solver PASS or a sensitivity table is not engineering acceptance, and total reaction balance does not prove native acceptance.

## 2. Component criteria

### 2.1 RC fiber sections (beams and columns)

| Item | Criterion | Register rows |
|---|---|---|
| Element | Force-based beam-column with fiber sections; gravity run before the transient run | F07 |
| Concrete | Cover and core from the grade driver; core confinement mode stated; Concrete01 or Concrete04 core chosen and labelled | C01 to C16 |
| Rebar | Steel02 with Fe500 nominal; b, R0, cR1, cR2 and a1 to a4 from F03 to F05, with the L091 Grade 60 set as a labelled sensitivity; expected-strength case run as a sensitivity | F01 to F05 |
| Stiffness check | First-yield EI/(Ec Ig) reported against PEER TBI 2017 Table 4-3 for every section family | F07 |
| Limits to state | No bond slip, rebar buckling or fracture; no concrete tension in the fibers | F06 |

### 2.2 Shear walls (E-SFI-MVLEM-3D with FSAM panels)

| Item | Criterion | Register rows |
|---|---|---|
| Element | `E_SFI_MVLEM_3D` quad elements; real wall topology and the 44 mesh points preserved | W01 |
| Web concrete | The default basis is the PEER specimen (55.8 MPa); use `OPENSEES_CONCRETE_GRADE` for a building run and state that the shape constants are specimen-fitted | W02, W03 |
| Web steel | Choose one project steel for frames and walls; the default wall steel is the specimen's 403 MPa bar | W04 |
| Panel constants | nu and alpha swept before shear demands are read | W05, W06 |
| Reinforcement | Real wall bar schedule replaces the patch ratio before conclusions | W07 |
| Boundary | Boundary confinement from the real hoop schedule | W08 |
| Checks missing | Wall effective stiffness and deformation limits | W09 |

### 2.3 Fluid viscous dampers

| Item | Criterion | Register rows |
|---|---|---|
| Element | `ViscousDamper` in a two-node link, F = Cd |v|^alpha, units kN-m-s with the Cd conversion in `convert_fvd_cd_mm_to_m` | D01, D05 |
| Coefficients | Size Cd from the target supplemental damping (L010 procedure); run the L010 Table 4 range as sensitivity; map K from the damper-with-brace stiffness | D02, D02b, D03 |
| Outputs | Report maximum relative stroke and peak force against the chosen device, and flag exceedance as unmodelled | D04 |
| Damping | Rayleigh damping excluded from device elements | S05 |

### 2.4 Buckling-restrained braces

| Item | Criterion | Register rows |
|---|---|---|
| Element | corotTruss with a Steel02 core, optional Fatigue wrapper | B01, B06 |
| Hardening | A calibrated hardening set must reproduce tested overstrength: the repo card gives 1.10 at 2 percent strain against a measured omega up to 1.6 (L012) and a calibrated hardening factor of 1.3 (L050); use the L012 Table 5 set (1.62) as a labelled sensitivity before any capacity check | B02 to B04 |
| Geometry | Core area from the force target; yielding length from the drawn brace; yield length ratio and core strain reported | B05 |
| Acceptance metrics | Maximum ductility, cumulative plastic ductility (L012 Eq. 5) and the AISC 200 x yield-deformation reference (L054), compared with NLTHA brace histories | B06 |
| Limits to state | No casing stability, connection or out-of-plane behaviour | B07 |

### 2.5 Conventional steel braces

| Item | Criterion | Register rows |
|---|---|---|
| Idealisation | The Steel01 truss is a tension or elastic brace only; compression strength and buckling are not represented | S01 |
| Buckling route | Force-based fiber elements, corotational geometry, two elements per brace, 0.05 to 0.1 percent of length initial camber (L089) | S02 |
| Fatigue | The L090 relation only inside its calibration domain; scatter is wide (R2 0.49) | S03, S04 |
| Damping | Do not apply initial-stiffness Rayleigh damping to degrading braces | S05 |

## 3. Open decisions that block a quantitative conclusion

Ranked by effect on the building's demand quantities, as read from the registers:

1. BRB hardening set (B03): the repo card gives 15 to 31 percent less cyclic overstrength than the 1.3 (L050) to 1.6 (L012) cited.
2. FVD Cd and K (D02, D02b, D03): three device scales exist in the repo (card 2226.5, policy 5560.3, L010 981 kN (s/m)^0.3); none is sized for this building.
3. Wall default basis (W02, W04): the default is a 55.8 MPa specimen with 403 MPa steel, not M30 and Fe500.
4. Wall reinforcement and boundary detailing (W07, W08).
5. Steel brace buckling route (S01, S02), if steel braces are part of the model.
6. Rebar expected strength and coupon data (F01, F03).

Source verification, 2026-12-02 (user-supplied PDFs read in full text): EN 1992-1-1:2023 (OCR; Table 5.1, Eqs. 5.1, 5.9, 5.10 confirmed), L091 Carreno 2020 Table 12 (confirmed), L057 Yang 2021 (700 is an upper limit, not a baseline), L092 Akcelyan 2018 (does not contain the OpenSees example device values), L006 PEER 2015/12 Appendix B.3 (wall concrete, steel, FSAM nu and alpha, rho, boundary ratios confirmed), L046 TBI 2017 (Tables 4-2 and 4-3, strain and drift limits read). The SFI_MVLEM_3D defaults CoR 0.4, ThickMod 0.63 and Poisson 0.25 (out-of-plane plate part) are printed in L047, read in full 2026-12-02. Still open: every value that is not a literature value for this building (Fe500 expected strength, wall bar schedule, boundary hoops, damper sizing).
