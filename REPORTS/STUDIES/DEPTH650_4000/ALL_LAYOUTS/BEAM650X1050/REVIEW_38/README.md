# Review 38 · Composite shear and member decisions

**Keep new starts paused.** The 42 completed P36 intervals cover three earthquake pairs in both orientations across M0–M6. These short histories do not validate the proposed 55 mm wall. No size is approved.

[Open the workbook](Depth650_Review_38.xlsx) · [Read the report](Depth650_Review_38.docx) · [Find the governing member in each layout](AllMembers.csv) · [Compare methods](MethodStatus.csv) · [Inspect every check](ReviewChecks.csv) · [Trace the runs](Windows.csv)

## How much shear did the plate carry?

At storey 2, Y12_Z4-8_X6-12 at z = 4 m, M5 Gorkha XY reached **32,558.54 kN at 47.4575 s**. Zero link shear at this cut throughout the motion permits a bound. The plate's largest positive force anywhere in the interval was 16,933.27 kN. The plate thus took **at most 52.01%** and the RC at least 15,625.27 kN at that instant. The nearby 47.465 s sample has a different total force. Using it as the actual peak would corrupt the split.

At the same pier, the later Chi-Chi YX recordings include the components at peak total. The M5 plate took 54.29% and M6 took 53.72%. These values apply only to those P36 states. At any cut use signed force equilibrium at one accepted time, V = Vplate + VRC + Vlink. An unknown link term stays with the residual. A ratio Vplate/VRC is converted to plate fraction using r/(1+r) only in a two-component cut.

