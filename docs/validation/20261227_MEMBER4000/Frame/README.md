# Member4000 · Ordinary concrete frame

This folder checks one reinforcement schedule across seven layouts. The 25 storeys are 4.00 m floor to floor. Ordinary beams are 800 × 1,050 mm, columns are 1,300 mm square, and the materials are M45 concrete and Fe550 reinforcement. Clear depth below a typical beam is 2.95 m. Bases, receivers, studs and anchorage design are outside the requested member study. The model assumes force transfer at the analytical joints. A satisfactory member ratio cannot establish local connection capacity.

## Results for the seven layouts

Each row below uses its own reinforcement selection. A row with zero flags still carries the connection and model limitations described below. Counts refer to locations in the shared reinforcement schedule, not seven copies of the same beam.

| Case | Beam zones flagged | Peak beam ratio | Peak column ratio | Peak beam stress, MPa | Stress with larger reaction at both ends, MPa |
| --- | ---: | ---: | ---: | ---: | ---: |
| M0 alone | 0 / 1,750 | 0.99983 | 0.84380 | 2.686 | 2.686 |
| Direct actions across M0–M6 | 0 / 1,750 | 0.99934 | 0.81386 | 2.687 | 2.687 |
| Nominal chevron imbalance | 0 / 1,786 | 0.99934 | 0.81386 | 3.869 | 3.983 |
| Capped adjacency | 0 / 1,786 | 0.99934 | 0.93757 | 3.870 | 3.983 |
| Uncapped adjacency | 28 / 1,786 | 1.10541 | 0.98483 | 4.422 | 4.422 |

No flagged ordinary columns or joint directions were found among the 450 columns and 900 joint directions in each branch. [NBC 105:2025 Annex A §§4.4.1.1–4.4.1.3](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=95) distinguishes concrete resistance from reinforcement required when joint shear exceeds that resistance. At level 12, the Y directions at nodes 1204, 1205, 1237 and 1238 need that check in both adjacency branches. The peak demand-to-concrete ratio is 1.043 in the capped branch and 1.115 uncapped. The required horizontal steel areas from Eq. 4.4.1.3 are 811 and 2,180 mm² respectively. The project counts 12,667 mm² over the joint depth. This relies on continuing the selected confinement through the joint and distributing the links as prescribed. Storeys.csv keeps the concrete-only ratio separate from the steel check.

The uncapped check flags both ends of 14 beams on levels 12 and 13. Assigning the larger reaction to both supports increases the count to 36 zones. The selected main steel has little reserve in the direct branches. The Corner25 envelope uses stronger links in 20 zones, including 16 at corners. For this envelope use EnvelopeLinks.csv in place of the support-specific hoop values. Links alone cannot bring a section exceeding the maximum nominal stress below its limit.

In the nominal imbalance branch, a 10% higher assumed tensile force with the residual proportion held fixed raises the support-specific maximum to 4.218 MPa. This flags 52 shear zones and 56 of 56 apex mechanisms checked across the common geometry. The higher-demand sensitivity remains unresolved.

## Which files answer which question?

| Question | File or folder | Interpretation |
| --- | --- | --- |
| What model was checked? | Common/Geometry.csv and Common/Inputs/Sources.csv | Layout, source hashes, frame counts and isolated frame equilibrium errors |
| How does the undamped reference behave alone? | Base/Direct | M0 with reinforcement selected for M0 alone |
| What if all seven share one frame schedule? | Common/Direct | Gravity, ESM, MRSM, isolated-frame actions and capacity design, before a specified brace imbalance |
| What changes under a nominal chevron imbalance? | Corner25/DirectPull | Shared schedule with revised orthogonal layers at the core corners and a nominal postbuckling assumption |
| How sensitive is the load transfer? | Corner25/DirectPull/PullSensitivity.csv | Fixed reinforcement and reactions, varying assumed tensile and residual compressive brace strengths |
| What if adjacent concrete members receive amplified actions? | Common/AnnexB and Corner25/YieldCap | Uncapped 2.75 and capped alternatives respectively. Each has its own bar selection. These are separate screens. |
| Can a column cage be reproduced? | ColumnCoordinates.csv and ColumnConfinement.csv in the relevant branch | Actual bar diameters, coordinates, lengths of confined ends and held tie pitches |
| Which beams are associated with the walls? | WallEnds.csv in each branch | Projected end faces at the wall. The P36 interface is an idealization. No drilling or hook detail is approved. |

### Reading the checks

