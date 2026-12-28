# Depth650_4000 | Wall mesh and embedded plate

**Hold earthquake peaks.** With the same elastic laws and load, changing to the unsplit wall mesh changes overall first-storey stiffness by -2.95% in X and +1.18% in Y. Under the 1,000 kN Y probe, wall object 626 changes from 226.85 to 262.47 kN (+15.70%). Numerical force balance therefore does not establish local equivalence. Common nodes impose steel and concrete compatibility. Physical transfer remains unverified.

[End-zone mismatch and guarded projection](Projection.md) · [Geometry check of 225 piers](EndZones.csv) · [Common reinforcement and nonlinear wall probes](FSAM.md)

## Which wall mesh is present

[Shortened storeys](ShortStoreys.md) reports eight additional local M0 tests at levels 13 and 25 using the actual beam sizes and 3.80 m geometry. The specimens use artificial cut restraints and hold the wall materials elastic.

[Inventory](Inventory.csv) binds each M0–M6 configuration and model pair to the case-specific edge plan. The seven cases have an identical wall and floor mesh and first-storey comparison inputs, including 650 × 1,050 mm typical beams and verified per-object widths and depths. This permits one representative first-storey test. No whole-building response is inferred.

* The 100 explicit coupling beams replace 200 opening-header shell records. The remaining 3,200 wall panels cover 3,386.4 m². Each carries a 36 mm steel web between 282 mm concrete leaves. Web material replaces concrete once. The 79 distinct wall base nodes connect to 14 of the 32 physical supports. Only the 32 project support tags carry foundation restraints.
* The normal nonlinear path uses the 3,200 parent wall panels and matching plate shells. The elastic plan divides 200 central Y-wall panels vertically 1.5 m below the upper floor. The lower part is 2.3 m tall in storeys 13 and 25 and 2.5 m elsewhere. The 25 levels reach 99.6 m. The split adds 175 nodes and uses 50 existing intermediate X-wall nodes. The resulting 3,400 wall panels each get a matching web. It also installs 100 outer corner links and 1,100 wall-to-slab links. All 1,100 wall stations belong to floor diaphragms. A diaphragm controls horizontal motion and vertical-axis rotation, leaving vertical transfer sensitive to those links.
* The central wall shares each intermediate junction directly in the split model. Outer corner links use a finite penalty and vertical interpolation. Lower and upper weights are 0.375 and 0.625 in the 4 m storeys and 0.394737 and 0.605263 in the 3.8 m storeys. The normal nonlinear branch of `components/model/assembly.py` omits this elastic edge plan. Its separate optional corner-transfer route does not run by default. Passing the elastic plan straight to that branch would insert ShellMITC4 children in place of nonlinear walls.

## Matched first-storey tests

[Patch results](Patch.csv) and [signed member actions](Actions.csv) use fresh OpenSees domains with 18 columns, 132 ordinary beam segments, 280 ShellDKGQ floor panels, one rigid diaphragm, four elastic TBI coupling beams and the 32 supports. All cases in the table use first-order elastic frames and ShellMITC4 walls with the same cracked ULS stiffness basis. The concrete equivalent section preserves net membrane and bending stiffness. P36 uses E = 200 GPa. Loads in separate tests are 1,000 kN along X or Y at the floor master, 1,000 kNm about Z at the master, or 1,000 kN downward distributed by floor area. No gravity preload, seismic input, added hardware, dynamic response or ETABS equivalence is involved.

The entries are 100 × (K / K_edges − 1). Each K is applied load divided by the corresponding master displacement, twist or area-weighted downward displacement. Edges is the actual first-storey elastic plan with 136 wall panels, 44 slab links and four outer corner links. Parent uses the nonlinear topology with 128 wall panels and none of these links. It keeps the elastic material laws to isolate mesh effects.

| Change from Edges | X | Y | Twist | Down |
|---|---:|---:|---:|---:|
| Parent | -2.952% | +1.176% | -1.092% | +0.021% |
| NoCornerTies | -2.903% | -0.334% | -0.687% | -0.005% |
| NoSlabTies | -0.054% | -0.377% | -0.158% | -0.021% |
| Unsplit | +0.117% | +2.184% | -0.016% | +0.049% |
| Tied | +0.297% | +2.406% | -0.009% | +0.052% |
| NoWeb | -21.067% | -31.459% | -13.426% | -0.347% |

