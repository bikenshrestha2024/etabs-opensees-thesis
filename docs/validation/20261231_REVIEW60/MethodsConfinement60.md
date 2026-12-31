# Trial 3 concrete confinement

**All seven models specify confined beam and column cores and confined wall ends.** The saved assignment records agree in the five completed windows checked here, M0, M2, M4, M5 and M6. The M1 and M3 checks use prepared inputs only. All seven use M45 concrete and Fe550 reinforcement. M45 is the grade, and the assigned unconfined cylinder strength is 36 MPa. Higher confined peaks do not change the grade.

## Where confinement applies

| Region | Strength used, MPa | How the model represents it |
|---|---:|---|
| Beam core | 38.913–58.222 | Concrete04 in 3,300 element pieces representing 750 beams, with 25 mm clear cover and Ø10–16 hoops at 75–300 mm by zone |
| Column core | 56.410–62.638 | Concrete04 in 450 columns, with 40 mm clear cover and Ø12 hoops at 75 mm or Ø10 at 60 mm |
| Frame cover | 36 | Concrete01 with peak strain magnitude 0.002 and zero stress at 0.006 |
| Pier ends | 51.368–62.131 | ConcreteCM in FSAM boundary panels, with 40 mm assumed cover, Ø12 hoops at 100 mm and 150–250 mm transverse grid spacings |
| Wall web | 36 | Plain ConcreteCM between the two boundary strips |
| Coupling beam | No separate confined peak | The 100 midspan shear hinges represent nonlinear response. The diagonal bars set the shear strength. The hoop schedule does not establish a separate confined concrete fibre law. |

The assignment labels in the general PEER material file include template strengths. The section audit uses the designed material ledger tied to each frozen reinforcement schedule. It checks the generic assignment file against its own binding separately. It also confirms the wall boundary map in that file.

The wall inventory lists 3,200 shells with an available boundary material. The actual placement check compares both edges and the mapped panel regions. Per completed case, **1,150 shells use the confined end law and 2,050 use the plain web law**. All 225 piers have two end zones, each 20% of the pier length. The panel ratios use 545 mm of net RC at storeys 1–5 and 564 mm above. The restraint calculation uses the gross 600 mm wall width. This idealization does not verify that the same physical restraint develops across the central steel plate.

## What the calculations establish

The audit independently reconstructs the confinement parameters using the frozen hoop diameters, pitch, cover, restrained bar diameter and transverse leg counts. It follows the project's rectangular approximation based on [Mander, Priestley and Park (1988)](https://doi.org/10.1061/(ASCE)0733-9445(1988)114:8(1804)), using the smaller effective lateral pressure in the two directions. It compares all 172 distinct frame schedules with FrameCores and checks all 181 declarations, including torsion variants, against the assigned frame pieces. Six end-zone material groups and two web groups cover the wall shells.

The project assumes a hoop ultimate strain of 0.06. Its separate limit estimate is 0.004 + 0.6 × (ρx + ρy) × 550 × 0.06 / fcc, with strengths in MPa. All compression strains in the tables are positive magnitudes. The minimum difference between the limit and peak strain is 0.002075 for beams, 0.000914 for columns and 0.002419 for wall ends. [OpenSeesPy Concrete04](https://openseespydoc.readthedocs.io/en/latest/src/Concrete04.html) receives the frame cutoff explicitly. The wall limit is a reporting threshold. The [ConcreteCM command](https://openseespydoc.readthedocs.io/en/latest/src/ConcreteCM.html) takes the peak and shape parameters without a separate crushing cutoff argument.

**Restraint geometry remains an assumption.** The core calculation infers a uniform perimeter count of 2 × (legs_y + legs_z) − 4. For 26 of 168 beam schedules, covering 1,366 pieces, that count exceeds the number of bars in the fibre section. Other schedules can have more actual bars than the proxy counts. The two-metre pier uses a 5 × 4 restraint grid, equivalent to 14 perimeter positions, against six scheduled bars per end. The four-metre pier has 14 inferred positions and 12 scheduled end bars. The six-metre pier has 16 inferred positions and 18 scheduled bars. Position counts alone do not establish effective restraint. These numbers represent the model inputs. Actual bar engagement, local restraint and the effect of the plate require separate verification. The audit does not replace concrete shear limits or axial design strengths with confined peaks.

## Saved strains and coverage

Strains60 compares each recorded compression magnitude with its own region's peak and limiting strain before taking the maximum. It uses Material_States summaries derived from sampled member histories. Frame strains use the section strain and curvatures at representative fibre locations. Wall strains use the first and last vertical panel readings. The maxima in different columns can therefore come from different pieces and instants.

No sampled confined region reached its peak strain in these five windows. Some unconfined beam cover exceeded peak strain in every window. The largest sampled cover compression, 0.00562567 in M2, reached 93.76% of the loss threshold. These observations cannot bound every integration step, establish full-record performance or settle member strength checks.

## Finding the beam zones

[BeamRestraint60.csv](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_60/BeamRestraint60.csv) identifies 682 zones on 342 unique beams. All seven prepared schedules have the same flags. The M0 map places 330 beams on storeys 1–11, ten at storey 12 and two at storey 25. The other zones are not automatically verified by this comparison. Check the actual supported bar positions at the hoop corners and cross ties before adopting a revised curve. The flags concern model assumptions and do not establish failure of these beams.

## Reproduction

Run confinement60.py from the repository root with one fresh output directory. The script reads the Review 57 register and frozen Trial 3 sources and opens completed histories only for the five listed layouts. It does not create an OpenSees model. Confinement60 gives the evidence level per layout. FrameCores60, WallZones60 and HeaderHoops60 describe the common schedules once. SourcesConfinement60 lists the source roles and checksums. Numerical evidence is for the thesis model only.
