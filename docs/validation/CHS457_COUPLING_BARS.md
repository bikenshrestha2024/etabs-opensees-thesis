# M45 CHS457 common coupling beam reinforcement

**Trial only.** The diagonal area screen clears all 700 layout-position pairs in the recorded gravity, ESM and MRSM cases. **None of the 100 common positions has a resolved anchorage path through the wall reinforcement.** The preliminary groups are also narrower than the detail shown in NBC Fig. 5-1. Keep these candidate bars out of the released model and fabrication schedule.

[Common positions](../../REPORTS/STUDIES/CHS457/CouplingBars/Schedule.csv) · [Layout checks](../../REPORTS/STUDIES/CHS457/CouplingBars/Checks.csv) · [Summary](../../REPORTS/STUDIES/CHS457/CouplingBars/Summary.csv) · [Reproduce](../source/components/nbc105/chs457_coupling_bars.py.md)

## Marks for every layout

The same marks apply to M0 through M6 at X6 and X12, across both 8–10 m and 14–16 m gaps. Each opening has one explicit 600 × 1,500 mm M45 beam spanning 2,000 mm and two opposite Fe500 diagonals. All bars and links below are in mm. Counts in the diagonal column apply **to each diagonal**.

| Floors | Mark | Positions | Diagonal | Across × deep | Inclination | Outside link envelope | D16 sets at 50 | Extension at each end | Peak area ratio |
|---|---|---:|---|---|---:|---|---:|---:|---:|
| 1–10 | CB1 | 40 | 18Ø32 | 2 × 9 | 21° | 128 × 576 | 3 | 1,728 | 0.91091 |
| 11–24 | CB2 | 56 | 12Ø32 | 2 × 6 | 24° | 128 × 384 | 2 | 1,728 | 0.85431 |
| 25 | CBR | 4 | 27Ø20 | 3 × 9 | 13.5° | 142 × 412 | 2 | 1,080 | 0.85024 |

Keeping CB1 through floor 24 would also satisfy the diagonal area comparison. CB2 reduces the diagonal steel by 2.975 m³ per tower while retaining Ø32 and the pitch. The total for the three marks is 12.872 m³ per tower for diagonal bars alone. CB1 would project 561.6 mm through the roof. CBR leaves 45.95 mm nominal roof cover. These dimensions exclude fabrication and placement tolerances. The model mass, hinge properties and stiffness remain unchanged.

## Basis and limitations

- [Government of Nepal, DUDBC, *NBC 105:2025 Seismic Design of Buildings in Nepal*, Annex A §§5.5–5.6 and Fig. 5-1, printed pp. 78–80](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=101). The Eq. 5.5.2(a) stress trigger is 0.894 MPa for this geometry. For consistency, use diagonal reinforcement at every opening, including below the trigger. Eq. 5.5.2(b) supplies the shear term. The existing [project extension for moment and axial force](CHS457_COUPLING.md) uses V* = max(|V|, 2|M|/L) and As = 1,000 × (V*/sin θ + |P|/cos θ)/(1.74 fy). This equilibrium approximation treats either axial sign conservatively. It is a modelling assumption and still requires combined-action validation.
- The governing M5 left face at X6, floor 4, opening 8–10 m, case `ESM_ULS_E_X_NEG_PARALLEL_XEminus`, gives P = −1,037.84 kN, V = 3,712.98 kN and M = −3,635.79 kN·m. Required 13,186.75 mm², trial 14,476.46 mm² per diagonal. The largest MRSM ULS index is 0.88659. ESM SLS and MRSM SLS peak at 0.71829 and 0.69980. SLS here compares forces to the same strength and does not establish crack control. The separate IS initial stability sensitivity exceeds unity at 310 of 700 layout-position pairs, peak 1.34843. Annex B and IS shear reviews remain independent.
- Two faces × 46 cases × 100 positions × seven layouts give 64,400 face-case records. Each static result retains signs. For MRSM the bound is |preload| plus the CQC magnitude per component on that same face and load row. The six "maximum_abs" values are independent envelopes for context only. Torsion, transverse shear and out-of-plane bending remain recorded for separate interaction checks. No dynamic analyses were started.
- Annex A §4.3, pp. 67–69, Eq. 4.3.3 and §5.5. Use the [existing gross-to-core proxy](CHS457_COUPLING.md) with +40 per side. Required link areas are 176.40, 199.80 and 162.92 mm² respectively against 201.06 mm². Stagger successive overlapping sets by 25 along the cage. Row sets are 1–4, 4–7, 7–9 for CB1, 1–4, 4–6 for CB2 and 1–5, 5–9 for CBR. The 9 mm nominal stagger clearance and in-plane hoop areas alone cannot establish hook fit or concrete access. The D32 pitch remains outside the rotation regression range discussed in the [original study](CHS457_COUPLING.md).
- Annex A Table 4.3, p. 74, gives Ld = 36Ø here. Use 1.5Ld along the diagonal beyond each jamb and full Ld for horizontal opening trim. Fig. 5-1 distinguishes horizontal beam skin steel from the developed wall trim. Reserve eight Ø12 per side from 450 to 1,440 above the soffit at equal spacing, Ø12 perimeter ties at 150 from 100 to 1,900 across the clear span, with nominal cover 40. This is a proposed skin layout without strength credit. The separate opening trim provides seven Ø25 per jamb face over the storey and 6/5/4 Ø25 per edge face at head and sill over floors 1–5/6–13/14–25, with 900 straight development past the opening. Final cross ties, bends, terminations, top-floor sill/head and slab interfaces require a coordinated drawing.

## Why the anchorage stays open

Fig. 5-1 section A–A depicts a group width of at least b_w/2, or 300 mm here. This is a separate figure-detail check. The numerical area equation cannot resolve it. Each leaf beside the centred 28 mm wall plate is only 286 mm, and the preliminary straight diagonal envelopes in the beam are 128 or 142 mm. No plate was added to the coupling beam.

The plan projection measures from each exterior wall face. At 1–5 the 2 m boundary has Ø32 rows at 72 and 214 and two intermediate Ø16 per leaf at 143. The 4 m boundary has Ø20 at 62 and 224. Above 5 the 2 m rows move to 64 and 222. Above 13 the 4 m rows move to 60 and 226. The first Ø25 jamb trim at 186 sits 50 beyond the boundary zone. Even the shortest projected straight bar tip reaches more than 1,000 into the wall. The full first trim and the boundary rows therefore need checking. The model assumes vertical continuity through the intersected region. Splices, bends and local transitions require additional coordinates.

The proposed Ø32 bars run at 157 and 221. Their second column overlaps the inner wall row. Sweeping the plate gap in 1 mm increments while retaining space for the face reinforcement gives the **best projected bar clearances** of −23.0 mm at 1–5, −8.5 mm at 6–24 and −14.0 mm at the roof. A negative projection means bar overlap for straight continuous paths. Even omitting the trim in that sweep leaves overlaps. These are repeated common details, not 700 independent geometries.

A redesign would need to coordinate a wider diagonal group across the unplated span with paths on both sides of the plate at each end. Recheck the crossover, continuity, confinement, connector and wall boundary positions, development, splitting, joint actions and probable-strength effects before adoption. No changes to openings, plate, wall cages, ductility or NLTHA input are inferred from this screen.