Each model uses 49 saved result folders. Opposite signs are grouped into 25 gravity, static and spectral action sets. Another 16 sets test the isolated 25% frame, with and without P–Δ. One common schedule therefore covers 287 action sets. Simultaneous signs are preserved for static bending cases. Spectral signs are bounded component by component. Shear and torsion use absolute component envelopes. The rigid diaphragm idealization gives zero axial force for the ordinary horizontal beams. Member axial force under a flexible diaphragm is outside this check. The FVD host lines are omitted from the static lateral stiffness. CHS counts across M0–M6 are 0, 20, 0, 56, 36, 112, 72. Damper locations are 0, 0, 20, 0, 20, 0, 40 respectively.

Storeys.csv gives the controlling sections, joints and column cage counts for all 25 levels. LoadFamilies.csv reports the controlling members under direct actions for each family using the schedule named by its folder. The beam stress in that file excludes capacity shear and brace redistribution. Beams.csv includes the governing section checks, including capacity shear, torsion, and any specified imbalance. A factor of 1.05 is retained on the project's beam moment and shear demands. Shear reinforcement strength credit is limited to 415 MPa. Read max_pull_tau_MPa for the more conservative check with the larger reaction at both ends. The support-specific comparison uses the actual apex lever arms.

The nominal imbalance uses (1 − 0.30) × 345 MPa × π (406.4 − 20) × 20 mm² × 4/5. This is a project sensitivity. Expected tensile strength, compression buckling and postbuckling strength must be established for the specified tube before applying a code-based capacity hierarchy. An assumed 30% of nominal tension is not an AISC compression resistance. The larger force multipliers and zero residual case show the effect of that assumption.

Projected bar lanes and orthogonal layer clearances are dimensional screens. They exclude three-dimensional bends, hook development, couplers, wall cages and construction tolerances. Four percent is the maximum column steel ratio used in this screen. No branch provides approval for construction or validation of cyclic degradation. Beam links and column ties are reported separately from the nonlinear material definition.

## Why the uncapped beam check remains open

[NBC 105:2025, Annex B §1, p. 81](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=104) describes steel structures and lists steel moment frames and frames with concentric or eccentric braces. [Sections 6.1–6.2, pp. 93–94](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=117) address concentric braces and the adjoining beams and columns. For this sensitivity, we interpret Eqs. 6.2.1–6.2.2 as applying 1.1 × 1.25 × 2.0 = 2.75 to the seismic portion of axial force and bending, while retaining gravity. The printed §6.2 has no explicit brace-yield cap. The capped branch replaces 2.0 by the lowest brace yield-to-earthquake axial ratio on the relevant level, bounded between 1.0 and 2.0. At a member adjacent to more than one relevant level the larger applicable factor is retained. Current amplified values are 2.53520 and 2.75000. Only the ULS ESM and MRSM earthquake components of axial force and bending are amplified. The capped branch is a project sensitivity, and using it as the governing criterion would require a separate justification. Hybrid concrete outriggers are not expressly classified in this provision.

The amplified end moments increase the required beam flexural strength. The resulting capacity shear then controls the beam, even though its directly calculated shear is smaller. For beam 296 at its start on level 12, the M45 diagnostic cage gives 1,062.89 kN of analysis shear, 2,899.69 kN of capacity shear and 49.19 kNm of torsion. With d = 888.55 mm, the project stress is 4.422 MPa. Section 40.2.3 and Table 20 of IS 456:2000 cap this stress at 4.0 MPa for M40 and above. The table was checked in the BIS copy 456_2000_amd5_reff2021.pdf, printed pp. 72–73.

The beam with the most restrictive theoretical depth is 388 at its end on level 12. The following bound keeps the analysis actions, 5.05 m sway length, 1.4 capacity factor, 1.05 numerical margin, torsion and project reinforcement model. It substitutes the minimum required moments for the actual end capacities, which deliberately understates capacity shear.

