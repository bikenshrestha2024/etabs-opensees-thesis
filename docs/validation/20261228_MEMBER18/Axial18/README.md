# M6 receiving beams under measured Loma Prieta rotations

## Decision

Retain the original M6 analysis as a labelled comparison. These replays do not establish a preferred stiffness or authorize a queue change. They show that the rigid diaphragm and the beam axial restraint together have a large effect at damper connections. A matched building rerun is needed to assess how changing the restraint redistributes load or changes damper work.

## Results

The 40 beam segments adjoin the 20 inverted-V damper apexes, with two 1.5 m segments per apex. Each orientation includes 20 segments at storey 13 and 20 at storey 25. The 3.8 m rise, common apex, beam direction and common diaphragm membership were checked against the model export. All other storeys are 4.0 m high. Beam sizes at these locations are 750, 800 or 850 × 1,050 mm and 1,100 × 1,150 mm. These are the original uniform 36 mm plate windows. Their results do not transfer to Taper17.

| Window | Peak axial compression at 0.00001 → 1.0 (kN) | Median increase factor in peak shear | Median increase factor in peak end moment | Original segments reaching bar yield |
| --- | ---: | ---: | ---: | ---: |
| XY, 4.355–9.855 s | 0.533 → 16,398 | 1.8555 | 2.0814 | 5 of 40 |
| YX, 4.355–11.855 s | 0.417 → 13,942 | 1.9254 | 2.0705 | 4 of 40 |

Factors divide the peak at 1.0 by the peak at 0.00001 for each individual segment before taking the median. Peaks need not occur at the same time or section. The vertical force in this table is the shear recovered from the two end moments in a fixed chord frame. Secondary local forces due to unrecorded end translations are excluded.

The original native end-bar recorder places all nine yield observations on storey 13. XY involves beam objects 287, 295, 303, 321 and 331. YX involves 287, 295, 321 and 331. The largest native ratios of absolute bar strain to yield strain are 6.993 at beam 287, tag 100397 in XY and 4.385 at beam 295, tag 100428 in YX. Inspect their cyclic rotations, shear, confinement and apex equilibrium. Yield alone cannot resolve member acceptance. The near-zero compression at 0.00001 reflects the axial release. It cannot certify that the diaphragm or collectors carry the apex force.

## Test design and checks

1. The replay verifies the M6 model, saved design hashes, original axial setting, section laws, steel, steel area, cover and confined fibre geometry against the saved metadata. Only completed M6 Loma Prieta trials enter. The storey tags and native beam identities are checked for each segment.
2. The saved history supplies four relative chord rotations at each sample. Both ends are on one horizontal rigid floor, so first-order net axial deformation is set to zero. The isolated local frame holds end translations fixed and applies the relative rotations directly. A ten-increment linear path to the first saved rotation approximates the gravity state. No new building gravity or dynamic solution is implied. The separately elastic torsional response is omitted. An uncoupled zero-length spring supplies a spare equation to the constraint solver.
3. The section factory and axial integration routines come from the same project. They use five force-based fibre stations. The 0.00001 case adds a compliant axial integration point. The 1.0 case omits that point and maintains the chord length. Neither setting scales the beam's entire bending stiffness. Storey displacements, wall load share, apex kinematics and damper work cannot respond to this imposed history.
4. The XY replay uses 276 samples from 2,273 accepted states and YX uses 376 from 3,231. The nominal sample spacing is 0.02 s. Against the saved samples the largest segment peak errors for 0.00001 were 0.049% in compression, 0.316% in shear and 0.047% in the larger end moment. Against all-step native envelopes the largest errors were 0.449% in shear and 0.232% in moment. Local signed trace discrepancies were larger, up to 4.99% in XY and 18.64% in YX, normalized by each channel's own peak. The largest YX discrepancy was the J moment of tag 100572. Unsaved reversals, path dependence and the approximate gravity prehistory limit interpretation of the 1.0 sensitivity.
5. End strain ratios in the replay use axial strain and curvatures at the extreme bar or core fibre coordinates. Native bar states are copied independently from Member_States.csv at the solver recording resolution. The native project core proxy uses the corner bar. The replay's core ratio uses the most compressed core fibre point. Neither ratio replaces a code verification or connection design.

## Files and reproduction

Run from the Git checkout with the same environment as the baseline. Supply the path of this script, the original M6 case folder and a dedicated output directory outside that case.

```powershell
D:/condaenvs/etabs_env312/python.exe -B ../outputs/Axial18/replay.py --case ../outputs/Depth650_4000/Cases/M6 --output ../outputs/Axial18
```

- `M6_Loma_Prieta_Axial_summary.csv` groups the two directions by storey and combined.
- `M6_Loma_Prieta_Axial_replay.csv` identifies all 80 segment-window pairs, sections, tags, source forces, peak times, errors and paired responses. Prefixes native, recorded, soft and held identify the all-step project envelope, sampled response, 0.00001 replay and 1.0 replay respectively. The comparison uses kN, kN·m, m, s and radians unless a header specifies otherwise.
- `M6_Loma_Prieta_Axial_samples.npz` contains XY and YX arrays. Get column names from the series_columns list in `M6_Loma_Prieta_Axial_sources.json`. The same JSON records run names and input hashes. Add record_start_s to elapsed_s for original record time.

## Method references

The axial buffer concept for beams under rigid diaphragms comes from [Barbagallo et al., Bulletin of Earthquake Engineering, DOI 10.1007/s10518-019-00723-z](https://www.iris.unict.it/handle/20.500.11769/374176). The project's internal integration point and its factor of 0.00001 are specific modelling choices. The cited paper does not validate this numerical value or this building. See the OpenSees documentation for the [rigid diaphragm constraint](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/mp_constraint/rigidDiaphragm.html), [force-based element](https://openseespydoc.readthedocs.io/en/stable/src/ForceBeamColumn.html) and [user-defined integration rule](https://openseespydoc.readthedocs.io/en/stable/src/userDefined.html).