* [Critical pier](CriticalPier.csv) tracks the same physical location. [High demand](HighDemand.csv) lists signed samples above 90% of peak magnitude. [Governing](Governing.csv) reports the worst cut in each interval, which may move.
* [Coverage](Coverage.csv) accounts for 15,750 peaks. There are 1,500 direct tuples, 1,048 saved states with matching times, forces and constant links, 756 with inseparable links and 12,446 without the needed simultaneous sample. Empty entries preserve unknowns. [All cut evidence](/docs/validation/20261229_REVIEW38/Wall/PeakLedger.csv.gz) uses record time for peak_record_s and elapsed time for sample_time.
* [Panel audit](PanelAudit.csv) verified 134,400 paired panel exports. RC and plate share four corner nodes. This idealization imposes compatible nodal motion but cannot establish cyclic connector slip or physical restraint. [OpenSees LayeredShell source](https://github.com/OpenSees/OpenSees/blob/master/SRC/material/section/LayeredShellFiberSection.cpp#L67-L87) explains through-thickness integration. [Wang et al. (2024)](https://www.mdpi.com/2075-5309/14/7/1972) found interaction between the two concrete panels, plate and studs. Their specimens cannot assign a universal fraction to these piers.

## Which resistance can be counted?

Use [AISC 341-22 §H6.5](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180) as a **conditional** concrete-encased web benchmark. Count plate shear yielding alone in this check. The [commentary](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=454) explains the lack of a reliable additive rule. Full required shear against the qualified plate is a resistance convention. Concrete still affects demand, stiffness, boundaries and force transfer. Demonstrate the system classification and eligible boundaries, H6.5c restraint, anchors, all-edge attachment, collectors, opening framing and foundation load path. If stiffening cannot be demonstrated, review F5.5 and AISC 360 G2. Do not transfer H7 double-face-plate rules to this single internal plate.

For this 6 m web and assumed Fy = 345 MPa the independent project demand 1.30 × |V| is 42,326.10 kN. Conditional LRFD resistance 0.90 × 0.60 × Fy × L × t increases from 40,240.8 to 61,479 kN. The original **1.051821** remains over. The **0.688464** result changes the denominator alone. The 335 MPa rows are yield-stress sensitivities, not test certificates. [Thickness calculations](Thickness.csv) include every pier length.

Separately, retaining the [NBC 105:2025 Annex A §5.2](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=99) RC stress reference on 0.8 × L × 545 mm gives 10,880.17 kN for M45. At the old raw total a hypothetical 55 mm plate must then carry 21,678.37 kN or 66.58% for that reference to be met. That threshold is neither an assigned force split nor a code-prescribed percentage. [Preview50 elastic ratios](../REVIEW_37/ElasticRatio.csv) give 52.63% ULS and 44.24% SLS at 55 mm. Neither predicts the actual nonlinear fraction.

[Stability](Stability.csv) uses the four-edge simply supported steel-only equation from [Metals 12 (2022), equations 1–4](https://www.mdpi.com/2075-4701/12/4/600). For the least favourable 6 m × 4 m rectangle the ideal elastic stresses are 104.22 MPa for 36 mm and 243.25 MPa for 55 mm. Compared with 207 MPa nominal shear yield, the latter depends on support at each floor. The 55 mm result at 8 m unsupported height is only 115.28 MPa. Verify actual restraint to 68,310 kN nominal web yield through a composite stability analysis. The elastic stress above yield is not usable resistance.

## Effects on other members

| Member | Result at available actions | Decision |
| --- | --- | --- |
| Typical beams and columns | 650 × 1,050 mm typical, column 1,300 square. M5 storey 1 column 60 governs Trial F at 0.93757. | Keep [Trial F schedule](../REVIEW_37/TrialF.csv) for comparison. Recheck second-order actions and joints. |
| Receivers | Four 1,168 square options at 0.99465 and 36 others 1,175 square at 0.96082. | [Parent IFC identifiers](Receivers.csv). Resolve anchorage, support geometry and congestion at 287 END, 295 START, 321 END and 331 START. |
| Coupling beams | 600 × 1,500 mm. The signed ESM estimate peaks at 0.986193. MRSM component bounds peak at 0.980459. Independent N and V maxima give a 1.317985 bound in P36. | Obtain coincident end actions. Reject the proposed Fe500 cage for release due to the 3 mm local link clearance. [Calculations](/docs/validation/20261229_REVIEW38/Coupling/README.md). |
| Braces | CHS 406.4 × 20 mm. Use the common 200 GPa, full workpoint, K = 1 reference for comparisons. The old 210 GPa model remains distinct. | A 22 mm wall drives both receiver checks above one. Validate connections, buckling, cyclic fracture and [force transfer](/docs/validation/20261229_REVIEW38/Braces/README.md). |
| FVD | Cd 5,200 kN/(m/s)^0.4, α 0.4. The 5,370/5,030 split lowers the peak force estimate while increasing storey 13 receiver loads. | Keep the original reference. Validate supports and device force, stroke, power, heat and cyclic capacity. [Dissipation and matching](/docs/validation/20261229_REVIEW38/Devices/README.md). |

The P36 NLTHA table contains 808 within-screen results, one exceedance, 380 elevated references, 119 within reference, 49 missing and 36 absent. The yielded bar and buckling references are separate from acceptance checks. Archived RC bar extrapolations outside the applicable stress range remain NO DATA. The 19 older over-limit Preview50 Cage17 summaries remain visible in [Sizing](Sizing.csv). Fixed Trial F checks cannot replace a revised building response. The independent 25% frame and all 54 [flagged joints](../REVIEW_36/Nodes.csv) require review.

## Traceability and retest

The actual taper is 55, 55, 50, 45 and 40 mm at storeys 1–5, then 36 above. The [28 IFC files](Revit.csv) contain 6,300 wall and plate pairs. [Revit IDs](/docs/validation/20261229_REVIEW38/Wall/Mapping.csv.gz) are keyed by profile, layout and pier. Parent geometry is unchanged. A uniform 55 mm trial would replace 55.5016 m³ of concrete with steel per layout relative to Trial F. Recalculate dead load, gravity, mass, cracked stiffness, torsion and periods together.

[ESM and 96-mode MRSM setup](ElasticSetup.csv) records Preview50 values for both axes. ULS ESM is a reference for this 99.6 m model. Confirm the mixed structural system and reduction factors against [NBC 105:2025](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=54). Keep [P36 and matched settings](../U55_AUDIT/Setup.csv) separate. That settings file records an earlier 40-window snapshot. For any future model verify the beam axial assumption, damping and time-step sensitivity and retain simultaneous signed forces at every accepted step. Separate diagnostic windows from full-duration record acceptance. The [14 matched tests](../REVIEW_37/MatchedJobs.csv) remain held.

[Reproduction instructions and data hashes](/docs/validation/20261229_REVIEW38/README.md)
