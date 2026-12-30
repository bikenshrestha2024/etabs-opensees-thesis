# Unconfined strength and the confined column core

**The M50 comparison limits the specified unconfined grade. The confined core can exceed that value.** In the direct 50 MPa material sensitivity at S1, the core stress reaches 56.05 MPa at a compression strain of 0.001693. The theoretical peak is 92.52 MPa, attained at a much larger strain. Applying the peak to the entire column would overstate its contribution.

## Material definitions

The original [designed frame](../../../components/nonlinear_time_history/designed_reinforcement.py) uses Concrete01 for cover, Concrete04 for the core inside the hoop centrelines and Steel02 for bars. In the nine completed building intervals, the assigned columns are 1,300 mm square and carry **M45, 36 MPa unconfined cylinder strength, Fe550**. The code checks every assigned material against its section tag, steel law and cage. The historical mathematical core peaks range from 56.41 to 62.64 MPa. Maximum saved core and cover compression strains are 0.001692746 and 0.001797912 at column 985 in L5R40 M5 Kocaeli XY. The largest saved core compression stress is 39.16 MPa. These extrema have separate envelopes.

The [project conversion](../../../components/sections/concrete_grade.py) uses 0.8 times the specified cube grade. Thus the default M50 material has 40 MPa unconfined cylinder strength. The **direct 50** alternative sets the unconfined stress parameter to 50 MPa for S1–13 only, with initial tangent 50,000 MPa. It is an uncalibrated material sensitivity and the design comparisons still use grade M50. S14–25 remain M45 with 36 MPa unconfined cylinder strength. Cover is always unconfined.

