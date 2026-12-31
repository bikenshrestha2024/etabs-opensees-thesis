# Trial 3 • Review 62

**Keep the current model under review.** All 102 original screens are within their project limits. There are separate exceedances in axial load, plate interaction, combined coupling actions and brace forces. A screen count alone cannot decide acceptance.

[Open the workbook](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_62/Trial3_Review62.xlsx) · [Read the report](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_62/Trial3_Review62.docx) · [Compare all layouts](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_62/Decisions62.csv)

This is a frozen review of the five completed XY windows in Reviews 58–60. There are 13,868 saved states. M0 and M4 used Loma Prieta, M2 used Kocaeli and M5 and M6 used Gorkha. M1 and M3 Gorkha were running at the cutoff. Their history fields remain empty or marked pending. Different motions confound direct comparisons between layouts. No solvers ran for this audit. All windows are short parts of records.

## Which strength applies

All seven inputs specify M45. The project applies 0.80 to the 45 MPa cube strength to obtain a 36 MPa plain material input. The M50 ceiling applies to cube grade. The recorded beam and column cores and confined wall end regions use cage-dependent curves. The four column cages give 56.41–62.64 MPa at peak. Cover and ordinary wall webs retain plain properties. Concrete confinement gives no additional steel yield credit.

| Check | Finding and interpretation |
| --- | --- |
| Columns | Reported confined P–M–M reaches 0.94213 at M0. The 21 ends above the design interaction reference have 279 simultaneous flagged states. None of those columns also exceeds the axial reference in its window. Confined peak times and exact interaction interpolation remain unavailable. |
| Axial reference | The project comparison with 0.40 fck Ag flags 198 of 2,250 member occurrences. This is a factored-design comparison at recorded forces. Even 1,400 mm square with M50 at fixed forces leaves 14 M5 and seven M6 occurrences above 39,200 kN. A different model would change forces. |
| Location correction | The historical sampled axial summary borrowed the column governing another quantity. The member envelope gives 0.764051 of plain 0.80 P₀ for M5 column 1009 at S2. The historical sampled value of 0.76349 lacks its own verified location. The updated exporter leaves absent locations empty. |
| Joints | The supplemental link ratio reaches 0.331287 without beam confinement uplift, or 0.960917 including extra side bars at Fe550. M4 S13 X governs, above column 149. The 415 MPa sensitivity reaches 1.273504 above unity in four directions per window. Each window has 864 nonroof bounds and 36 roof directions without reversal bounds. There are no direct joint shear or distortion histories. |
| Restraint | The conditional fixed-strain limits give maxima of 0.97250 for beams and 0.32225 for wall ends. M2 beam compression can already lie beyond the peak of the reduced-restraint curve. The check requires an effective outer hoop in both directions. Wall tie continuity across the central plate remains unverified. |
| Receivers | 770 beam zones lack the face bar count required by the assumed hoop arrangement. Another 554 lack exact paired tangent lines in T3 and 558 in the revised schedule. This geometric test depends on the selected arrangement. The six-leg revision at S13 has no recorded nonlinear response. |
| Coupling | 382 of 500 headers exceed the combined nominal comparison at sampled states. M0 beam 715 at S8 governs at 1.26462. The separate rotation ratio reaches 0.22147 on beam 832. The 1,920 mm transfer length still needs an applicable Fe550 development check. |
| Braces and FVD | Brace force references reach 1.08784 in compression and 1.02181 in tension. M2 governs the damper margins at 0.87665 for force and 0.32752 for stroke. Retain the tested common Cd 5,200 and α 0.4 where installed for these comparisons. No device qualification follows. |

## Plate and wall

The 600 mm wall includes the continuous 55 mm plate at S1–5 and 36 mm above. At a signed wall cut, RC, plate and jamb-link resultants sum to the total. Subtracting the steel alone leaves both RC and link forces. See [Review 61](../20261231_REVIEW61/README.md) for the signed partition and the distinction between a pier demand and the concrete-only reference. Composite action without slip is a model assumption.

The plate comparison at 0.9 Fy reached **1.496981** in M2 over all saved steps. The earlier sampled value was 1.496583. At the assumed 1.1 Fy, the sampled maximum is **1.072198**. Both use the same recorded model. This sensitivity changes the reference strength only. The material definition uses J2 plasticity with Fy = 345 MPa.

At each cut let U be the maximum original interaction including shear. At any one time let a = |M| / Mp and b = (N / Np)² using the simultaneous shear-reduced yield stress. Then a + b ≤ U. At the higher yield reference the terms scale by q and q² where q is at most r = 0.9 / 1.1. If A bounds a from the recorded absolute moment and shear maxima, the combined expression is bounded by r² U + (r − r²) min(U,A). The shear-only branch scales by r. Independent maxima provide an upper bound only. Each lower bound uses one simultaneous signed row of the 13 published extrema per cut.

Of 1,875 cut comparisons at 1.1 Fy, 1,872 have an upper bound at or below one. M2 X6_Z0-2.5_X6-8@0 at 4.3425 s demonstrates an exceedance. Two further cuts straddle one, in M0 and M2. The full 0.9 Fy envelope flags 29 cuts. Yielding, strain, shear and loss of stability are distinct checks.

[ANSI/AISC 341-22 §H6.5](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180) requires evidence of plate stiffening for the corresponding encased-wall shear provision. As a restraint sensitivity, the elastic long-strip expression 5.34 π² E (t/b)² / [12(1 − ν²)] with E = 200,000 MPa and ν = 0.30 reaches 0.6 Fy at ideal simply supported widths of 2,458 mm and 3,756 mm for the 36 mm and 55 mm plates. See the [JRC worked example, Annex A.3 coefficient](https://publications.jrc.ec.europa.eu/repository/bitstream/JRC68415/reqno_jrc68415_bridge_design_to_eurocodes_-_worked_examples_-_lbna25193enn%5B1%5D.pdf#page=158). This idealization omits yielding, axial load, local support flexibility, slip and damage. A row of discrete studs does not establish line support. The 55 mm stud and weld change on the work board has no effect on the saved model. The actual composite buckling check remains open.

## Joint assumptions and use

Use [NBC 105:2025 Annex A §§4.3–4.4](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=92) with the specified grade for the nominal joint shear comparison. The audit retains the narrower beam width and checks both senses. It bounds the adverse column term using the upper column’s I-end transverse shear envelope. The lower bound on available area assumes continuation of the weaker adjacent tie cage through the depth of the shallowest beam. The side-bar sensitivity includes the heavier half of each beam end. The four sensitive S13 X joints are above columns 9, 29, 129 and 149. The highest required effective tie stress is 528.50 MPa. A nominal assumption of Fe550 does not verify tie fit or the full effective stress. The roof moment waiver supplies no shear history. See the [Mander model](https://doi.org/10.1061/%28ASCE%290733-9445%281988%29114%3A8%281804%29) and [Review 60 methods](../20261231_REVIEW60/MethodsConfinement60.md) for confined peak and strain assumptions.

In the Live trials window open **T3 · Interaction and joints**. Amber indicates a ratio above one or a flagged count. This saved comparison is independent of running jobs. Both Studio editions expose the report pair through Reports and sources. Revit exchange geometry and model inputs are unchanged.

From the repository root, run `python -B docs/validation/20261231_REVIEW62/verify62.py --rebuild --objects .` with assertions enabled. The 13 tables regenerate in a temporary directory from published evidence. The optional local Git check verifies original Review 57 files and the reviewed GUI successor. A Downloads copy can use the checkout path for `--objects`. See [source notes](../../source/docs/validation/20261231_REVIEW62) for the Office generators.