NoCornerTies and NoSlabTies each omit one link family. Unsplit keeps both families on the parent mesh. Tied adds two trial links to the central return of Unsplit. A single link interpolation cannot reproduce both the split-panel kinematics and the edge force distribution. NoWeb retains the two concrete leaves and removes the web stiffness only. This is a sensitivity to loss of steel participation. It does not represent a calibrated slip law.

### Check the signed force path

The table gives resisting forces in kN. **Wall includes P36.** Add wall, column and link terms once. The last column is the largest norm of a change in a single support's three-force vector relative to Edges.

| Probe | Mesh | Wall | P36 inside wall | Columns | Links at base | 32 supports | Max change |
|---|---|---:|---:|---:|---:|---:|---:|
| X | Edges | 695.669 | 287.091 | 331.948 | -27.617 | 1,000.000 | 0.000 |
| X | Parent | 658.859 | 271.900 | 341.141 | -0.000 | 1,000.000 | 15.103 |
| Y | Edges | 768.503 | 317.149 | 236.563 | -5.066 | 1,000.000 | 0.000 |
| Y | Parent | 764.851 | 315.641 | 235.149 | -0.000 | 1,000.000 | 24.440 |

Across 28 probes the largest relative support-to-applied-load difference was 1.51e-13. The largest relative cut-to-support difference was 5.34e-15. The independent cut sums all base-node element actions, including retained connector nodes. The two normalized errors use the 1,000-unit input in its own direction. The full wrench uses the global origin. Maximum component errors were 1.51e-10 kN and 4.07e-09 kNm. The scalar twist cuts in the CSV are about the floor centre at (12, 9) m. The gap columns give translation mismatch at corresponding wall-edge stations. They do not measure steel slip.

## What P36 can demonstrate

P36 contributes 41.27% and 41.27% of the X and Y Edges wall cuts in these elastic probes. Peak plate-node forces in [Patch](Patch.csv) are vector sums of web end forces at a common non-support node. They include boundary effects. They cannot be assigned directly to individual connectors.

[Thirty-two numerical steel coupons](Plate.csv) cover all observed axis, width and height combinations. The project J2Plasticity, PlateFiber, LayeredShell and ASDShellQ4 formulation was cycled with rotations restrained from zero to +0.8%, −0.8% and +0.8% shear strain in 1,000 displacement-controlled increments per coupon. The largest absolute difference in plateau magnitude from Fy × area / √3 was 0.018%. Initial stiffness differed from GtL/H by up to 5.825% with those rotation restraints. This checks the steel model in pure shear. No laboratory result, bond, separation, local buckling or combined axial loading was tested.

As a supplementary comparison, [ANSI/AISC 341-22 §§H6.1–H6.5](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=178) assumes appropriate boundary framing. At 345 MPa and 36 mm, the conditional H6-1 nominal steel-only yield reference is 7,452 kN/m and the LRFD reference is 6,706.8 kN/m. No concrete strength is added. The thicknesses exceed the geometric minima. This alone does not establish eligibility. The required boundary system, expected-strength transfer, reinforcement and buckling restraint have not been demonstrated. [Sections H6.5c and H6.6c–d](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180) also require buckling analysis, all-edge attachment and mechanical transfer. The model does not verify these details. A shared-node web is an assumed fully compatible limit.

**Decision.** Before treating nonlinear results as equivalent, preserve the nonlinear panel and strip mapping through any split, restore matching plate connectivity and transfer links, and recheck cuts and local response in the full model. Trace physical composite transfer separately or retain it as an explicit unverified research assumption. No connection or construction approval follows from these probes.

## Reproduce

From the repository root use the project Python environment with OpenSeesPy. Run `python -B -m components.model.common_sections ../outputs/Depth650_4000/Cases`, then `python -B ../outputs/Depth650_4000/Interface/check.py` and `python -B ../outputs/Depth650_4000/Interface/verify.py`. Use the [projection and subassembly sequence](Projection.md#reproduce) before running `summary.py` to regenerate this note. [Run identity](Run.json) includes versions, implementation hashes and independent verification states. The evidence uses model and config hashes directly. Matching source EDB and workbook equivalence remains unavailable.
