# Clause 2 compliance and integration matrix — NBC 105:2025

Source: user-uploaded official Second Revision, printed pp. 10–16. Scope: canonical Python reference functions, no building acceptance certificate.

| Requirement | Source | Implemented reference helper | Verification status |
|---|---|---|---|
| Life safety, damage limitation and verification | §2.1, pp. 10–12 | Reference return periods and evidence checklist | DESKTOP_REFERENCE |
| Structural arrangement and load paths | §§2.2.1–2.2.4 A–C, pp. 12–14 | Searchable provision summaries | NATIVE_ENGINEERING_EVIDENCE_OPEN |
| Rigidity, directional connections and foundation ties | §§2.2.4 D–E and 2.2.5, p. 14 | Canonical displacement and demand checks | SOURCE_ARITHMETIC_TESTED |
| Ground motion, response and soil–structure interaction | §2.3, pp. 14–15 | Searchable provision summaries | NATIVE_ENGINEERING_EVIDENCE_OPEN |
| Capacity design and assumptions | §§2.4–2.5, pp. 15–16 | Searchable provision summaries | NATIVE_ENGINEERING_EVIDENCE_OPEN |
| Shared desktop access | Converter and both source-linked Studio editions | [Section 2 notebook](../source/components/ui/nbc105_part2.py.md) | WINDOWS_DESKTOP_VERIFIED |

The arithmetic checks operate on the values entered by the reviewer. Project-specific stability, seismic detailing, SSI, performance and capacity design require engineering evidence.

## Owner ruling 9b: 10 percent rigid-diaphragm criterion (2026-11-26)

For §2.2.4 D, the notebook calls `rigid_diaphragm_check` with manually matched displacements from the flexible and rigid models. It checks the excess of the absolute flexible displacement above the absolute rigid displacement against 10% of the latter at each supplied point. See `tests/test_nbc105_followup_rigid_diaphragm.py`.

Cross-reference note (2026-11-26): printed 2.4.2 says displacements are "defined in section 5.6", but 5.6 is Accidental Eccentricity; the displacements are defined in 5.5.1 (Determination of Design Horizontal Deflections). See CROSS_REFERENCE_REGISTER.md.
