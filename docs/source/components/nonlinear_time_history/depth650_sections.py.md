# Depth650_4000 confined RC sections

This module reads the former study with one 36 mm plate. Trial 3 takes its bars and plates from [the common bars of the trial](../../../validation/20261230_FINAL_SIZES/README.md).

[Source](../../../../components/nonlinear_time_history/depth650_sections.py) · [Tests](../../../../tests/test_depth650_sections.py) · [Fibre assembly](designed_reinforcement.py.md) · [Nonlinear runner](damped_outrigger.py.md)

This adapter is for the numerical M0–M6 comparison. The research selection is `Nominal/DirectPull`, with the nominal CHS imbalance and an earthquake factor of 1.0 on adjacent RC members. The separate [NBC 105:2025 Annex B §6.2 check, printed p. 94](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=117) remains an open design consideration. The returned design retains `approved=False`. Projected bar paths do not establish development, anchorage at the 500 wall faces, composite transfer, confinement performance or connection qualification.

## Preparing a design

Call `build_design(case, study_dir)` with a loaded Studio case and the study root containing `Cases`, `Done`, `ResearchBasis.json`, `Frame` and `MemberChecks`. It returns a JSON-compatible design. The caller stages that design, compares the stored and newly derived inputs, then enters `exact_sections(case, detail)` around the nonlinear RC driver. Run one case per isolated Python worker. The context temporarily changes process-wide section functions, bar grade and lintel settings. Concurrent or nested use is rejected, and the original settings are restored on exit.

| Source under the study root | Validation |
| --- | --- |
| ResearchBasis.json, Done and case files | Released branch, model and configuration hashes, seven layout identities, grade and section inventory |
| Frame/Nominal/DirectPull | Recheck and envelope hashes, beam segment assignments, outer and inner bar counts and depths, column coordinates and hoop schedule |
| MemberChecks/Common.json | 225 M45 piers with 564 mm concrete and a 36 mm embedded plate, 100 coupling beams and their diagonal bars |
| MemberChecks/Summary.csv and layout subfolders | Per-layout signed case identities, 49 combinations and active round braces. Damper hosts are excluded from the steel inventory. |

The only beam hoop schedule used for confinement is `EnvelopeLinks.csv`. It upgrades 16 of the 1,778 zones for the reaction envelope. The saved support checks still describe their original force cases. For every link pattern the adapter checks the provided area per metre, spacing, envelope status and original pattern. The 3,300 ordinary beam segments cover 750 spans. The longitudinal steel is distributed symmetrically within each layer at the recorded offset from the beam face. The adapter checks the centroid, total area and repeated fibres. The 450 square columns use each recorded perimeter coordinate of the nominal A or B cage with the verified bar area and tie arrangement.

## Coupling and walls

Each header is identified from its shell object and actual opening geometry. The diagonal area per direction is the count times πd²/4. The scheduled design shear in kN is 1.74 times the area in mm² times 0.550 times the sine of that header's angle. The nominal hinge resistance uses 2.0 in place of 1.74. See [NBC 105:2025 Annex A, Eq. 5.5.2(b), printed p. 79](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=102). The existing hinge planner accepts one angle per call. The adapter runs the planner for each distinct angle and selects the result by header ID. It verifies all 100 strengths. Elastic preview calls read no hinge demand.

The standard nonlinear wall builder retains responsibility for net concrete, P36 and wall-end materials. The 3,200 plated shell indices must agree with the pier geometry. The elastic and nonlinear wall meshes still require separate transfer checks. The study uses the established constitutive law shapes with Fe550 inputs. The grade assignment does not establish material qualification.

## Regression checks

Run `python -B -m pytest -q tests/test_depth650_sections.py`. Setting `DEPTH650_TEST_STUDY` to the local study root enables verification of all seven case releases. If saved smoke-test strengths are present, the tests also rebuild the header plans from those files. These tests perform no global analysis.
