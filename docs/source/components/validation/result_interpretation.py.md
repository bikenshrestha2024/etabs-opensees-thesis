# result_interpretation.py — source documentation

**Python source:** [components/validation/result_interpretation.py](../../../../components/validation/result_interpretation.py)
**Git baseline content SHA:** 583efde2c407fecffb94e39468eb261da4986df8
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


## 2026-12-03 — reviewed coincident frame end/section comparison (F07–F08)

The pure offline helper `compare_frame_end_section` accepts an explicitly reviewed common physical cut for one `ElasticBeam3d` I/J end and one CSI frame section. It requires global direction vectors for both right-handed local bases, finite kN/m/kN-m inputs, coincident actual response reference points (1e-6 m geometry screen) and parallel/antiparallel section normals (1e-8 direction screen). These are geometry screens, not force acceptance thresholds. No axes are inferred or rounded, and no response is extrapolated or interpolated.

CSI's positive M2 causes compression at positive local-3; on the positive local-1 cut this is a negative right-hand moment about local-2. Positive M3 causes compression at positive local-2 and is a positive right-hand moment about local-3. Thus CSI section values become (P,V2,V3,T,-M2,M3) before rotation into global axes. OpenSees ElasticBeam3d localForce is a 12-value resisting end-force vector, I then J. Negate I, retain J for the positive local-x face, and reverse the cut face if the OpenSees local-x direction opposes CSI local-1. Rotate both forces and moments as vectors using the provided global unit directions. Return OpenSees minus ETABS, separately in kN and kN-m.

### Primary technical references (retrieved 2026-12-03)

- Computers and Structures, Inc., **Frame Element Internal Forces Output Conventions**, official SAP help: https://docs.csiamerica.com/help-files/sap/Output/Frame_Element_Internal_Forces_Output_Conventions.htm (positive/negative faces, M2/M3 stress signs, station measurement from I, force output at support faces for end offsets).
- Computers and Structures, Inc., **cAnalysisResults.FrameForce Method**, ETABS API 2016: https://docs.csiamerica.com/help-files/etabs-api-2016/html/87689f3e-4175-1627-618b-c4ebae5e89b5.htm (object/element station and component arrays).
- OpenSees, **ElasticBeam3d.cpp**, upstream source, `setResponse` and `getResponse` case 3: https://github.com/OpenSees/OpenSees/blob/master/SRC/element/elasticBeamColumn/ElasticBeam3d.cpp (localForce response order and end signs). Upstream master inspected, not a pinned project solver build.
- OpenSees, **Linear Transformation**, official documentation: https://opensees.github.io/OpenSeesDocumentation/user/manual/model/geomTransf/Linear.html (local axes and joint offsets). Use explicit axes from source, not a guessed convention.

### Limits and verification

Seven analytical tests in `tests/test_frame_end_section.py` cover both end faces, rotated transverse axes, reversed longitudinal axis, offset mismatch, malformed inputs and retained signed residual. The local isolated test ran on a transcribed relevant module subset plus the new helper; the complete repository CI remains required. This helper is not yet connected to native export/station crosswalk or a GUI, and the caller's explicit same-section review is not independent provenance evidence. No approval is inferred. The project must separately verify the actual element IDs, same load case/step and load-side at discontinuities, end offset and force reference point, installed solver version and native force output. No transport across a distributed load or rigid zone, no arbitrary interior station recovery, no other element formulations, no native equivalence or speed claim.
