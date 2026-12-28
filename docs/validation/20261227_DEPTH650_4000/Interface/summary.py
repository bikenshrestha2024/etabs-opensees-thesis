"""Rebuild the short handoff after verification from the project root."""
import csv
from pathlib import Path
import runpy
D=Path(__file__).resolve().parent
runpy.run_path(str(D/'verify.py'))
def _rows(name):
    with (D/name).open(encoding='utf-8') as f:
        return list(csv.DictReader(f))
p=_rows('Patch.csv')
r={(q['load'],q['variant']):q for q in p}
def _num(load,v,k):
    return float(r[load,v][k])
def _max(k):
    return max(float(i[k]) for i in p)
def _group(v):
    return '| ' + v + ' | ' + ' | '.join(f'{_num(d,v,"delta_K_pct"):+.3f}%' for d in 'XYTZ')+' |'
def _details(d,v):
    return '| ' + d + ' | ' + v + ' | ' + ' | '.join(f'{_num(d,v,key):,.3f}' for key in
         ('wall_cut','plate_cut','column_cut','link_cut','support_cut','max_change_support_force_kN')) + ' |'
def _steel(d):
    return 100*_num(d,'Edges','plate_cut')/_num(d,'Edges','wall_cut')
table='\n'.join(_group(v) for v in ('Parent','NoCornerTies','NoSlabTies','Unsplit','Tied','NoWeb'))
actions='\n'.join(_details(d,v) for d in 'XY' for v in ('Edges','Parent'))
case=D.parent.name
beam='650 × 1,050 mm typical beams and verified per-object widths and depths'
y=max((q for q in _rows('Actions.csv') if q['load']=='Y' and q['variant']=='Parent' and q['source']=='pier'),key=lambda q:abs(float(q['delta'])))
steel=_rows('Plate.csv')
error=max(abs(abs(float(row[k]))-1) for row in steel for k in ('yield_ratio','reverse_ratio','recovered_ratio'))
initial=max(abs(float(row['initial_ratio'])-1) for row in steel)
bar_link=' · [Common reinforcement and nonlinear wall probes](FSAM.md)' if (D/'FSAM.md').exists() else ''
text=f"""# {case} | Wall mesh and embedded plate

**Hold earthquake peaks.** With the same elastic laws and load, changing to the unsplit wall mesh changes overall first-storey stiffness by {_num('X','Parent','delta_K_pct'):+.2f}% in X and {_num('Y','Parent','delta_K_pct'):+.2f}% in Y. Under the 1,000 kN Y probe, wall object {y['object']} changes from {float(y['edges']):.2f} to {float(y['signed']):.2f} kN ({100*float(y['delta'])/abs(float(y['edges'])):+.2f}%). Numerical force balance therefore does not establish local equivalence. Common nodes impose steel and concrete compatibility. Physical transfer remains unverified.

[End-zone mismatch and guarded projection](Projection.md) · [Geometry check of 225 piers](EndZones.csv){bar_link}\n\n## Which wall mesh is present

[Shortened storeys](ShortStoreys.md) reports eight additional local M0 tests at levels 13 and 25 using the actual beam sizes and 3.80 m geometry. The specimens use artificial cut restraints and hold the wall materials elastic.

[Inventory](Inventory.csv) binds each M0–M6 configuration and model pair to the case-specific edge plan. The seven cases have an identical wall and floor mesh and first-storey comparison inputs, including {beam}. This permits one representative first-storey test. No whole-building response is inferred.

* The 100 explicit coupling beams replace 200 opening-header shell records. The remaining 3,200 wall panels cover 3,386.4 m². Each carries a 36 mm steel web between 282 mm concrete leaves. Web material replaces concrete once. The 79 distinct wall base nodes connect to 14 of the 32 physical supports. Only the 32 project support tags carry foundation restraints.
* The normal nonlinear path uses the 3,200 parent wall panels and matching plate shells. The elastic plan divides 200 central Y-wall panels vertically 1.5 m below the upper floor. The lower part is 2.3 m tall in storeys 13 and 25 and 2.5 m elsewhere. The 25 levels reach 99.6 m. The split adds 175 nodes and uses 50 existing intermediate X-wall nodes. The resulting 3,400 wall panels each get a matching web. It also installs 100 outer corner links and 1,100 wall-to-slab links. All 1,100 wall stations belong to floor diaphragms. A diaphragm controls horizontal motion and vertical-axis rotation, leaving vertical transfer sensitive to those links.
* The central wall shares each intermediate junction directly in the split model. Outer corner links use a finite penalty and vertical interpolation. Lower and upper weights are 0.375 and 0.625 in the 4 m storeys and 0.394737 and 0.605263 in the 3.8 m storeys. The normal nonlinear branch of `components/model/assembly.py` omits this elastic edge plan. Its separate optional corner-transfer route does not run by default. Passing the elastic plan straight to that branch would insert ShellMITC4 children in place of nonlinear walls.

## Matched first-storey tests

[Patch results](Patch.csv) and [signed member actions](Actions.csv) use fresh OpenSees domains with 18 columns, 132 ordinary beam segments, 280 ShellDKGQ floor panels, one rigid diaphragm, four elastic TBI coupling beams and the 32 supports. All cases in the table use first-order elastic frames and ShellMITC4 walls with the same cracked ULS stiffness basis. The concrete equivalent section preserves net membrane and bending stiffness. P36 uses E = 200 GPa. Loads in separate tests are 1,000 kN along X or Y at the floor master, 1,000 kNm about Z at the master, or 1,000 kN downward distributed by floor area. No gravity preload, seismic input, added hardware, dynamic response or ETABS equivalence is involved.

The entries are 100 × (K / K_edges − 1). Each K is applied load divided by the corresponding master displacement, twist or area-weighted downward displacement. Edges is the actual first-storey elastic plan with 136 wall panels, 44 slab links and four outer corner links. Parent uses the nonlinear topology with 128 wall panels and none of these links. It keeps the elastic material laws to isolate mesh effects.

| Change from Edges | X | Y | Twist | Down |
|---|---:|---:|---:|---:|
{table}

NoCornerTies and NoSlabTies each omit one link family. Unsplit keeps both families on the parent mesh. Tied adds two trial links to the central return of Unsplit. A single link interpolation cannot reproduce both the split-panel kinematics and the edge force distribution. NoWeb retains the two concrete leaves and removes the web stiffness only. This is a sensitivity to loss of steel participation. It does not represent a calibrated slip law.

### Check the signed force path

The table gives resisting forces in kN. **Wall includes P36.** Add wall, column and link terms once. The last column is the largest norm of a change in a single support's three-force vector relative to Edges.

| Probe | Mesh | Wall | P36 inside wall | Columns | Links at base | 32 supports | Max change |
|---|---|---:|---:|---:|---:|---:|---:|
{actions}

Across 28 probes the largest relative support-to-applied-load difference was {_max('support_vs_load_rel'):.3g}. The largest relative cut-to-support difference was {_max('cut_vs_support_rel'):.3g}. The independent cut sums all base-node element actions, including retained connector nodes. The two normalized errors use the 1,000-unit input in its own direction. The full wrench uses the global origin. Maximum component errors were {_max('force_error_kN'):.3g} kN and {_max('moment_error_kNm'):.3g} kNm. The scalar twist cuts in the CSV are about the floor centre at (12, 9) m. The gap columns give translation mismatch at corresponding wall-edge stations. They do not measure steel slip.

## What P36 can demonstrate

P36 contributes {_steel('X'):.2f}% and {_steel('Y'):.2f}% of the X and Y Edges wall cuts in these elastic probes. Peak plate-node forces in [Patch](Patch.csv) are vector sums of web end forces at a common non-support node. They include boundary effects. They cannot be assigned directly to individual connectors.

[Thirty-two numerical steel coupons](Plate.csv) cover all observed axis, width and height combinations. The project J2Plasticity, PlateFiber, LayeredShell and ASDShellQ4 formulation was cycled with rotations restrained from zero to +0.8%, −0.8% and +0.8% shear strain in 1,000 displacement-controlled increments per coupon. The largest absolute difference in plateau magnitude from Fy × area / √3 was {100*error:.3f}%. Initial stiffness differed from GtL/H by up to {100*initial:.3f}% with those rotation restraints. This checks the steel model in pure shear. No laboratory result, bond, separation, local buckling or combined axial loading was tested.

As a supplementary comparison, [ANSI/AISC 341-22 §§H6.1–H6.5](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=178) assumes appropriate boundary framing. At 345 MPa and 36 mm, the conditional H6-1 nominal steel-only yield reference is 7,452 kN/m and the LRFD reference is 6,706.8 kN/m. No concrete strength is added. The thicknesses exceed the geometric minima. This alone does not establish eligibility. The required boundary system, expected-strength transfer, reinforcement and buckling restraint have not been demonstrated. [Sections H6.5c and H6.6c–d](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180) also require buckling analysis, all-edge attachment and mechanical transfer. The model does not verify these details. A shared-node web is an assumed fully compatible limit.

**Decision.** Before treating nonlinear results as equivalent, preserve the nonlinear panel and strip mapping through any split, restore matching plate connectivity and transfer links, and recheck cuts and local response in the full model. Trace physical composite transfer separately or retain it as an explicit unverified research assumption. No connection or construction approval follows from these probes.

## Reproduce

From the repository root use the project Python environment with OpenSeesPy. Run `python -B -m components.model.common_sections ../outputs/{case}/Cases`, then `python -B ../outputs/{case}/Interface/check.py` and `python -B ../outputs/{case}/Interface/verify.py`. Use the [projection and subassembly sequence](Projection.md#reproduce) before running `summary.py` to regenerate this note. [Run identity](Run.json) includes versions, implementation hashes and independent verification states. The evidence uses model and config hashes directly. Matching source EDB and workbook equivalence remains unavailable.
"""
(D/'README.md').write_text(text,encoding='utf-8')