The [proposed geometry](README_frame.md) extends 1,400 mm columns with 56Ø40 through S13. Upper columns remain 1,300 mm with 52Ø40 at S14 and 28Ø40 above. The calculation reproduces the project [Mander confinement functions](../../../components/sections/mander_confinement.py), [Mander et al. (1988)](https://doi.org/10.1061/(ASCE)0733-9445(1988)114:8(1804)), with 40 mm clear cover and eight effective Ø16 legs in each direction. As in the frame material routine, the effectiveness calculation uses eight restrained positions per face, giving 28 counted positions. All longitudinal bars enter the steel area and fibre calculations. Supplemental restraints receive no added pressure credit. The actual model uses the nominal 550 MPa hoop strength. The 415 MPa calculation tests lower effective stress, keeping the bars at Fe550. The code shear comparison retains its independent 415 MPa ceiling.

| Unconfined MPa | Pitch mm | Core peak at 550 MPa | Core peak at 415 MPa | Peak strain at 550 MPa | Cutoff at 550 MPa |
| --- | ---: | ---: | ---: | ---: | ---: |
| 40 | 75 | 80.15 | 72.53 | 0.012038 | 0.012126 |
| 40 | 65 | 84.72 | 76.47 | 0.013181 | 0.012870 |
| 40 | 60 | 87.41 | 78.81 | 0.013852 | 0.013314 |
| 50 | 75 | 92.52 | 84.14 | 0.010504 | 0.011039 |
| 50 | 65 | 97.61 | 88.45 | 0.011522 | 0.011699 |
| 50 | 60 | 100.62 | 91.03 | 0.012124 | 0.012091 |
| 36 | 75 | 77.31 | 69.74 | 0.013475 | 0.013124 |
| 36 | 65 | 81.81 | 73.68 | 0.014726 | 0.013948 |

**Review the cutoff first.** [OpenSees Concrete04](https://github.com/OpenSees/OpenSees/blob/master/SRC/material/uniaxial/Concrete04.cpp#L288-L306) follows its compressive envelope up to the limiting strain and returns zero beyond it. The project estimates that limit as 0.004 + 0.6 ρs fyh εsu / f′cc with εsu = 0.06. This closed form is a project assumption. At 550 MPa, 238 of the 450 proposed columns reach cutoff before the theoretical peak in the default mapping. Using direct 50 below S14 leaves 234, including the 18 S13 columns. At 415 MPa, six upper columns still have that ordering. The continuous increase in computed peak stress with tighter hoops does not imply a usable descending branch. The script verifies monotonic ascent through the earlier limit and increasing stresses at fixed strains of 0.001, 0.002 and 0.0035. The neutral threshold for εsu in the direct 50 S13 card is 0.060247. This threshold is a diagnostic and supplies no basis for increasing the assumed strain. No material setting was changed.

## Equal-strain and concurrent comparisons

At the historical core strain maximum, applied uniformly for comparison, the proposed S1 section takes 127,851 kN in the direct 50 case. The gain over the same unconfined section is 10.15%. For the standard 40 MPa input the corresponding figures are 108,737 kN and 11.39%. Uniform strain is a reference loading. It does not describe the measured strain distribution or a sustained-load rating.

The following S1 comparison fixes the maximum outer compression strain at 0.002. Each entry combines its own 18 columns over nine intervals and 431,496 synchronized states. Column 1075 in L5R40 M5 Kocaeli YX governs the proposed confined moment ratios.

| Unconfined MPa | Core | Hoop stress MPa | Uniform axial force kN | Peak axial ratio | Concurrent moment ratio |
| --- | --- | ---: | ---: | ---: | ---: |
| 40 | Same as cover | — | 103,724 | 0.47764 | 0.74590 |
| 40 | Confined | 415 | 118,239 | 0.41901 | 0.70280 |
| 40 | Confined | 550 | 120,987 | 0.40949 | 0.69425 |
| 50 | Same as cover | — | 122,620 | 0.40404 | 0.63247 |
| 50 | Confined | 415 | 138,254 | 0.35835 | 0.61010 |
| 50 | Confined | 550 | 141,456 | 0.35024 | 0.60376 |

The comparison uses the [Concrete01 envelope](https://github.com/OpenSees/OpenSees/blob/master/SRC/material/uniaxial/Concrete01.cpp#L315-L331), Concrete04 envelope and virgin [Steel02 branch](https://github.com/OpenSees/OpenSees/blob/master/SRC/material/uniaxial/Steel02.cpp#L340-L349) with E = 199,947.96 MPa, hardening ratio 0.02 and initial curvature parameter 20. The discrete section uses a 16 × 16 core, two cover layers and the actual bar coordinates. For each orthogonal axis the calculation varies the opposite surface strain from −0.025 to 0.002 over 1,401 points. Compression is positive. It checks that force increases monotonically before interpolating each uniaxial moment at the concurrent column axial force. The reported moment ratio is (|My| + |Mz|) divided by the smaller of those moments. It is a linear interaction reference at a specified strain. It does not reproduce a full biaxial cyclic surface or the code PMM check. No NLTHA was run.

**Bar displacement matters.** The table removes concrete stress at bar locations. The model's rectangular patches occupy the entire section with steel fibres added on top. For the prior M45 sections the comparison peaks at 1.02313 after removing displaced concrete and 0.97517 using the model overlay. The governing column is 985, Kocaeli YX. Retain that difference. The M50 alternatives change both geometry and concrete, so use the paired unconfined rows to isolate the confinement effect.

The [independent frame study](README_frame.md) still governs code comparisons, shear, gross stress, reduced strain references and unverified changes in load path. No gain in confined strength is applied to the 0.40 fck gross reference. Coverage is limited to synchronized base reactions for the moment comparison. The historical material envelope review covers all 450 columns. No matched revised M4 or M6 building result is inferred.

## Reproduce and audit

From the repository root use the project Python to run `docs/validation/20261230_REVIEW56/confined_frame56.py ../outputs ../outputs/Study56/Review`. The script checks existing tables field by field. Adding `--write` creates missing tables alongside the previously verified FrameColumns56.csv and FrameTransition56.csv. Inputs are the archived material and design bindings, signed support reactions, native peaks and geometry. No solver is imported.

- `ConfinedFrame56.csv` compares the seven distinct candidate cages and pitch groups under applicable strength assumptions. Filter by input path and hoop stress before counting members.
- `ConfinedStrain56.csv` shows equal-strain comparisons at the largest archived core strain and the hoop strain needed for cutoff to coincide with peak.
- `ConfinedRecorded56.csv` lists the four historical section assignments for each of nine intervals and peak file identities.
- `ConfinedBase56.csv` separates the 14 material and concrete-area variants for each of 162 member-interval pairs. The rows reuse the same force histories.
