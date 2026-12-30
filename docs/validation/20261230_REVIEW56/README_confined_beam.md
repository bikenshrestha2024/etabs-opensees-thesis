# Review 56 · Beam cover, core and hinge limits

**The revised M45 cages have no matched nonlinear response.** Their material parameters come from the project's actual `beam_section` and `frame_core` functions. The comparison columns beginning `M2_` come from the closed common Trial 1 M2 Loma Prieta XY interval. The 750 identities match across schedules. The reinforcement and cover differ.

|Parameter|Revised 750 beams|Saved M2 interval|
|---|---:|---:|
|Clear cover to outside of hoop|40 mm|25 mm|
|Concrete cube grade|M45|M45|
|Unconfined cylinder strength, MPa|36.000|36.000|
|Confined peak, MPa|53.734–76.528|38.913–59.781|
|Cover peak / loss strain magnitude|0.002 / 0.006|0.002 / 0.006|
|Initial concrete tangent, MPa|36,000|36,000|

The strength increase applies only within the hoop centreline. No increase applies to cover, beam shear limits, frame interaction capacities, coupling hinges or wall concrete. The CSV uses positive compression magnitudes and strain fractions. The corresponding OpenSees inputs are negative in compression. The [Concrete01 cover](https://openseespydoc.readthedocs.io/en/latest/src/Concrete01.html) falls to zero at 0.006. The [Concrete04 core](https://openseespydoc.readthedocs.io/en/latest/src/Concrete04.html) uses the same initial tangent as the cover, with the confined peak and cutoff taken separately.

## Assumptions that change the result

* The 35 revised cage types have symmetric top and bottom bars, four Ø16 side bars per face and four assumed side cross-ties plus the two hoop sides. The material mapping uses the recorded link diameter, pitch and transverse leg count. The hoop-centreline dimensions subtract twice the clear cover and one link diameter. The [project confinement calculation](../../../components/sections/mander_confinement.py) uses the [Mander, Priestley and Park model](https://doi.org/10.1061/(ASCE)0733-9445(1988)114:8(1804)). It approximates restrained longitudinal bars with one diameter and regular spacing. The main bar diameter enters the standard mapping even where the side bars are Ø16. Using Ø16 uniformly only in that approximation gives 53.296–75.695 MPa. Neither approximation confirms actual lateral restraint.
* Nominal transverse yield strength is 550 MPa for the material model. A separate 415 MPa sensitivity gives 49.911–69.063 MPa. The 415 MPa design credit in the beam force checks is unchanged. The M50 sensitivity uses 40 MPa cylinder strength and gives 58.011–81.791 MPa confined. All 750 proposed beams remain M45.
* With the project coefficient 0.6 and assumed ultimate hoop strain 0.06, the nominal peak strain ranges from 0.006926 to 0.013258 and the cutoff from 0.009536 to 0.016523. Every cutoff follows its own peak. The smallest difference is only 0.000637. The [OpenSees Concrete04 compression envelope](https://github.com/OpenSees/OpenSees/blob/master/SRC/material/uniaxial/Concrete04.cpp#L288-L306) retains 98.16–99.98% of peak stress at the computed cutoff and returns zero beyond it. This abrupt change warrants attention in any later nonlinear comparison.
* The project uses εcu = 0.004 + 0.6 ρs fyh εsu / fcc. Reducing the assumed hoop strain to 0.05 as a sensitivity gives a cutoff at or before the peak for **19 beams** in B17, B22, B24, B28–B31, B33 and B35. The greatest hoop strain required merely to reach the peak is 0.05607. The assumed hoop strain is not a measured property. No limit was clipped or extended.
* The [generic section builder](../../../components/nonlinear_time_history/designed_reinforcement.py) positions bars using a fixed 16 mm hoop allowance. The [frame comparison](frame56.py) carries forward actual link sizes from Review 55. The generic placement is 4 mm farther inward for 515 beams with Ø12 hoops and 4 mm too far outward for 30 beams with Ø20 hoops. The other 205 use Ø16. The vertical distribution of side bars also differs between the generic function and the detailed calculation. The core mapping itself uses actual link dimensions. A future mechanical pack must preserve explicit bar locations, side rows and link restraints before these strengths are used. This review changes no model.

## What was measured

The script checks the completed M2 run, model, reinforcement, material report, recorder index and signed envelopes by digest. All 3,300 beam segments reproduce the saved 89 beam section layouts through the archived bar pack and the same confinement mapping. The 296 core and cover envelope files contain 52,800 unique segment, material, end and corner combinations. The largest recorded cover and core stress magnitudes are 36.000 and 49.494 MPa. Each pressure and strain peak is an independent envelope, without an assumed shared time.

Beam 317 on storey 17 governs both strain comparisons. The cover reached 0.886162 of its loss strain. The core reached 0.004265452 against 0.008860969 for section 300025, a ratio of 0.481375. These ratios refer to the saved M2 sections. No revised material limit is applied to the old response. End-corner recordings do not establish the strains of all interior fibres.

For all 100 M2 coupling beams the recorded hinge capacities match 2 As fy sin α, with As per diagonal and fy = 550 MPa. The design strength equals 0.87 times that value. The [project hinge input mapping](../../../components/nonlinear_time_history/designed_reinforcement.py) uses the designed diagonal strength. The frame-core fcc does not enter that expression. This check leaves the diagonal transfer, confinement and cyclic response of a changed coupling beam open.

Run `python -B -X utf8 docs/validation/20261230_REVIEW56/confined_beam56.py` with the original closed files and `FrameBeams56.csv` in the study folder. It creates `ConfinedBeam56.csv` once and checks the bytes on later invocations. No OpenSees domain, worker or queue is started.
