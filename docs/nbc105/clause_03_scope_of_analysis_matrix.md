# Clause 3 compliance and integration matrix — NBC 105:2025

Source: user-uploaded official Second Revision, printed pp. 17–21. Scope: canonical Python reference functions, no building acceptance certificate.

| Requirement | Source | Implemented reference helper | Verification status |
|---|---|---|---|
| ESM ULS/SLS method eligibility | §3.2.1, p. 17 | Shared criteria in the existing ESM adapter and desktop screening | SOURCE_BOUNDARIES_TESTED |
| MRSM, elastic time history and conditional 3D analysis | §§3.2.2–3.2.3, pp. 17–18 | Checks on declared torsional sensitivity and model dimensions | SOURCE_AND_DESKTOP_TESTED |
| Nonlinear alternatives | §3.2.4, p. 18 | Method availability and links to the applicable requirements | METHOD_REFERENCE |
| Numerical references | §§3.4, 3.6–3.8, pp. 18–21 | Existing stiffness, combination and allowable bearing helpers | PROJECT_EVIDENCE_REQUIRED |
| Linked desktop access | Converter and two Studio editions | [Section 3 eligibility and reference form](../source/components/ui/nbc105_section3.py.md) | WINDOWS_DESKTOP_VERIFIED |

Printed §3.2.1 points to §5.5. The vertical and horizontal irregularity criteria are in §5.4. The Section 3 checks use declared classifications. Native analysis and assessment of this building remain project evidence gates.

## Verified 2025 source load-combination addition

Clause 3 now also provides `load_combination_coefficients` for **printed §3.6.1 parallel LSM, §3.6.2 non-parallel LSM, and §3.7 WSM**, plus `vertical_seismic_combination` for printed §3.6.3: `(1.1 + 2Z/3)DL + λLL ± E`. The canonical record keys are `DL, LL, Ex, Ey, S`; the source additional-load multipliers are 1.2 snow, 1.2 static-liquid, 1.5 earth (LSM) and 1.0 each (WSM). The 30% orthogonal component is included for §3.6.2. Tests: `tests/test_nbc105_clause3_load_combinations.py`. These are coefficient records—not ETABS OAPI load-case creation or proof that actual load cases follow them. The project's supplementary IS 16700 P-Delta initial loading cases are separate and must never be relabeled NBC §3.6.
