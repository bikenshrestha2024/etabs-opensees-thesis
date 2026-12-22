# definitions.py — source documentation

**Python source:** [components/sections/definitions.py](../../../../components/sections/definitions.py)
**Git baseline content SHA:** 512868dbbe7a71720d4a4de44b5e16ebad738837
**Subsystem:** Sections, nonlinear walls, FVD/BRB devices
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the sections implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: R01 R02 R07 R08 R09 R13. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)

## 2026-12-03 addition
`fsam_parameter_range_notes(nu, alfadow)` compares the FSAM inputs with the PEER Report 2015/12 command limits (0 < nu < 1.5, 0 < alfadow < 0.05, from the register) and returns notes; the wall-material builder now returns them as `fsam_range_notes`. Information only: no value is changed or rejected.

## 2026-12-22 — fibre counts of the RC sections

`RC_FIBER_MESHES` names two meshes: `REFERENCE` keeps the counts of `RC_SECTION_CONFIG`; `EFFICIENT` uses 12 core fibres per side and
one layer in the 25 to 40 mm cover. `rc_fiber_mesh(name)` returns the counts; without a name it reads `OPENSEES_RC_FIBER_MESH`. Materials,
bars and cover do not change. [Check of the section response](../../tools/verify_rc_fiber_mesh.py.md).
