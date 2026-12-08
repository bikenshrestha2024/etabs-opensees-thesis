# 00 — Nonlinear thesis acceptance and evidence gates

Study: asymmetric high-rise RC frame/core with seven baseline/outrigger variants M0–M6; levels 3,5,7,9,11 are candidate investigation positions, not verified geometry. Reproduce fixed-base source before optional SSI studies.

The [thesis workflow and evidence index](00_THESIS_DELIVERY_INDEX.md) locates the current Storey 3/25 evidence, native run and comparison resources. Apply this acceptance register when interpreting those outputs.

| Gate | Requirement | Block / invalid result |
|---|---|
| G00 provenance | ETABS export checksum; code commit; solver package version; source file locations | V156/current runtime mixing or missing model SHA |
| G01 input geometry | Story grid and heights; wall openings/edge regions, reinforcement schedule; column/beam and slab sections | Nominal/template reinforcement not source-verified |
| G02 gravity and mass | DL/LL load pattern; gravity reactions and P-Delta, mass source, rigid-diaphragm compatibility | Force imbalance, support/diaphragm conflict, double-counted mass |
| G03 modal | Eigen residual, positive modes, mass participation, ETABS period comparison, model stability | Hung eigen solver or inconsistent effective stiffness |
| G04 materials | Concrete01/02/CM, Steel02/MPF and FSAM tests with actual specimen protocols | Cited formulation mistaken for a calibrated building input |
| G05 walls | Independent panel cyclic test, 3D core openings, coupling beams, confinement and wall orientation | First-step X-only nonfinite wall response unresolved |
| G06 devices | FVD force-velocity-stroke and energy; BRB axial, overstrength and fatigue; explicit connection stiffness | Generic core/truss without actual device qualification |
| G07 transient | Complete record, clean accepted states, step convergence, XY/YX, orientations and ULS/SLS excitation | 0.005 s trial, partial record or native process crash |
| G08 performance | Edge/center drift, torsion, roof displacement, base shear, accelerations, residuals, frame/wall strains, device energy | Missing responses or invented member criteria |
| G09 variants | M0–M6 same source masses/geometry/seismic input with documented controlled outrigger changes | Comparison confounded by changing other variables |
| G10 approval | Independently reviewed member/performance acceptance limits and numerical validity | Case status upgraded by a string transformation |

## Do not equate different completion statuses

COMPLETED_TRUNCATED_TRIAL means short numerical investigation only; COMPLETED_EXPLORATORY_RECORD means the exploratory runtime reports the full duration but is not benchmark validation; COMPLETED_FULL_RECORD is an assessment evidence schema and must not be assigned automatically without matching traceable inputs and quality gates.

## Archived first-step wall investigation

V168 diagnostics indicate a zero-motion first step succeeded but Kobe X-only failed at t=0.005 s. Post-failure nonfinite wall outputs appeared at solver tags 110280 / 112778 (AREA:354 / AREA:482). Because observed after solve failure, treat as localization clues, not known initiation points. Run independent wall cycles and fresh ZERO/X/Y/XY probes with consistent material and solver configuration.

## Acceptance references

Use R10 for NBC code interpretation, R01–R04/R12/R13 for wall/model experimental methods, R05–R06 for FVD hypotheses, and R07–R09 for brace investigations. See [source register](00_RESEARCH_REFERENCES.md).


## 2026-11-15 conditional outrigger diagonal model decision (not a passed gate)

**Researcher-adopted working assumption:** retain ETABS pin-ended steel *diagonal* members for the comparative steel outrigger truss configurations, as a **provisional two-force idealization**. This preserves the current model but does not physically establish the connections are pinned. Do not hinge all chords, RC frame members, shear-wall connections, belt/cap transfer components or FVD/BRB links by inference. Detailed basis and CTBUH guide/book-paper citations: [DB-OUT-2026-11-15-01](../REVIEW_MAIN/00_MODEL/20261115_PROVISIONAL_HINGED_OUTRIGGER_BRACE_DESIGN_BASIS.md).

- **G01** still requires exact source `GetReleases`/member-role and truss geometry, real top/bottom chord path, and connection/drawing evidence.
- **G03** still requires source-matched frequencies and elimination of mechanisms/rotational zero-energy modes under the released elastic beam idealization.
- **G04/G06** still require cyclic buckling/fracture and BRB/FVD calibration and connection-stiffness sensitivity; an exploratory `corotTruss + Steel01` is NOT certified nonlinear behavior.
- **G09/G10** still require comparable M0–M6 controlled variants and defined acceptance criteria. The reviewed nonlinear hinged-brace gate **must remain fail-closed** until a physically justified formulation is tested.

