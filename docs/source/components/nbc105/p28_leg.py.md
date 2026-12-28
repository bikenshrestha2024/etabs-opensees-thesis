# P28 · ribs, brace ends and apex transfer

[Source](../../../../components/nbc105/p28_leg.py) · [Tests](../../../../tests/test_p28_leg.py) · [Earlier whole-building results](../../../validation/P28_LINEAR.md) · [Saved response gates](p28_history.py.md)

**All four details remain open.** The ideal linear axial area is the same. Shorter ribs do not demonstrate that the whole tube face stays stable after yielding. The joint and bare tube at the rib termination can govern even if the gross plated section is strong enough.

Run `python -m components.nbc105.p28_leg "../outputs/Common480_SHS350x16_R90x14_P28"` from this repository with the project environment. Results go under `REPORTS/ALL_LAYOUTS/P28_joint/Leg`. The reader starts no time histories and changes no source models.

## Gross section and local instability

The 350 × 350 × 16 mm SHS uses nominal sharp corners. Each 90 × 14, 70 × 18 or 84 × 15 rib lies at the centre of an exterior face. The paired option has two 45 × 14 flats at ±80 mm per face. All add 5,040 mm², giving 26,416 mm² over a fully ribbed section. The production and sensitivity calculations share the parallel-axis implementation. Sections.csv gives the two width checks. Unrestrained uses the full 302 mm code comparison flat. Restrained takes the largest clear gap between assumed line restraints and checks the rib outstand separately.

