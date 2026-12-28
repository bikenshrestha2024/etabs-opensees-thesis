# R90 wall plate and reinforcement review

26 December 2026 · Research comparison · No design release

The 25 mm centre plate merits a complete demand analysis. Keep the original RC design as the reference. No plate resistance has been credited to the NBC, Annex B, IS or nonlinear acceptance checks. The alternatives below have not been applied to any running model.

## Same lateral forces, seven layouts

[Results by layout and direction](../../REPORTS/STUDIES/R90/Standalone/Explicit/Plate_static.csv) · [Original member checks](../../REPORTS/STUDIES/R90/Standalone/Explicit/README.md)

The direct OpenSeesPy experiment starts with the verified explicit coupling beam scripts. Every trial preserves the 600 mm wall envelope, existing openings, 32 physical foundations, beam transfer arms and brace layout. The steel covers the vertical wall mesh only. Each domain has 3,400 vertical panels after edge subdivision, including the pier extensions alongside the openings. There is no plate over a coupling beam, opening or floor. Each of 100 coupling beams retains two shear-flexible line elements and a centre joint. The linear model omits damper forces.

For each original ULS domain, recover the Rayleigh reference period and apply the same ESM floor forces in the bare and plated runs. Use X and Y with both signs of 5% eccentricity, first order and lateral load alone. The script checks global reaction balance. Sum the signed in-plane bottom nodal forces at the same pier before taking absolute values. For a 600 mm rectangular pier of length L, the plotted measure is |V_RC|/(0.8 L × 0.6) with consistent units. This is a shell force proxy. The full combination check also accounts for other actions and transfers. The two results should not be substituted for each other.

| Layout | X peak MPa, bare → plated | Y peak MPa, bare → plated | Individual increases out of 225 |
|---|---:|---:|---:|
| M0 | 2.712 → 2.031 | 2.794 → 2.022 | 1 |
| M1 | 2.804 → 2.070 | 2.817 → 2.038 | 0 |
| M2 | 2.715 → 2.033 | 2.798 → 2.024 | 1 |
| M3 | 2.872 → 2.113 | 4.066 → 3.035 | 2 |
| M4 | 2.754 → 2.045 | 2.815 → 2.037 | 0 |
| M5 | 2.913 → 2.138 | 3.888 → 2.844 | 0 |
| M6 | 2.772 → 2.056 | 2.823 → 2.042 | 0 |

The largest plated value occurred on the M3 centre Y line at storey 13. The maximum individual increase was 0.0102 MPa in M3 X. The comparison envelopes the two eccentricities for each pier before looking for increases. Peak locations can move. All 3,150 pier rows were summed back to the 700 storey cuts of a separate run. Signed bare RC, plated RC and steel totals agreed within 0.01 kN. Reference base shears matched the archived ULS ESM values within 0.01 kN.

Steel uses an elastic membrane and plate section with E = 200 GPa and ν = 0.30 on coincident ShellMITC4 elements. Full compatibility is assumed. Concrete stiffness is retained over the full width. Plate volume is 80.75 m³ per building. Replacing the same volume of concrete at illustrative unit weights of 78.5 and 25 kN/m³ adds about **4,320 kN**. The fixed-force experiment excludes this increment. Rebuild the section for displaced concrete, gravity, mass, P–Delta, periods, modal scaling, ULS and SLS before design use. Check redistribution to foundations, collectors, joints and braces. Detail restraint against buckling, cyclic interface transfer, anchorage to boundaries and base, welds, openings and plate terminations. Node sharing cannot demonstrate these capacities. A plate crossing the proposed diagonal anchor paths requires a coordinated detail.

## Claude's M1 trials

[Completed windows with input fingerprints](../../REPORTS/STUDIES/R90/Standalone/Explicit/Plate_windows.csv)

