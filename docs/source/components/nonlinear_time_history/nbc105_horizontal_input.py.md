# nbc105_horizontal_input.py — horizontal earthquake input provenance and vertical applicability

Source: [components/nonlinear_time_history/nbc105_horizontal_input.py](../../../../components/nonlinear_time_history/nbc105_horizontal_input.py).

Purpose: explicitly record NBC 105:2025 §4.3 vertical-action triggers, §9.3.2.2 common lower paired scale and §9.3.2.3 XY/YX input mapping. X/Y translational DOFs are 1/2 in OpenSees; no Z DOF pattern is applied in the two-component research setup. Per §9.3.1.1 the model remains fully three-dimensional with torsion.

Inputs and output: five verified feature answers (unknown supported), orientation, raw record A/B filenames, source acceleration units, common scalar dimensionless pair scale, record dt. Outputs are a recorded command-manifest dictionary; no design approval. Invalid source units and already-scaled status block duplicate scaling.

Engineering restrictions: support input UniformExcitation returns relative nodal displacements, not absolute. The recorded structural model, masses and constraints require independent checks.

Tests: `tests/verify_nbc105_horizontal_input.py`. See [full clause guide](../../../programs/33_NBC105_XY_YX_VERTICAL_AND_SCALE_GUIDE.md).

The unit converter rejects a scale when multiplication by the acceleration unit factor overflows the finite float range.

## 2026-12-04 — Stage 33 declaration and output integrity

The applicability reviewer consumes the canonical Clause 4 descriptions while retaining all five stable keys. It rejects unknown keys (except optional text _note) and values other than true, false or null. All declarations, trigger and unknown counts, three-state consideration result and explicit nonapproval are returned. The optional declared Z uses the canonical Clause 4 coefficient; it is report-only, never applied to the model. The CLI fingerprints the exact JSON bytes, rejects duplicate keys and nonfinite constants, protects source identity and atomically writes the derived report. Exit codes 0/2 remain compatible; no negative declaration is evidence of approved exclusion. Existing horizontal excitation mapping, unit conversion and native execution are unchanged. Tests exhaust all 243 declaration combinations and check invalid inputs, snapshot hashes and the CLI exit contract. No native verification or speed benchmark is claimed.


## 2026-12-05 — Module 21 command-manifest source protection

The applicability questionnaire and NBC Clause 4.3 calculation are unchanged. The shared horizontal command-manifest writer now refuses either declared input motion and existing file aliases before writing; it publishes through the existing atomic JSON owner. JSON values, XY/YX mapping, DOFs, unit conversion and scale are unchanged; JSON formatting/key ordering may differ. This is source-output integrity, not proof of native excitation or vertical-action exclusion. The guard cannot prevent arbitrary concurrent filesystem mutation.
