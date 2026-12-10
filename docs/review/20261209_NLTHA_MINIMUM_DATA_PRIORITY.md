# NLTHA minimum-data priority register (2026-12-09)

Status: SOURCE_CHECKED literature evidence only. SOFTWARE_ONLY on Linux. Nothing was run in ETABS or OpenSees, no model default changed, and no solver or test pass here is engineering acceptance.

Scope: what the deeper read of L150, L153 and L155 (then L139, L152, L154) adds to a full-setup NLTHA, mapped to `REQUIRED_MODEL_COVERAGE` in `components/model/readiness.py`. Reading depth is in `LITERATURE/MASTER_LITERATURE_INDEX.csv`; no paper is read in full.

## P1: blocks a full native run (literature cannot settle these)
| Item | Status | What is needed |
|---|---|---|
| Exported model folder (six files in `source_model_handoff.REQUIRED_SOURCE_FILES`) and the registered SeismoMatch A/B pair, identified by SHA-256 | Native, user data | Run `direct_existing_model.py --check-only` on Windows, then a 1 s trial, then the full record |
| FVD and BRB device card from ONE cited or certified source | The source ledger reports `NOT_IN_SOURCE` for devices | The user chooses one existing register source (for example Ozkaya, Zhou, Lak, Xue) or supplies test data; none of the 34 new papers is a certified RC-outrigger device source |
| Wall card | Already PEER 2015/12 Appendix B.3 (FSAM and SteelMPF) | Keep it. L150, L152, L153 use shell, MVLEM-3D or fibre walls, so mixing their numbers in would break the one-source rule |

## P2: settings the literature now corroborates (no change made)
| Item | Repo today | Literature read | Disposition |
|---|---|---|---|
| Inherent damping | 0.025, committed-stiffness Rayleigh on structural elements only (`damping_regions.py`) | 2.5 percent in L139 (modes 1 and 5), L150 (modes 1 and 9), L153 (modes 1 and 3); 3 percent in L154; L152 lowered 5 to 2 percent | Already consistent; keep. A test now ties the repo default to these values |
| Stiffness basis of the damping matrix | Committed (tangent-type) | L150 and L154 tangent; L153 initial | `DOCUMENTED_DISCREPANCY` among papers; repo agrees with the tangent group |
| Time integration | Not changed | L153 Newmark beta 0.25, gamma 0.5 | Reference only; confirm the native runner uses the same average-acceleration pair |
| Record count | One registered A/B pair | L139 uses 18 MCE pairs; L160 finds 7 enough for isolated structures only | The pair gate stays; a larger suite is a thesis decision, not an NBC 105:2025 rule |
| Slabs and diaphragm | Rigid diaphragm groups from ETABS | L153: elastic slab shells with 50 to 100 percent of gross inertia match nonlinear slabs for global response; omitting slabs mis-states shear. L150: rigid diaphragms can over-constrain beam axial deformation and an axial buffer element was used | Native check needed: confirm how the exported model treats slab stiffness and diaphragm axial restraint (`rigid_diaphragm`, `floor_slab_and_openings`) |
| Gravity and seismic weight | Full gravity is 1.0 D + 1.0 L only, with no seismic factor. Seismic weight follows NBC 105:2025 clause 5.2 (Table 5-1) | L153 uses 1.0 D + 0.25 L | Not transferred (`DOCUMENTED_DISCREPANCY`); a test checks no repo code reads that key |

## P3: optional or deferred
- Bar fracture (L155): Psi calibrated per wall from 0.17 to 1.79 over 23 walls; the fracture coefficients come from Zhong 2020, which is not in the inventory. No default is possible; deferred.
- Joint scissors model and slab effective width (L150, L151): relevant to frame joints, not to the thesis priority run.
- Outrigger-soil trend (L142) and Nepal hazard papers (L130-L133, L148, L149): context for interpretation, not inputs.
- L135 and the other method papers: sensitivity or fragility methods, not run inputs.