The earlier M1 design uses 30 mm at levels 1–5, 20 mm at 6–15 and bare walls above. The design and assignment contain 135 plated piers and 1,920 plated source panels. The later schedule specifies 25 mm on all 225 piers. Compared with the original common design, the wall rows differ only in the plate field. The nonlinear implementation uses J2 steel, Fy 345 MPa, no hardening, a layered plate and ASDShellQ4 with nonlinear drilling stabilization. That model and the elastic study above serve different purposes.

The reader verifies model and design hashes, sample times, complete pier coverage and recorded total-shear bounds. At each cut and sample it evaluates V_RC+links(t) = V_total(t) − V_plate(t). The residual includes connecting links. Independent absolute peaks cannot be subtracted. Sampling at 0.02 s can miss solver peaks. The table lists separate absolute maxima with the original rectangular area normalization. The last column reproduces a separate ratio from the trial's Wall_Coupling_Checks summary.

| M1 XY ULS | Window s | Total MPa | RC + links MPa | Reported ACI pier ratio |
|---|---:|---:|---:|---:|
| Chi-Chi | 5.5 | 7.677 | 7.232 | 1.491 |
| Kocaeli | 3.5 | 8.275 | 7.443 | 1.155 |
| Loma Prieta | 7.0 | 8.580 | 8.580 | 1.769 |

The highest remaining Chi-Chi and Loma Prieta values are at the first unplated storey, elevation 57 m. This supports investigating the termination. It does not establish causation. These are truncated diagnostics. No completed 25 mm history was available at the review cutoff. The earlier bare trials used different bars. No before/after nonlinear improvement or full-record pass can be inferred.

## Reinforcement decisions at unchanged dimensions

* [Beam decision](../../REPORTS/STUDIES/R90/Standalone/Explicit/Beam_decision.csv). Reject the enlarged symmetric face-bar trial at the 20 positions repeated in each layout. Capacity shear reaches 5.8401 MPa against the 4 MPa ceiling. The retained common reinforcement at these positions reaches 3.4474 MPa and maximum hoop utilisation 0.9955. Preserve the failed alternative in the audit. Retaining the original bars does not resolve the extra Annex B actions.
* [Four Y joints](../../REPORTS/STUDIES/R90/Standalone/Explicit/Joint_option.csv). Nodes 1204, 1205, 1237 and 1238 adjoin rejected beam trials. Under the retained schedule the minimum saved column-to-beam moment ratio is 2.2649. Count every side bar on both beams in tension and take no beneficial column shear. Required horizontal steel is 4,925.09 mm² against 6,283.19 mm² provided. The rejected trial would need 9,211.40 mm² including side bars. Eight effective D12 legs on 13 planes at 75 mm give 11,762 mm² as an area alternative only. Do not adopt it to justify the failed beams. Check joint confinement, bar positions and development separately.
* [Roof proposal](../../REPORTS/STUDIES/R90/Standalone/Explicit/Roof_option.csv). For 28 headers and 56 ends, use a trial of 32 D20 per diagonal, 4 × 8, at 10° with two overlapping D16 hoops at 50 mm. Check the larger of design shear and 2|M|/span with the project axial interaction. The axial extension to the code equation is a modelling assumption. The conservative common envelope peaks at 0.94100. Pairing axial action, moment and shear at the same end within each combination gives 0.93066. Replaying the shared combination function from 1abf2a4f changed peak member use by less than 0.000040 without changing outcomes. Each 187 × 367 mm cage has a 1,080 mm straight anchorage (1.5 × 36 bar diameters). After reserving 184 mm for cover, hoop, trim and gaps, the vertical margin is 15.8 mm. The least in-plane seat margin exceeds 848 mm. This envelope does not establish 3D clearance, cyclic behaviour, anchorage past a steel plate, or compatibility with pier steel. Recheck the diagonal angle and the changed cage in nonlinear calibration before adoption.
* [Boundary proposal](../../REPORTS/STUDIES/R90/Standalone/Explicit/Boundary_option.csv). Replace two D32 with two D28 symmetrically in each set of twelve bars per 400 mm of end zone. Keep the 0.2L end zones, original web and links. The ratio falls from 4.021% to 3.864%. The saved 4.021% is below the 6% ceiling. The smaller cage meets the practical target in all 315 screens. Peak linear use is 0.90583. This checks both bending axes, axial load, joint steel, wall shear and saved hoop provision. Recheck the actual arrangement, continuity, independent-frame assumptions and history envelope before changing bars.
* [Local proportions](../../REPORTS/STUDIES/R90/Standalone/Explicit/Opening_paths.csv). At each of 100 end piers per layout, 2,000/600 = 3.33. A strict local ratio of four needs 2,400 mm length or at most 500 mm thickness. Neither is compatible with the retained dimensions. A continuous 12 m wall line gives 20, but using that ratio locally requires a documented interpretation of the wall and its openings. A plate cannot change the dimensions. Local classification remains open.
* [Separate checks](../../REPORTS/STUDIES/R90/Standalone/Explicit/Outcome.csv). Retained Annex B sensitivity flags are 294 ESM and 122 MRSM. A different interaction trial leaves 42 ESM and 8 MRSM. Keep the IS shear sensitivity separate, including 344 MRSM pier and 348 MRSM coupling beam flags. Do not combine the best result from different cages.

