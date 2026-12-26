# Fixed openings and 25 mm embedded webs

[Source](../../../../components/nbc105/p25_restraint.py) · [Geometry](../../../../components/model/p25_boundary.py) · [Tests](../../../../tests/test_p25_restraint.py) · [Prior full pier study](../../../validation/P25_H6.md)

**Elastic stability clears the numerical screen only if the surrounding frame supplies the assumed edge restraints. Connector qualification remains open.** A pair of coincident studs on opposite faces counts as two shanks for shear and one transverse restraint. Neither these plates nor these connectors may be superimposed on the prior full pier inventory.

## One tower, shared geometry for M0–M6

The two lowest clear tiers are 1,180 mm high. Each remaining tier is 1,480 mm. Eight X webs and nine Y webs per tier give 850 panels and 234,824 shanks per tower. The source of the coordinates is `p25_boundary.panels()`. `grid(width, height)` returns local positions from the lower, low-coordinate corner. Cells are centred with half a pitch at each edge. Use the same positions on each face of the central plate.

| Clear mm | Quantity | Grid per face | Shanks per web | Bare elastic Vcr/Vn | Fixed points Vcr/Vn | Average shear per shank, kN |
|---|---:|---:|---:|---:|---:|---:|
| 1250 × 1180 | 16 | 10 × 10 | 200 | 3.460 | 76.177 | 35.58 |
| 1250 × 1480 | 384 | 10 × 12 | 240 | 2.816 | 72.377 | 29.65 |
| 1550 × 1180 | 18 | 13 × 10 | 260 | 2.954 | 79.198 | 33.94 |
| 1550 × 1480 | 432 | 13 × 12 | 312 | 2.222 | 75.547 | 28.28 |

## Stability

The American Institute of Steel Construction, *Seismic Provisions for Structural Steel Buildings*, ANSI/AISC 341-22, [§§H6.5–H6.6, printed pp. 9.1-126–127](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180) sets the design requirements. The [commentary, Fig. C-H6.2 and §C-H6.6d, pp. 9.1-400–401](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=454) motivates the embedded frame concept and the two stability checks. The figure supplies no project dimensions. This supplemental review does not change the NBC system classification.

Use nominal Vn = 0.6 Fy t b with clear width b, Fy = 345 MPa, t = 25 mm. Uniform web shear and simply supported perimeter lines are assumed throughout. The transverse deflection basis comprises products of sines. The reciprocal largest positive eigenvalue of the stiffness-normalised geometric stiffness gives critical shear flow. Reflection symmetry covers either sign. A square bare plate recovers a shear coefficient near 9.34. Eigen residuals below 10⁻⁶ test the algebra only.

1. For overall elastic bifurcation, sum bending rigidities about the common midplane. For D(E,t,ν) = Et³/[12(1−ν²)], use D(Es,25,0.30) + D(Ec,600,0.20) − D(Ec,25,0.20). Es = 200 GPa. Ec takes 25%, 50% and 100% of 33.541 GPa as assumed stiffness sensitivities. The lowest ratio is 1,223.09. A thick-panel sensitivity adds 1/(S k²) to sinusoidal bending compliance 1/(D k⁴), with wavenumber k and assumed transverse stiffness S = (5/6) ΣGt. Its lowest ratio is 499.13. These very large elastic extrapolations depend on full compatibility. Cracking, yielding, separation and boundary flexibility intervene. The bare plate column removes all RC and point restraint credit while retaining the perimeter.
2. For local steel buckling impose w = 0 exactly at every stud station by projecting onto the nullspace of the stiffness-normalised evaluation matrix. Point rotations remain free. No RC bending stiffness enters this second problem. The last change from 66 to 88 vertical sine terms is below 0.025% across the four sizes. The finite Ritz approximation gives an upper estimate of the ideal elastic critical load. The point idealisation and short pitch relative to thickness limit accuracy. The large ratios give no post-yield strength credit.

## Shear and tension

Per §H6.6d(2), target the lesser expected web or RC shear. Expected RC shear is unknown. Use the full web target 0.6 Ry Fy t b, Ry = 1.1 for assumed Grade 50 plate, giving 7,115.625 and 8,823.375 kN. This upper target for collective shear does not bound individual concentration. Boundary design under §H6.3b separately requires the participating RC contribution. Continuous edge connections under §H6.6c remain essential.

The supplied *Specification for Structural Steel Buildings*, ANSI/AISC 360-22, 1 August 2022, §A3.6 and §I8.1 (printed pp. 16.1-11 and 113, PDF pp. 79 and 181), and §§I8.3a–e (printed pp. 16.1-115–119, PDF pp. 183–187) control the connector screen. The source file A360-22W-ewr.pdf has SHA-256 `8be03ce94864a99737c523b7b5b73a2eb4516eb51d1b966c66882d1d046c9154`. The seismic reduction comes from [AISC 341-22 §D2.8, p. 9.1-35](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=89). The 2022 check retains the earlier steel-only numbers. Their applicability is limited as follows.