**Status:** `PROVISIONAL_DESIGN_BASIS`, not `VERIFIED_MEMBER_CONNECTION`, `NLTHA_READY` or `CODE_ACCEPTED`. No legacy outputs have been retroactively promoted.


## 2026-11-15 full 76-point gravity reaction reconciliation blocker

The 2026-11-15 1.0D+1.0L exported ETABS global `FZ=311367.313600 kN` matches OpenSees solved `Rz=311367.31387955 kN` only in **global arithmetic**. The native 76-source support ledger has **44 fully source-restrained points with ETABS FZ=0**. The primary32 diagnostic releases those restraints; the 76-support OpenSees solver carries approximately **104463.014 kN** at them. Aggregate absolute node mismatches are **37297.027 kN (32 model)** and **208926.027 kN (76 model)**. The native preflight flags 1367 rigid-end-zone metadata records. Therefore no case may be tagged ETABS support/reaction **physically equivalent** without source restraint/analysis-element mapping and stiffness/load-path tests. New full-76 source mapping output is implemented in `components/gravity/three_case_comparison.py`. See [full native discrepancy review](../REVIEW_MAIN/01_GRAVITY/20261115_FULL_76_SUPPORT_REACTIONS_AND_NATIVE_DISCREPANCY.md).

**G02/G03 remain open.** The 32 user-confirmed physical foundations define the primary OpenSees benchmark. The native 76-row table remains source evidence. The 44 additional points have verified wall-edge associations, and two native thin-shell patches verify the six-component edge interpolation operator. Project-wide force transfer at the 44 points and pointwise support reactions remain unresolved. The measured net gravity shift follows the braces around the core. The underlying model compatibility that produces the different brace-end displacements is still under investigation. [Wall-edge findings](review/ledger/20261130_GRAVITY_COLUMN_628_EDGE_INVESTIGATION.md) · [Brace reconciliation](review/ledger/20261201_NATIVE_KOBE_AND_INTEGRATION_REVIEW.md#gravity-load-path)

## 2026-12-03 engineering evidence checkpoint

The [checkpoint](../engineering/agent_edits/20261203_ENGINEERING_GATE_CHECKPOINT.md) records the six-component gravity reaction comparison, the project wall boundary evidence review and the NBC 105:2025 acceptance intake. All three gate statuses remain open.

## 2026-11-16 independent verification Studio evidence

The standalone B01–B12 OpenSeesPy Studio (separate from the production thesis model) has user-submitted results of **B01–B11 native PASS** plus **B12 ANALYTICAL_PASS**, 58/58 recorded metrics passed. This is useful `INDEPENDENT_COMPONENT_BENCHMARK` evidence only. B06 proves 54 kN slab-patch gravity equilibrium across MESH_04/08/16; it does not prove ETABS matched load path or deflection mesh convergence. B12 verifies a constitutive equation only, not a native viscous device.

A local private evidence importer validates JSON reports and exports a sanitized `EVIDENCE_CONSISTENT` status; **this does not promote G00–G10 thesis qualification**, the 32 physical support-equivalence gate, wall calibration or X-wall NLTHA convergence.

See [12-case review](../REVIEW_MAIN/00_MODEL/20261116_B01_B12_STUDIO_RESULTS_AND_ACCEPTANCE.md) and [verification matrix](../tools/verification_studio/THESIS_VALIDATION_MATRIX.md).

## 2026-12-04 — consolidated physical closure sequence (all ten outstanding items)

Use the G00–G10 gates above as the single canonical acceptance register. This is a dependency index, not another set of acceptance criteria or a declaration that any physical gate has passed. Current evidence links are historical or software-level until source-matched native execution is reviewed. Keep all prior evidence additive and do not replace original workbooks or source hashes.

| Outstanding requirement | Existing gate(s) | Existing evidence / next required native closure |
|---|---|---|
| Combined NLTHA acceptance | G00–G10 | [Runbook and evidence](validation/20261202_FULL_NLTHA_RUN_RUNBOOK_AND_EVIDENCE.md); bind approved inputs, material/device qualification, full accepted histories, and independent review. |
| First-step wall failure | G04–G05, G07 | Same original model/config/record ZERO/X/Y/XY probes; inspect tags 110280 and 112778. The 2026-12-02 substitute model accepted two nonlinear X steps, not a source-identical resolution. |
| One full-duration NLTHA | G07–G08 | Complete actual record with accepted-state history, clock, finite channels and convergence evidence; prior 40.940 s Kobe target and partial runs are not a completion. |
| 768.045 kN gravity discrepancy | G02 | [Gravity investigation](review/ledger/20261201_NATIVE_KOBE_AND_INTEGRATION_REVIEW.md#gravity-load-path); reconcile pointwise 32 physical supports and 44 mesh transfer points, not merely totals. |
| Native floor mass and rotational inertia | G02–G03 | Reconcile source occupancy and native mass matrices by floor; full gravity loads remain separate from NBC Table 5-1 seismic weight. |
| Rigid-end zones and mesh force transfer | G01–G03 | [Wall-edge investigation](review/ledger/20261130_GRAVITY_COLUMN_628_EDGE_INVESTIGATION.md); match actual force cuts, offsets and transfer resultants. |
| Six-component force equivalence | G02–G03 | [Common-cut diagnostics](source/components/validation/reaction_common_cut.py.md) and [frame section normalization](source/components/validation/result_interpretation.py.md); compare source-identical forces at matching physical cuts; PR #405 axis/crosswalk software passed seven workflows and merged; physical section acceptance remains open. See the earlier engineering evidence checkpoint for the recorded source-matched replay. |
| Project-specific confined wall boundaries | G01, G04–G05 | Verify actual boundary and core dimensions, longitudinal/transverse reinforcement, material assumptions and each native fiber/panel assignment; no specimen substitution. |
| M0–M6 model validation | G06–G09 | [Variant comparison](source/components/nonlinear_time_history/variant_comparison.py.md); run distinct source-hashed variants with matching motion/settings and review all outcomes including failures. |
| NBC 105:2025 engineering acceptance | G10 | [Clause register](nbc105/EXHAUSTIVE_REQUIREMENTS_ACCEPTANCE_REGISTER_20261121.md); verify each applicable clause against model-specific evidence, including the approved motion set, not a generic pass label. |

A software test pass, isolated component benchmark, historical archive, or reported-duration classifier does not close any native physical requirement by itself. The reported-duration classifier has been strengthened to prevent invalid or oversized clock allowances from making partial history eligible for review; the existing solver accepted-history gate is still mandatory. No new native execution or independent engineering approval was performed in this iteration.

## 2026-12-05 — software integration and historical evidence reconciliation

The dated 2026-12-03 checkpoint above is preserved from PR #406 / #408 with its original author attribution and historical run conditions. Its private native inputs and original solver logs were not independently replayed during this integration; do not treat it as a fresh native verification. The previous aggregation review is retained in [its original ledger](review/ledger/20261204_SIX_DOF_AGGREGATION_CI_REVIEW.md), while the live source attestation remains pinned to the current [reconciliation ledger](review/ledger/20261205_SIX_DOF_RECONCILIATION.md).

PR [#481](https://github.com/bikenshrestha2024/etabs-opensees-thesis/pull/481) (duration guard) passed all six candidate workflows and all seven post-merge workflows, with 3,876 headless tests and 2,474 subtests passing, 14 skipped, 213 warnings on main `7686ba874523c236a3941d386101011f6843d37c` ([run 47519715299](https://github.com/bikenshrestha2024/etabs-opensees-thesis/actions/runs/47519715299)). PR [#482](https://github.com/bikenshrestha2024/etabs-opensees-thesis/pull/482) (six-component aggregation) passed seven candidate workflows, with 3,876 tests and 2,453 subtests passing, 14 skipped, 213 warnings ([run 47519605389](https://github.com/bikenshrestha2024/etabs-opensees-thesis/actions/runs/47519605389)); its dedicated common-cut job also passed 13 common-cut and seven Rayleigh tests. Both are merged at main baseline `62420da89cadf87a7ea64ec573da4773e21e2edc`. Fresh combined-head CI remains separate.

This documentation-only reconciliation changes no G00–G10 criterion, model, loading, mass, solver, tolerance, acceptance flag or live semantic-review attestation. No new native solve, benchmark, private file or engineering acceptance is claimed. All 24 local document-link occurrences in the three historical files were checked against the pinned tracked tree and planned additions (zero missing target files; anchors and external source content not reverified). The 32 physical supports, 44 wall mesh points, full 1D+1L including assigned roof live, and separate NBC 105:2025 Table 5-1 seismic weight remain the governing contract. The 768.045 kN support residual, 628.465 kN column-section residual and first-step nonlinear wall failure remain open.