## Reproduction

From the repository in the project Conda environment, pass the common study directory containing M0 through M6 and the separate plated M1 directory respectively.

```powershell
python -m components.nbc105.r90_plate_static "PATH_TO_COMMON_STUDY"
python -m components.nbc105.r90_plate_audit "PATH_TO_PLATED_STUDY/M1"
```

The first command needs reviewed explicit beam exports. It creates a timestamped report under REPORTS/ALL_LAYOUTS/Plate_static. In the direct GUI open the beam runner and choose **Wall plate · fixed forces**. Both linked Studio beam projects offer the same button. A missing or changed report stays hidden. **Open beam report** links the alternative reinforcement tables. The second command reads finished diagnostic windows only and saves the signed cut audit in REPORTS/M1/Plate_review. Neither command launches time histories.

## Design references and scope

1. Department of Urban Development and Building Construction, Nepal. *NBC 105:2025, Seismic Design of Buildings in Nepal*. Project edition, Annex A §4.1.3 pp. 61–64, §4.3 and §4.4.1 pp. 67–72, Eq. 4.4.1.3, §§5.1–5.6 pp. 76–80, Eqs. 5.2.1–5.2.4, 5.5.2(b) and Fig. 5-1. Annex B §6.2 p. 94 is reported separately. These RC provisions do not validate a composite steel plate connection.
2. Bureau of Indian Standards. *IS 16700:2023, Criteria for Structural Safety of Tall Concrete Buildings*, §7.2(d) for the separate initial P–Delta case and §8.5.8 for the separate shear screen.
3. American Institute of Steel Construction. [ANSI/AISC 341-22, Seismic Provisions for Structural Steel Buildings](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=179), §H6, concrete-encased steel plates. Review system eligibility, boundary members and connections. The first M1 plate trials used §H6 of the 2010 edition. They now follow this edition, with the same strength formula. Neither edition supplies a blanket strength addition for this RC core.
4. Xintao Wang, Yi Qi, Huafei Wang and Dingxin Chen (2024). [Study on the Shear Behaviors and Capacity of Double-Sided Concrete-Encased Composite Steel Plate Shear Walls by Experiment and Finite Element Analysis](https://doi.org/10.3390/buildings14071972), *Buildings* 14(7), 1972, §2 and Fig. 1. Specimen details and restraint affect shear behaviour. The percentages here are computed from the R90 models.
5. OpenSees documentation. [Elastic membrane plate section](https://openseespydoc.readthedocs.io/en/latest/src/elasticMembranePlateSection.html) and [ShellMITC4](https://openseespydoc.readthedocs.io/en/latest/src/ShellMITC4.html) define the elastic experiment. [ASDShellQ4](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/ASDShellQ4.html) describes the separate drilling formulation used in the nonlinear trial.