- §I8.3 assumes actual composite action. A wall is outside the beam-slab scope of §I8.2. The diameter cap is 19 mm and 2.5 times base thickness. For normal-weight concrete under combined loading, the 180 mm overall length including the head exceeds 8d = 152 mm. The 32 × 10 mm head exceeds the 1.6d = 30.4 mm diameter minimum. The 4d–32d spacing range is 76–608 mm. Verify cover to ACI 318 under §I8.3e(a). The 59 mm minimum clear-plate setback is a centreline distance to steel, distinct from a concrete free-edge distance. Obtain AWS D1.1/D1.1M conformity evidence and certified minimum stud Fu. Here 450 MPa is assumed.
- Eqs. I8-3 and I8-4 give nominal shank strength FuAs = 127.59 kN. LRFD factors 0.65 for shear and 0.75 for tension, each multiplied by 0.75 for §D2.8, yield steel ceilings of 62.20 and 71.77 kN. With equal shear on both faces the largest shear fraction is 0.572. Loss of a face raises it to 1.144 at the lowest X panels and 1.091 at the lowest Y panels. The 5/3 interaction gives at least 53.13 kN tension headroom under the equal-share steel assumption.
- Every grid violates the isolated-stud spacing prerequisite 3h = 540 mm, independently of the 1.5h = 270 mm free-edge condition. Thus direct stand-alone use of Eq. I8-5 cannot qualify these cases. Where §I8.3c(a) is invoked, develop reinforcement on both sides of the breakout surface per ACI 318 and cap each nominal strength at the lesser of FuAs and the applicable anchor reinforcement strength before interaction. Otherwise use the applicable building code or ACI 318 Ch. 17. See also Commentary I8.3, pp. 16.1-467–469, especially Fig. C-I8.4 and the service cracking caveat. No bar path has been shown to develop the required force.

Section H6.6d(1) needs actual inelastic local buckling tension. Two independent sensitivities illustrate why that remains open.

- An initial stress-free first-mode bow e gives an elastic reaction equal to the peak unit modal multiplier at bifurcation times e × Vexp/(Vcr − Vexp). The largest coefficient is 6.10 kN/mm. This is a linear imperfection estimate.
- For a prescribed local kink use strip width equal to the pitch diagonal and half-wave length s equal to the smaller pitch. Assume compression N = 0.6 Ry Fy × t × strip width and two equal end slopes πe/s acting on one tensile shank. The transverse component 2N sin[atan(πe/s)] reaches 52.09 kN at e = 1 mm. At 2 mm all four steel interactions exceed unity. This is equilibrium for an assumed deformed shape. No amplitude, stress or wavelength has been proven to bound the actual inelastic response.

Spacing of 118–125 mm precludes isolated-anchor treatment. Check group breakout, pullout, pryout, splitting, reinforcement development, edge conditions, cyclic slip and combined demand under the adopted concrete anchorage provisions. Require qualified stud welding and access on both faces. As little as 43 mm separates the nominal head projection and flange. Check installation, cover, tolerances and reinforcement conflicts. A validated cyclic panel or nonlinear local model with measured imperfections, flexible boundaries, contact and slip is required before relying on the tension screen. No building analysis or NLTHA is run here.

## Alternative spacing and reinforcement

Grid_sensitivity.csv and Anchor_limits.csv contain independent scenarios. Only the reference grid informs the candidate model and coordination quantities. The assumed 2 mm bow and loss of one shear face are stress tests. The surviving tensile shank must still be on the resisting side. Unilateral separation, alternating cyclic action and loss of that tensile side are outside this arithmetic.

| Scenario | Shanks per tower | Peak one-face shear ratio | Peak one-face steel interaction at 2 mm |
|---|---:|---:|---:|
| Reference | 234,824 | 1.144 | 3.109 |
| Only the two shorter tiers denser | 237,108 | 0.960 | 2.959 |
| Rigid four-shank square, ideal 25% share | 266,400 | 0.844 | 0.949 |

The denser alternative uses 12 × 11 X and 15 × 11 Y stations per face for the 34 shorter panels. The first and last stations sit 59 mm inside the steel edges. Calculate peak tributary width as the larger of the pitch and the setback plus half the pitch. Use this width to increase the strip width and shear tributary area, retaining the shorter centre pitch for the assumed half-wave.

Spacing alone cannot clear this particular 2 mm kink model for one independent 19 mm stud. With shortest pitch s ≥ 76 mm, the pitch diagonal is at least √2 s. The resulting strip force is at least 100.82 kN at 76 mm and increases slightly as s increases. The steel-only tensile ceiling before shear is 71.77 kN. This lower bound belongs to the prescribed mechanism only.

The square trial uses 6 × 6 X and 7 × 6 Y stations. Each station centres a 78 mm square of four shanks per face. The smallest pitch exceeds 4d by 2 mm and the smallest setback exceeds 59 mm. The trial assumes one wider buckle per station and ideal distribution to a rigid group. Four individual studs do not ensure that distribution or prevent shorter local modes. Even with equal shear, the critical Y group permits at most 28.71% of station tension in one shank. A 30% share gives interaction 1.019. A real distributor would need design, independent testing, updated mass, contact and restraint analysis, and a new congestion review. No trial establishes safe performance with one face detached.

Anchor_limits.csv examines two developed bar legs per action per shank at an assumed 500 MPa. Each direction has independent steel. The area needed to reach the steel ceiling is 255.18 mm² per action. On the governing short Y square trial, two D10, two D12 and two D16 per action give combined one-face indices 2.131, 1.161 and 0.949 respectively. The last size merely reaches the shank ceiling. These quantities exclude development, bending, sectional congestion, cracking and installation checks. They are a force sensitivity with no reinforcement credited in the model.

## Reproduce

Call `components.nbc105.p25_restraint.write(out)` with a Path for the isolated Restraint directory. Panels.csv maps tags to the four size classes. Buckling.csv records the order sweep. Connectors.csv reports project assumptions and steel bounds. Tension.csv keeps the two bow hypotheses separate. Join by width_mm and height_mm. Every release field remains OPEN.