Panel.csv is a diagnostic elastic eigenproblem. It uses a 318 mm clear panel, 16 mm wall, 4,841.49 mm length, E = 200 GPa and Poisson ratio 0.30. All edges are simply supported. For each longitudinal half-wave count m = 1…80 use transverse sine series with 12 and 24 terms. If a = mπ/L, b = nπ/B and v contains sin(b x) at rib position x, solve Kq = σGq. The plate terms on each diagonal are D(a² + b²)² B/2 and a²Bt/2 respectively. D = Et³/[12(1 − ν²)]. Each rib adds EI a⁴ vvᵀ and A a² vvᵀ, using centroidal rib inertia. There is no eccentric in-plane coupling, torsional restraint or weld flexibility. This is the simplified sliding idealization discussed by Paul Seide, [NACA TN 2873, Langley, January 1953, introduction](https://ntrs.nasa.gov/api/citations/19930083733/downloads/19930083733.pdf#page=2). The direct solution of this simplified eigenproblem makes no claim to reproduce Seide's full one-sided model.

Even the bare panel eigenstress is 1,831 MPa versus 345 MPa yield. The elastic calculation passes beyond its valid range before instability. No strength credit follows. Establish whole-face buckling and residual strength using a validated material and geometric nonlinear shell or specimen model with corner radii, end restraint, initial shape, welding residual stresses, local rib termination, loading history and a mesh study. The existing fibre model represents global bowing.

## End stiffness and connection targets

Connections.csv uses the exported 210 GPa modulus only for the elastic stiffness comparison. For two identical end springs in series with k = EA/L, the effective stiffness is k/(1 + 2k/k_end). Assumed k_end = 18k and 6k produce 90% and 75% of k. They are research brackets. The tabulated stiffness of two gross comparison plates acting axially omits load spreading, bolts, welds, gusset flexure and RC joint deformation. The pair is not a calibration of either spring.

The primary project basis remains NBC 105:2025. The following are supplementary steel-frame diagnostics under LRFD. They do not classify an RC outrigger system as an SCBF.

- [ANSI/AISC 341-22 §§F2.3–4, printed pp. 9.1-69–71](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=123) supplies the expected brace targets. Use project Ry = 1.1 as a sensitivity pending product verification. T = Ry Fy Ag. C = min(T, Fne Ag / 0.877), where Fne uses expected yield, gross flexural buckling and full pin length as a screen. Both targets reach 10,024.87 kN. Using one leg in tension and 0.30C or zero in compression gives 5,508 or 7,868 kN vertical imbalance at a 3.8 m rise and 3 m horizontal projection. These actions require a separate joint and load-path calculation. Do not add them to a different envelope peak.
- [AISC 341-22 §§F2.5–6, pp. 9.1-72–76](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=126) requires consideration of connected section, tensile and compressive action, buckling rotations or flexure, and gusset transfer. The full 26,416 mm² assumes developed ribs. The Revit rib exclusion at ends interrupts this assumption. The two alternatives are exterior 400 mm plates of 40 or 45 mm thickness. Their gross-only yielding and weak-axis buckling comparisons use φ = 0.90, E = 200 GPa, r = t/√12 for each independently loaded plate, equal load split and effective lengths 150, 300 and 600 mm. No composite pair inertia is credited. The 45 mm pair has compression ratios 0.906, 0.933 and 1.048. Gross tension ratio is 0.897. The 40 mm pair exceeds unity in both measures.
- [AISC 360-22 §§D2, E3, J2.4 and Table J2.5, printed p. 16.1-132](https://www.aisc.org/aisc/publications/current-standards/aisc-360/) informs a direct shear check of the filler metal. Four hypothetical longitudinal 150 mm lines of 10 mm equal-leg fillet at assumed FEXX 490 MPa yield 0.75 × 0.60 × 490 × 4 × 150 × 10/√2 = 935,502 N. The target exceeds this 10.72 times. Actual plate overhang, weld access and throat geometry are unverified. Reject this transfer arrangement. The RC host needs its own load introduction and anchorage design. No metal grade, consumable, flange detail, net area, rupture, shear lag, block shear, rotation, toughness, local wall action or embedment is qualified.

## Reading the saved trials

Inventory.csv compares the seven pinned P28 models with available R84 and Apex siblings. R84 leaves frame topology, area, mass properties and non-braces unchanged. Apex preserves the M1 model and configuration fingerprints. Apex.csv compares actual bar and hoop records by segment to avoid false differences from changed zone grouping. At the snapshot, the two Apex attempts altered 20 segments on 10 spans each. They had no accepted completion. History.csv distinguishes attempts from completed windows and full records. Members.csv preserves project peak checks and side flags for validated attempts only. A future R84 completion requires its own matching reader. No R84 response is copied from R90.

Excursions.csv applies each candidate's limits to the original axial excursion with its saved clear length, using the [ANSI/AISC 342-22 Table C3.4 rectangular HSS analogy, pp. 38–39](https://www.aisc.org/globalassets/aisc/publications/standards/a342-22w.pdf#page=70). See also §C7.4a, Eq. C7-5 and Table C7.1, pp. 97–99. Direct fibre buckling calls for connection rotation verification where applicable. The concentrated-spring adjustment cannot by itself qualify this model. Plate width limits are project analogies to AISC 341-22 Table D1.1a. The tested paired stiffeners are outside the evidence used for the plain rectangular-HSS model.

| Detail | Kocaeli with line restraint | Chi-Chi with line restraint | Kocaeli whole flat | Chi-Chi whole flat |
|---|---:|---:|---:|---:|
| R90 | 1.872 | 1.743 | 2.536 | 2.361 |
| R70 | 1.181 | 1.100 | 2.512 | 2.339 |
| R84 | 1.626 | 1.514 | 2.529 | 2.355 |
| Twin | 1.217 | 1.133 | 2.518 | 2.344 |

These are peak shortening ratios using only two M1 ULS XY windows, 3.5 s and 5.5 s respectively. No reduction in measured stroke was assumed for a hypothetical end spring. Each whole-flat alternative exceeds unity on seven legs in each window. Only a new matched system response can assess a changed detail.

## Required overlap and base metal

Development.csv gives a **necessary length bound**, assuming that four independent straight fillet welds are accessible. AISC 360-22 §J2.2b(c)–(d), Eq. J2-1, printed p. 16.1-127, limits effective length for end-loaded longitudinal fillets. For actual length L and weld leg w take full length up to 100w, then L(1.2 − 0.002L/w) through 300w, then 180w. Invert the increasing branch to find the shortest length meeting the required throat strength with the same 490 MPa electrode assumption. A saturated case cannot meet the target even at 300w. The 8–14 mm comparisons do not guarantee that the joint preparation permits those sizes.

Assume four independent shear strips through the nominal 16 mm tube wall, with no holes. AISC 360-22 §J4.2, Eqs. J4-3 and J4-4, printed pp. 16.1-145–146, give shear yield and rupture comparisons. The equivalent gross area is 4 × 16 × L mm². The yield limit uses 0.60 Fy with φ = 1.0. Since no certified Fu is available the reader reports the minimum Fu to develop the target by shear rupture with φ = 0.75. At the 150 mm overlap the gross shear yield estimate alone is 1,987 kN. The minimum lap dimensions, independent shear paths, effective net area, HSS design thickness, heat affected zone and block shear require separate confirmation. Missing rupture strength cannot count as passing.

| Fillet leg | Minimum mm per end, F2 upper target | Minimum mm per end, saved Annex B target |
|---|---:|---:|
| 8 | Saturated | Saturated |
| 10 | 2,019 | Saturated |
| 12 | 1,382 | 1,894 |
| 14 | 1,149 | 1,445 |

Lengths round upward to whole mm. The second target uses the project's saved 12,531.09 kN comparison, verified against 1.1 × 1.25 × 345 MPa × 26,416 mm². NBC 105:2025 Annex B §§3.1(c) and 6.1.4, printed pp. 87 and 94, reference design plastic resistance. The saved nominal-yield basis is a sensitivity. No force sharing with bolts is credited. Neither this reference nor the supplementary F2 upper target proves the required design force for a particular connection.

At 3,567.4 mm clearance the optimistic zero-gap ceiling is 1,783.7 mm per end. An alternative geometric envelope leaves the middle quarter free, giving 1,337.8 mm per end. This reserve is a research constraint motivated by the built-up connector discussion in AISC 341-22 §F2.5b. It does not establish the detailing rule for a continuous fillet. Only 14 mm fits the F2 length bound within that reserve. None of the four sizes fits the larger comparison there. **None fits the 150 mm rib-free end.** Larger overlaps invade both rib continuity and the deforming brace length, and the 400 mm plate overhangs a 350 mm tube. Rework the transfer geometry and establish force development through the end, ribs, tube and RC host before using any of these lengths in a model.