1. The minimum sway component is 1.4 × max(5,635.62 + 4,299.43, 5,254.74 + 4,362.10) / 5.05 = 2,754.27 kN.
2. Add the 126.93 kN simple gravity component and apply the project factor of 1.05. With 84.724 kNm torsion, d must be at least [1.05 × (2,754.27 + 126.93) + 2 × 84.724] / 3.2 = 998.35 mm. The saved d is only 980.11 mm.
3. Even with a favourable 25 mm cover and 10 mm hoop, the centroid of each face must lie within 51.65 mm of the surface. BeamCageLimit.csv compares 15,625 top/bottom pairs per concrete grade. It permits one or two layers, each face using one diameter selected from 16, 20, 25, 28, 32, 36 and 40 mm. Ignoring through-column obstructions, the closest choice is eleven Ø32 bars on each face. Its bending ratio still exceeds one at both M45 and M50.
4. MixedCageLimit.csv checks a different, mixed-diameter envelope using the through-column bars of cages C and B at node 1237. Keeping the project's 25 mm projected clearances leaves three strips of 202, 130 and 202 mm. The search includes mixed bars from 12 to 40 mm, keeps adjacent gaps at least equal to 25 mm or the larger bar diameter, and leaves the three Ø16 bars per side unchanged. For bar distances y in mm from the face and y₀ = 51.6521 mm, the centroid constraint implies ΣA ≤ ΣA[1 − 0.07(y − y₀)]. Even the nearest second layer has a nonpositive term. Dropping all such terms therefore gives an upper bound. Maximizing the remaining sum in each strip gives 7,793.55 mm² per face. Even allowing all the steel to act at 0.87 fy tension about the compression edge and ignoring adverse concrete compression gives at most 4,258.45 kNm. Both demands, 4,362.10 and 4,299.43 kNm, exceed that bound.
5. These bounds apply to the stated geometry and retained assumptions. They do not rule out another column layout, changed side steel, an independently justified load path or a revised building analysis.

### Fixed-force alternatives

Common/AnnexB/BeamSensitivity.csv recomputes the flexural capacities and resulting capacity shear at every zone. It first reproduces the original 1,786 uncapped zones. Changing only the beam concrete to M50 raises the peak shear stress to 4.437 MPa and produces 32 local flags. Widths of 850 and 875 mm still have four local flags at M45. At 900 × 1,050 mm with M45 the peak becomes 3.933 MPa. The unchanged reinforcement violates the longitudinal steel screen in 572 zones. Adding minimum longitudinal bars and resizing links clears the included section screens on those same forces. Fixed900.csv gives the section calculations. The larger width still requires new mass, stiffness, gravity, earthquake, joint, reinforcement continuity and detailing checks. None of these alternative dimensions or materials was applied to the active analyses.

## References and limitations

- [NBC 105:2025, Seismic Design of Buildings in Nepal](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=83). Annex A §§4.1.2–4.1.3 and Figs. 4-3 to 4-5 address beam steel and links. Sections 4.2.2–4.2.3 and Fig. 4-7 cover columns. The equilibrium shear calculation uses the 4 m storey height. Section 4.3 uses the 2,950 mm clear column length. The selected end confinement is 1,300 mm at each end. Section 4.4 covers joint shear and relative strength. The project excludes the roof from the strong-column comparison in 36 directions. The steel-frame check in Annex B §6.2 is shown separately because its applicability to a hybrid concrete frame with outriggers is unsettled.
- IS 456:2000, Plain and Reinforced Concrete – Code of Practice, §§38–41 and Tables 19–20. The project uses a 4 MPa upper shear stress at M45. The tension-side biaxial extrapolation warrants separate review for highly stressed columns.
- [ANSI/AISC 341-22, Seismic Provisions for Structural Steel Buildings, §F2.3](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=123). This special concentrically braced frame provision is a reference for the imbalance sensitivity. It refers to expected compressive strength for the postbuckling bound. The thesis layout has no demonstrated SCBF classification.

## Reproduction

Use the same project checkout and OpenSees environment that produced Cases. From the project repository root, set F to the full path of this Frame directory. Keep Python assertions enabled. Each invocation must finish successfully. Reproduction overwrites only the corresponding frame outputs.

```powershell
python -B "$F/test_scope.py"
python -B "$F/test_families.py"
python -B "$F/test_frame.py" --integration
python -B "$F/orchestrate.py"
python -B "$F/families.py" Base/Direct
python -B "$F/families.py" Common/Direct
python -B "$F/families.py" Corner25/DirectPull
python -B "$F/storeys.py" Base/Direct Common/Direct Corner25/DirectPull Corner25/YieldCap Common/AnnexB
python -B "$F/beam_screen.py"
python -B "$F/beam_limit.py"
python -B "$F/column_screen.py"
```

All alternate branches share Common/Inputs quarter-frame archives. The optional --resume mode reuses these after a completed common direct check. The column_screen.py sensitivity exits without selecting alternate cages if the uncapped check has no flagged columns.

The input checks require current model and configuration hashes, 32 primary supports, the extra wall mesh support nodes, current gravity and signed analysis receipts and net concrete beside the plate. A change in member size, hardware mass, diaphragm behavior, support definition or eccentricity calls for a new compatible global analysis before repeating the frame design.
