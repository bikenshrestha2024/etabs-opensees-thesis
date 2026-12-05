# reference_library.py — source documentation

**Python source:** [components/validation/reference_library.py](../../../../components/validation/reference_library.py)
**Git baseline content SHA:** 1ad5f2235c0223436aa0d066ee18cd724704654b
**Subsystem:** Code criteria, benchmark comparison and experimental evidence
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the validation implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: R01 R04 R05 R10 R12 R13. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)

## 2026-12-04 — L035 complete read: Chopra and McKenna 2016 (viscous damping in nonlinear RHA)
[REF L035 Chopra & McKenna 2016, Earthquake Eng. Struct. Dyn. 45(2), 193-211, DOI 10.1002/eqe.2622] All 19 PDF pages read (Sections 1-11, Appendix A; Fig. 1 to 12 and Table I checked, Table I on a page image). This is a qualitative record: no numeric value is registered, because every number in the paper (2 percent modal damping, hinge multipliers 10/100/1000, periods of the 2D 20-story SAC frame, Table I run times) belongs to one illustrative steel-frame model and is not a transferable parameter.

What the paper shows (and does not)
- Rayleigh damping with concentrated plastic hinges develops spurious damping forces once hinges yield (unbalanced moments at beam-column joints) and the response becomes sensitive to the assumed hinge initial stiffness. The forces vanish in the elastic range, and in the linear range the damping model hardly matters.
- A damping matrix built by superposition of modal damping matrices removes the spurious forces for any number of modes and any damping ratios; omitted modes then have zero damping, so ratios are needed for all modes that matter (more for local quantities such as hinge rotations) and an unconditionally stable integrator is advised. This is the recommended model; OpenSees was extended with it and stores one vector per mode instead of forming the full matrix (Table I: two approximations c* of the matrix, both accurate in the distributed-plasticity model, 1.65 and 4.80 percent error in one concentrated-plasticity case).
- Rayleigh damping on the tangent stiffness improves results but is not recommended (hysteretic damping force-velocity relation, negative damping at large displacement, conflict with the constant-damping basis of inelastic response concepts).
- With a distributed-plasticity (force-based, fibre) model the response is not sensitive to the damping model and even Rayleigh damping is acceptable.
- Other remedies surveyed (bounded damping force, time-varying coefficients, undamped yielding components, 15 percent of the fibre stiffness in PERFORM-3D) have no consensus.

Applicability to this thesis: reference only. It supports using modal damping or checking sensitivity to the damping model, and it is consistent with the project rule that damping is an assumption that must be sensitivity-checked and that explicit device damping (FVD, BRB) is not double counted. It is a 2D steel moment frame, so it does not set any damping value, coefficient or default for the 3D building, and it is not NLTHA or engineering acceptance of this model.

## 2026-12-05 — L095 REFERENCE_ONLY: Chen and Moehle 2024 (flat-plate slab outrigger)
[REF L095 Chen & Moehle 2024, ACI Struct. J. 121(2) 137-148, DOI 10.14359/51740250] All 9 pages and Appendix A re-read against the supplied PDF. Six values are registered (`chen_moehle2024.*`): be = 2 c1 + l1/3 (Eq. 2, Hwang and Moehle 2000), cracking factor beta = 4 c1/l1 not below 1/3 (Eq. 3; 1/2 for post-tensioned slabs after Kang and Wallace 2005), and the lower-story Table A1 coefficients b/l2 = 0.88 at a flanged wall and 0.40 at the column. Status for production use: REFERENCE_ONLY. The paper calibrates an equivalent-frame slab-beam model (elastic element plus end hinges) for unbonded post-tensioned flat-plate framing in a 40-story core-wall building against one slab-wall-column test; the thesis building is a beam-and-slab RC frame with shear walls, no model path here replaces a slab by an effective-width beam, so no consumer is invented. The register accessor `verified_source_values.chen_moehle2024_effective_width` stays available and is tested against the paper's own worked example (be = 2 x 24 in + 348 in/3 = 164 in; the paper prints the SI form as 4.27 m, but 164 in is 4.17 m and 2 x 0.61 + 8.84/3 = 4.17 m, a DOCUMENTED DISCREPANCY in its unit conversion; the value is not used as printed. The paper rejects for its test slab because the specimen slab is only 120 in wide; its note that the formula "is not directly applicable" there is part of the record). The calibrated Table A1 widths are smaller than Eq. 2 gives on the column side (0.40 against be/l2 = 0.47 in the paper's note): a documented difference, not resolved. Test: `tests/test_chen_moehle_2024_l095_reference_only_20261205.py`.

## Literature links (indexed)
The code in this module cites these indexed papers. A citation records provenance, not validation of this building.
- L035: Anil K. Chopra et al., *Modeling viscous damping in nonlinear response history analysis of buildings for earthquake excitation*, doi:10.1002/eqe.2622. Read; see `LITERATURE/MASTER_LITERATURE_INDEX.csv` and `docs/validation/LITERATURE_CODE_MAP.csv`.
- L036: Carlos N. López et al., *Validation of an efficient shear-flexure interaction model for planar reinforced concrete walls*, doi:10.1016/j.engstruct.2021.113590. Read; see `LITERATURE/MASTER_LITERATURE_INDEX.csv` and `docs/validation/LITERATURE_CODE_MAP.csv`.
