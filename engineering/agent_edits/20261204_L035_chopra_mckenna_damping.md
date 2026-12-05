# 2026-12-04 L035 complete read: Chopra and McKenna 2016 (viscous damping in nonlinear RHA), qualitative record

Model: UNKNOWN (not observed).

READ-FIRST CONTRACT: checked (AGENTS.md, READ_FIRST_PHYSICAL_MODEL_CONTRACT.md, etabs-opensees-read-first SKILL.md, LITERATURE_VALUES_AND_NLTHA.md read before editing). 32 physical supports + 44 shear-wall mesh points; gravity 1.0D+1.0L; NBC 105:2025 Table 5-1 seismic weight. This change adds documentation and a test only.

Source: supplied PDF c170c1db-chopra2015_3.pdf (sha256 8e9fd6b6cea5..., 19 pages, Earthquake Eng. Struct. Dyn. 45(2), 193-211). Matched by title and the DOI printed on page 1. All 19 pages read by pdftotext -layout; Table I checked on its page image.

Changed
- `docs/source/components/validation/reference_library.py.md`: complete-read record (spurious damping forces of Rayleigh damping with concentrated hinges, recommended superposition of modal damping matrices, tangent-stiffness Rayleigh not recommended, distributed-plasticity models insensitive to the damping model, OpenSees implementation and Table I cost trade-off, remedies without consensus, applicability limits).
- `tests/test_chopra_mckenna_2016_l035_20261204.py` (4): no register key from this paper, citation with its limit kept, guide record present, index row carries the complete-read note.
- Regenerated register (unchanged), code map, remaining list; index row L035.

No numeric key was registered: every number (2 percent modal damping, hinge multipliers, periods, run times, errors) belongs to one 2D steel-frame illustration and is not a transferable parameter.

Applicability and status
- REFERENCE_ONLY. Supports modal damping or a damping-model sensitivity check and the no-double-counting rule for explicit devices; sets no damping value or default for the 3D building. No model default, card or launcher changed, no NLTHA run, no native ETABS/OpenSees acceptance claimed.