## What stays PENDING
Gravity, mass and modal checks against ETABS, the ETABS-OpenSees match, the first-step wall check, the 1 s trial and the full record are all NOT RUN. Solver convergence, ETABS equivalence and code acceptance are reported separately when they are run.

## User recommendations of 2026-12-09 (disposition)
Code and tests: `tests/test_user_recommendations_20261209.py`; helpers in `components/sections/modelling_validation_literature.py`.

| Recommendation | Disposition | Evidence |
|---|---|---|
| Rayleigh damping on RC elements only, never on FVD, BRB or rigid links | Already implemented: `damping_regions.EXCLUDED_ELEMENT_TYPES`, rigid masters get mass-only damping | Chopra and McKenna 2016 (L035) and Charney 2008 (L045) are in the inventory |
| Report Rayleigh and modal damping and their difference | New helper `rayleigh_modal_difference` (needs a native run for real modes) | Pure formula, tested |
| Tangent-stiffness Rayleigh as a sensitivity case (E-Defense, BEE 2023) | Kept as a sensitivity case; the committed-stiffness default stays | L150 tangent basis, read in part |
| FVD alpha 0.3 to 1.0 | Thesis bracket helper `fvd_alpha_bracket`. Altieri 2018 (L115, read in full) compares alpha 0.3 and 1 (30 percent lower summed damper force at 10 percent failure probability in 50 years). Tan 2014 (L116) uses an outrigger position of 0.51 in its example (an earlier note here called it a velocity exponent; that was wrong and is corrected) | Values Task 16 |
| Saxena 2023 for the range | Resolved: there is no separate 2023 paper. L058 (doi 10.1007/s42107-022-00507-y) was published online 2022-10-12 and in print in Asian Journal of Civil Engineering 24(2), 401-417, February 2023. Cite it as Saxena, Singh and Akbar 2022/2023 | Crossref |
| Tune C against Tan 2014 optimum before NLTHA | Solver and tuning helpers done (`tan2014_*` in `damped_outrigger_analysis.py`), checked against Tan Table 2. The thesis Cd needs core EI, mass per height, column EA, outrigger arm and position from the native model; for alpha below 1 convert with `equivalent_linear_cd` | Software done; thesis numbers pending model inputs |
| 7 to 11 record pairs, pulse-like subset (Baker 2007; Gunes and Ulucan 2019), one Kathmandu-basin record | Helper `record_plan_status`. Gunes and Ulucan is L114 (read in full). Baker 2007 (doi 10.1785/0120060255) was uploaded and read in full as L164; its Eq. 3 coefficients, 0.85 and 0.15 thresholds, early-pulse and 30 cm/s criteria are stored and the classifier helpers are coded. The wavelet extraction is not implemented. The soil-C matrix uses 8 pairs, inside the range | Thesis recommendation, not a code clause |
| NBC 105:2020 section 9.3.2 from a SlideShare copy | Not adopted. NBC 105:2025 is the only edition used in code (a test fails if active code cites the 2020 edition). Remaining 2020 mentions are provenance labels of values Lamichhane quotes, the 2020-edition comparison in the status register and old audit notes; they stay because they record where a number came from. Clause: 9.3.2.1 (three orthogonal pairs) | `nbc105_2025_audit.response_aggregation_rule` |
| Edition: no published NBC 105:2025 found | The thesis and repo cite NBC 105:2025; confirm the edition and clause numbers against your copy before submission | Open for the author |
| Novelty gaps (torsion, SSI, sensitivity or UQ) | Keyword screen of the 163-row index finds no outrigger paper with torsion, damped-outrigger NLTHA, or sensitivity or UQ in its title and keywords, and one outrigger-with-soil paper (L142). That supports a scoped statement only, "not found in the reviewed set". A claim about all Springer journals needs a proper search | Screen only |
