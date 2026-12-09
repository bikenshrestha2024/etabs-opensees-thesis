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
| Gravity | 1.0 D + 1.0 L full gravity; NBC 105:2025 Table 5-1 seismic weight | L153 uses 1.0 D + 0.25 L | Not transferred (`DOCUMENTED_DISCREPANCY`) |

## P3: optional or deferred
- Bar fracture (L155): Psi calibrated per wall from 0.17 to 1.79 over 23 walls; the fracture coefficients come from Zhong 2020, which is not in the inventory. No default is possible; deferred.
- Joint scissors model and slab effective width (L150, L151): relevant to frame joints, not to the thesis priority run.
- Outrigger-soil trend (L142) and Nepal hazard papers (L130-L133, L148, L149): context for interpretation, not inputs.
- L135 and the other method papers: sensitivity or fragility methods, not run inputs.

## What stays PENDING
Gravity, mass and modal checks against ETABS, the ETABS-OpenSees match, the first-step wall check, the 1 s trial and the full record are all NOT RUN. Solver convergence, ETABS equivalence and code acceptance are reported separately when they are run.
